from __future__ import annotations

import hashlib
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Protocol, runtime_checkable

import anyio
from pydantic import ValidationError as PydanticValidationError

from noviapi.models import TokenResponse

DEFAULT_LOCK_TIMEOUT_SECONDS = 30.0
DEFAULT_STALE_LOCK_SECONDS = 30.0
LOCK_POLL_INTERVAL_SECONDS = 0.05


@runtime_checkable
class TokenStore(Protocol):
    """Pluggable token persistence for `NoviApiClient`.

    The default (used when no store is passed) keeps a token in memory for
    the life of one client instance -- today's behaviour. Pass a custom
    store (e.g. backed by Redis, a shared file, ...) to share one token
    across multiple client instances or processes talking to the same
    device -- most NoviAPI devices tolerate only one active token and
    rate-limit token requests, so sharing avoids each instance minting its
    own.
    """

    def load(self) -> TokenResponse | None: ...

    def save(self, token: TokenResponse) -> None: ...

    def clear(self) -> None: ...

    def try_lock(self, timeout: float) -> bool:
        """Acquire the store's mutex, waiting up to `timeout` seconds.

        Must serialize refreshes across every holder of this store (not
        just within one process) when the store is shared."""
        ...

    def unlock(self) -> None: ...


@runtime_checkable
class AsyncTokenStore(Protocol):
    """Async counterpart of `TokenStore`, used by `NoviApiAsyncClient`."""

    async def load(self) -> TokenResponse | None: ...

    async def save(self, token: TokenResponse) -> None: ...

    async def clear(self) -> None: ...

    async def try_lock(self, timeout: float) -> bool: ...

    async def unlock(self) -> None: ...


class InMemoryTokenStore:
    """Default `TokenStore`: one token per instance, in-process only."""

    def __init__(self) -> None:
        self._token: TokenResponse | None = None
        self._lock = threading.Lock()

    def load(self) -> TokenResponse | None:
        return self._token

    def save(self, token: TokenResponse) -> None:
        self._token = token

    def clear(self) -> None:
        self._token = None

    def try_lock(self, timeout: float) -> bool:
        return self._lock.acquire(timeout=timeout)

    def unlock(self) -> None:
        self._lock.release()


class AsyncInMemoryTokenStore:
    """Default `AsyncTokenStore`: one token per instance, in-process only."""

    def __init__(self) -> None:
        self._token: TokenResponse | None = None
        self._lock = anyio.Lock()

    async def load(self) -> TokenResponse | None:
        return self._token

    async def save(self, token: TokenResponse) -> None:
        self._token = token

    async def clear(self) -> None:
        self._token = None

    async def try_lock(self, timeout: float) -> bool:
        with anyio.move_on_after(timeout):
            await self._lock.acquire()
            return True
        return False

    async def unlock(self) -> None:
        self._lock.release()


class FileTokenStore:
    """No-external-deps `TokenStore` that shares one token across every
    process on a machine via a file in the OS temp dir (or a directory of
    your choosing) -- for anyone who wants cross-process token sharing
    without standing up Redis or another service. Locking is a plain
    exclusive-create lockfile, stealable once it's older than
    `stale_lock_seconds` so a crashed holder can't wedge every other
    process forever."""

    def __init__(
        self,
        base_url: str,
        *,
        directory: Path | str | None = None,
        stale_lock_seconds: float = DEFAULT_STALE_LOCK_SECONDS,
    ) -> None:
        self._directory = (
            Path(directory)
            if directory is not None
            else (Path(tempfile.gettempdir()) / 'noviapi_tokens')
        )
        self._stale_lock_seconds = stale_lock_seconds
        digest = hashlib.sha256(base_url.encode()).hexdigest()[:16]
        self._token_path = self._directory / f'{digest}.token.json'
        self._lock_path = self._directory / f'{digest}.lock'
        self._holds_lock = False

    def load(self) -> TokenResponse | None:
        try:
            raw = self._token_path.read_text()
        except OSError:
            return None
        try:
            return TokenResponse.model_validate_json(raw)
        except PydanticValidationError:
            return None

    def save(self, token: TokenResponse) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        tmp_path = self._token_path.with_suffix('.tmp')
        tmp_path.write_text(token.model_dump_json())
        os.replace(tmp_path, self._token_path)

    def clear(self) -> None:
        self._token_path.unlink(missing_ok=True)

    def try_lock(self, timeout: float) -> bool:
        self._directory.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + timeout
        while True:
            try:
                fd = os.open(self._lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                self._steal_if_stale()
            else:
                os.close(fd)
                self._holds_lock = True
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(LOCK_POLL_INTERVAL_SECONDS)

    def _steal_if_stale(self) -> None:
        try:
            age = time.time() - self._lock_path.stat().st_mtime
        except OSError:
            return
        if age > self._stale_lock_seconds:
            self._lock_path.unlink(missing_ok=True)

    def unlock(self) -> None:
        if not self._holds_lock:
            return
        self._lock_path.unlink(missing_ok=True)
        self._holds_lock = False
