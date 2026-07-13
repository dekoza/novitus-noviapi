from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx

from noviapi import NoviApiClient
from noviapi.client import _SyncTokenProvider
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
