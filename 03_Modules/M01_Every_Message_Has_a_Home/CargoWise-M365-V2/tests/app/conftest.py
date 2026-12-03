"""The fixture of the app tests: the Functions entry point with its parts built and its network parts replaced."""

from collections.abc import Iterator

import pytest
from app_support import ENV, FakeSender, FakeSubscriptionApi

import function_app


@pytest.fixture
def parts(monkeypatch: pytest.MonkeyPatch) -> Iterator[function_app.Parts]:
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("APPLICATIONINSIGHTS_CONNECTION_STRING", raising=False)
    function_app.parts.cache_clear()
    built = function_app.parts()
    sender = FakeSender()
    built.queue._sender = sender
    built.keeper.api = FakeSubscriptionApi()  # type: ignore[assignment]
    yield built
    function_app.parts.cache_clear()
