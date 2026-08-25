from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from noviapi import NoviApiAsyncClient, NoviApiClient
from noviapi.client import _SyncTokenProvider
from noviapi.exceptions import TooManyTokenRequestsError
from noviapi.models import TokenResponse


def _token(token: str, *, expires_in: timedelta) -> TokenResponse:
    return TokenResponse(token=token, expiration_date=datetime.now(UTC) + expires_in)


class _FakeStore:
    def __init__(self, initial: TokenResponse | None = None) -> None:
        self.token = initial
        self.saved: list[TokenResponse] = []

    def load(self) -> TokenResponse | None:
        return self.token

    def save(self, token: TokenResponse) -> None:
        self.token = token
        self.saved.append(token)

    def clear(self) -> None:
        self.token = None

    def try_lock(self, timeout: float) -> bool:
        return True

    def unlock(self) -> None:
        pass


def test_client_reuses_a_preloaded_token_without_fetching_a_new_one() -> None:
    store = _FakeStore(_token('preloaded-token', expires_in=timedelta(minutes=20)))

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == '/api/v1/queue'
        assert request.headers['authorization'] == 'Bearer preloaded-token'
        return httpx.Response(200, json={'requests_in_queue': 0})

    client = NoviApiClient(
        'https://printer.test',
        transport=httpx.MockTransport(handler),
        token_store=store,
    )

    result = client.queue_check()

    assert result.requests_in_queue == 0
    client.close()


def test_refresh_margin_forces_a_patch_refresh_before_actual_expiry() -> None:
    """A token that's technically still valid but within the configured
    margin must be refreshed via PATCH (authenticated), never re-minted via
    GET (unauthenticated bootstrap) -- some devices reject a second bootstrap
    while a token is already active."""
    store = _FakeStore(_token('about-to-expire', expires_in=timedelta(seconds=10)))

    calls: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.headers.get('authorization')))
        assert request.method == 'PATCH'
        return httpx.Response(
            200,
            json={
                'token': 'refreshed',
                'expiration_date': (
                    datetime.now(UTC) + timedelta(minutes=20)
                ).isoformat(),
            },
        )

    client = httpx.Client(
        base_url='https://printer.test', transport=httpx.MockTransport(handler)
    )
    provider = _SyncTokenProvider(client, store=store, refresh_margin_seconds=60.0)

    assert provider.get_valid_token() == 'refreshed'
    assert calls == [('PATCH', 'Bearer about-to-expire')]

    client.close()


def _minted_token_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            'token': 'minted',
            'expiration_date': (datetime.now(UTC) + timedelta(minutes=20)).isoformat(),
        },
    )


