from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from noviapi.models import TokenResponse
from noviapi.token_store import FileTokenStore


def _token(
    token: str, *, expires_in: timedelta = timedelta(minutes=20)
) -> TokenResponse:
    return TokenResponse(token=token, expiration_date=datetime.now(UTC) + expires_in)


def test_a_second_store_instance_loads_the_token_the_first_saved(
    tmp_path: Path,
) -> None:
    store_a = FileTokenStore('https://printer.test', directory=tmp_path)
    store_a.save(_token('shared-token'))

    store_b = FileTokenStore('https://printer.test', directory=tmp_path)

    loaded = store_b.load()
    assert loaded is not None
    assert loaded.token == 'shared-token'


def test_load_returns_none_when_nothing_has_been_saved(tmp_path: Path) -> None:
    store = FileTokenStore('https://printer.test', directory=tmp_path)

    assert store.load() is None


def test_clear_removes_the_token_so_a_later_load_returns_none(tmp_path: Path) -> None:
    store = FileTokenStore('https://printer.test', directory=tmp_path)
    store.save(_token('to-be-cleared'))

    store.clear()

    assert store.load() is None


def test_different_base_urls_do_not_share_a_token_file(tmp_path: Path) -> None:
    store_a = FileTokenStore('https://printer-a.test', directory=tmp_path)
    store_b = FileTokenStore('https://printer-b.test', directory=tmp_path)
    store_a.save(_token('token-for-a'))

    assert store_b.load() is None


def test_try_lock_blocks_a_second_store_while_the_first_holds_it(
    tmp_path: Path,
) -> None:
    store_a = FileTokenStore('https://printer.test', directory=tmp_path)
    store_b = FileTokenStore('https://printer.test', directory=tmp_path)

    assert store_a.try_lock(1.0) is True
    assert store_b.try_lock(0.1) is False

    store_a.unlock()
    assert store_b.try_lock(1.0) is True
    store_b.unlock()


def test_try_lock_steals_a_stale_lock_left_by_a_crashed_holder(tmp_path: Path) -> None:
    store_a = FileTokenStore(
        'https://printer.test', directory=tmp_path, stale_lock_seconds=0.05
    )
    store_b = FileTokenStore(
        'https://printer.test', directory=tmp_path, stale_lock_seconds=0.05
    )

    assert store_a.try_lock(1.0) is True
    # store_a "crashed" -- never called unlock(). Age the lock past staleness.
    time.sleep(0.1)

    assert store_b.try_lock(1.0) is True
    store_b.unlock()