def _refuses_dead_token(dead: str) -> Callable[[httpx.Request], httpx.Response]:
    """A device that no longer honours `dead`, on use and on PATCH /token
    alike, but hands out a fresh token on GET /token and accepts that one."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == '/api/v1/token' and request.method == 'GET':
            return _minted_token_response()
        if request.headers.get('authorization') == f'Bearer {dead}':
            return httpx.Response(
                401, json={'exception': {'code': 1, 'description': 'Invalid token'}}
            )
        assert request.url.path == '/api/v1/queue'
        return httpx.Response(200, json={'requests_in_queue': 0})

    return handler


def _recording(
    handler: Callable[[httpx.Request], httpx.Response],
    calls: list[tuple[str, str, str | None]],
) -> Callable[[httpx.Request], httpx.Response]:
    def recorded(request: httpx.Request) -> httpx.Response:
        calls.append(
            (request.method, request.url.path, request.headers.get('authorization'))
        )
        return handler(request)

    return recorded


def test_a_token_refused_on_use_and_on_refresh_is_replaced_by_a_minted_one() -> None:
    """The shop-box lockout of 2026-08-25: the cached token was six minutes
    from its own expiration_date, the device answered 401 on use and 401 on
    PATCH /token, and no GET /token was ever issued -- every later request
    repeated the pair until the store was cleared by hand. A refused refresh
    means the token is dead whatever its expiration_date says: mint, retry."""
    store = _FakeStore(_token('dead-but-unexpired', expires_in=timedelta(minutes=6)))
    calls: list[tuple[str, str, str | None]] = []
    handler = _recording(_refuses_dead_token('dead-but-unexpired'), calls)

    client = NoviApiClient(
        'https://printer.test',
        transport=httpx.MockTransport(handler),
        token_store=store,
    )

    result = client.queue_check()

    assert result.requests_in_queue == 0
    assert calls == [
        ('GET', '/api/v1/queue', 'Bearer dead-but-unexpired'),
        ('PATCH', '/api/v1/token', 'Bearer dead-but-unexpired'),
        ('GET', '/api/v1/token', None),
        ('GET', '/api/v1/queue', 'Bearer minted'),
    ]
    assert store.token is not None
    assert store.token.token == 'minted'
    client.close()


def test_an_expired_token_whose_refresh_is_refused_is_replaced_too() -> None:
    """The same lockout after expiration_date has passed: get_valid_token
    goes to PATCH with the dead token instead of the 401 retry, and must
    reach GET /token from there too."""
    store = _FakeStore(_token('dead-and-expired', expires_in=timedelta(minutes=-1)))
    calls: list[tuple[str, str, str | None]] = []
    handler = _recording(_refuses_dead_token('dead-and-expired'), calls)

    client = NoviApiClient(
        'https://printer.test',
        transport=httpx.MockTransport(handler),
        token_store=store,
    )

    result = client.queue_check()

    assert result.requests_in_queue == 0
    assert calls == [
        ('PATCH', '/api/v1/token', 'Bearer dead-and-expired'),
        ('GET', '/api/v1/token', None),
        ('GET', '/api/v1/queue', 'Bearer minted'),
    ]
    client.close()


def test_a_rate_limited_refresh_does_not_mint() -> None:
    """Only a 401 says the token is dead. A 429 says the device wants no
    token traffic at all, and minting on top of it would be the worst
    possible answer -- it must still surface as TooManyTokenRequestsError."""
    store = _FakeStore(_token('about-to-expire', expires_in=timedelta(seconds=10)))
    calls: list[tuple[str, str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == 'PATCH'
        return httpx.Response(
            429,
            json={
                'exception': {
                    'code': 429,
                    'description': 'Too many token requests',
                    'allowed_refresh_date': '2026-03-25T12:00:00Z',
                }
            },
        )

    client = NoviApiClient(
        'https://printer.test',
        transport=httpx.MockTransport(_recording(handler, calls)),
        token_store=store,
        token_refresh_margin_seconds=60.0,
    )

    with pytest.raises(TooManyTokenRequestsError):
        client.queue_check()

    assert calls == [('PATCH', '/api/v1/token', 'Bearer about-to-expire')]
    assert store.token is not None
    assert store.token.token == 'about-to-expire'
    client.close()


class _AsyncFakeStore:
    def __init__(self, initial: TokenResponse | None = None) -> None:
        self.token = initial

    async def load(self) -> TokenResponse | None:
        return self.token

    async def save(self, token: TokenResponse) -> None:
        self.token = token

    async def clear(self) -> None:
        self.token = None

    async def try_lock(self, timeout: float) -> bool:
        return True

    async def unlock(self) -> None:
        pass


async def test_async_client_replaces_a_token_refused_on_use_and_on_refresh() -> None:
    store = _AsyncFakeStore(
        _token('dead-but-unexpired', expires_in=timedelta(minutes=6))
    )
    calls: list[tuple[str, str, str | None]] = []
    handler = _recording(_refuses_dead_token('dead-but-unexpired'), calls)

    async with NoviApiAsyncClient(
        'https://printer.test',
        transport=httpx.MockTransport(handler),
        token_store=store,
    ) as client:
        result = await client.queue_check()

    assert result.requests_in_queue == 0
    assert calls == [
        ('GET', '/api/v1/queue', 'Bearer dead-but-unexpired'),
        ('PATCH', '/api/v1/token', 'Bearer dead-but-unexpired'),
        ('GET', '/api/v1/token', None),
        ('GET', '/api/v1/queue', 'Bearer minted'),
    ]
    assert store.token is not None
    assert store.token.token == 'minted'
