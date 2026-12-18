"""Tests for modular PluginRegistry, WorkingManager, SQLiteStateStore, and bug fixes."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Optional, Tuple

import pytest
from fastapi import FastAPI
from fastapi.responses import Response
from fastapi.testclient import TestClient

import booster
from booster import (
    CachePolicy,
    DjangoRocketMiddleware,
    PluginRegistry,
    SQLiteStateStore,
    WorkingManager,
)
from booster.manager import match_if_none_match


class _UpperMinifier:
    """Custom minifier plugin for swap testing."""

    def minify(self, content: bytes, content_type: str) -> bytes:
        """Transform text payloads to verify plugin swap."""
        return content.upper() if "text/plain" in content_type else content


class _NoopCompressor:
    """Custom compressor plugin for swap testing."""

    min_size = 1

    def compress(self, content: bytes, content_type: str, accept_encoding: str) -> Tuple[bytes, Optional[str]]:
        """Pass payload through with a custom encoding marker test."""
        return content, None


class _RecordingHook:
    """Lifecycle hook recording store and invalidation scopes."""

    def __init__(self, name: str = "recorder") -> None:
        """Initialize recorded event lists."""
        self.name = name
        self.stored: list[tuple[str, int, int]] = []
        self.invalidated: list[str] = []

    def on_store(self, path: str, status_code: int, size: int) -> None:
        """Record stored cache events."""
        self.stored.append((path, status_code, size))

    def on_invalidate(self, scope: str) -> None:
        """Record invalidation events."""
        self.invalidated.append(scope)


def test_plugin_registry_validation_and_hooks() -> None:
    """Registry validates roles, replaces duplicate hooks, and lists safe metadata."""
    registry = PluginRegistry()
    with pytest.raises(ValueError):
        registry.register("unknown", object())
    with pytest.raises(ValueError):
        registry.register("minifier", None)

    hook = _RecordingHook("audit")
    registry.add_hook(hook)
    registry.add_hook(_RecordingHook("audit"))
    assert len(registry.hooks()) == 1
    assert registry.list_plugins()["hooks"] == ["audit"]
    assert registry.remove_hook("audit") is True
    assert registry.remove_hook("audit") is False


def test_rocket_booster_uses_swapped_plugins_and_hooks() -> None:
    """RocketBooster delegates through WorkingManager using swapped plugins and hooks."""
    registry = PluginRegistry()
    registry.register("minifier", _UpperMinifier(), name="UpperMinifier")
    registry.register("compressor", _NoopCompressor(), name="NoopCompressor")
    hook = _RecordingHook()
    registry.add_hook(hook)

    app = FastAPI()
    booster.attach(app, plugins=registry)

    @app.get("/hello")
    def hello() -> Response:
        return Response("hello", media_type="text/plain", headers={"cache-control": "public"})

    @app.post("/mutate")
    def mutate() -> dict[str, bool]:
        return {"ok": True}

    client = TestClient(app)
    first = client.get("/hello")
    assert first.status_code == 200
    assert first.text == "HELLO"
    assert hook.stored == [("/hello", 200, 5)]

    client.post("/mutate")
    assert hook.invalidated == ["*", "*"]


def test_rfc_if_none_match_candidates_and_wildcard() -> None:
    """If-None-Match matches wildcard and comma-separated ETag lists per RFC 9110."""
    assert match_if_none_match("*", 'W/"abc"')
    assert match_if_none_match('"other", W/"abc"', 'W/"abc"')
    assert match_if_none_match('"abc"', 'W/"abc"')
    assert not match_if_none_match('"nope"', 'W/"abc"')

    app = FastAPI()
    booster.attach(app)

    @app.get("/item")
    def item() -> Response:
        return Response("cached-item", media_type="text/plain", headers={"cache-control": "public"})

    client = TestClient(app)
    res1 = client.get("/item")
    etag = res1.headers["etag"]
    res2 = client.get("/item", headers={"if-none-match": f'"stale", {etag}'})
    assert res2.status_code == 304


def test_sqlite_state_store_persistence_and_integrity(tmp_path: Path) -> None:
    """Opt-in SQLiteStateStore persists snapshots/invalidations in WAL mode cleanly."""
    db_path = tmp_path / "booster_state.db"
    manager = WorkingManager()
    store = SQLiteStateStore(db_path)
    manager.state_store = store

    manager.invalidate("/posts", surgical=True)
    snap = manager.status()
    assert snap["plugins"]["cache"] == "FastMemoryCache"
    assert store.check_integrity() is True
    recent = store.recent_invalidations(limit=5)
    assert len(recent) == 1
    assert recent[0]["scope"] == "/posts"


def test_django_middleware_supports_policy_etag_and_status() -> None:
    """DjangoRocketMiddleware respects CachePolicy, 304 ETag matching, and status()."""
    from django.conf import settings
    from django.http import HttpResponse

    if not settings.configured:
        settings.configure(SECRET_KEY="test-secret")

    calls = 0

    def view(request: SimpleNamespace) -> HttpResponse:
        nonlocal calls
        calls += 1
        return HttpResponse(b"public-css", content_type="text/css", headers={"Cache-Control": "public, max-age=60"})

    middleware = DjangoRocketMiddleware(
        view,
        cache_policy=CachePolicy(include_paths=("/static/",), exclude_paths=("/static/private/",)),
    )

    def make_req(path: str, if_none_match: Optional[str] = None) -> SimpleNamespace:
        headers = {"Host": "example.test"}
        if if_none_match:
            headers["If-None-Match"] = if_none_match
        return SimpleNamespace(
            method="GET",
            path=path,
            scheme="https",
            headers=headers,
            META={"QUERY_STRING": ""},
            user=SimpleNamespace(is_authenticated=False),
        )

    res1 = middleware(make_req("/static/app.css"))
    assert res1.status_code == 200
    assert calls == 1
    etag = res1["ETag"]

    res2 = middleware(make_req("/static/app.css", if_none_match=f'"old", {etag}'))
    assert res2.status_code == 304
    assert calls == 1

    res3 = middleware(make_req("/static/private/secret.css"))
    assert res3.status_code == 200
    assert calls == 2

    status = middleware.get_status()
    assert status["metrics"]["bypass_reasons"]["route_not_selected"] == 1
    assert status["metrics"]["bypass_reasons"]["stored"] == 1


def test_server_stats_reports_package_version() -> None:
    """Dashboard stats endpoint reports actual booster.__version__ and active plugins."""
    from booster.server import app

    client = TestClient(app, base_url="http://127.0.0.1:5050", client=("127.0.0.1", 12345))
    response = client.get("/api/stats")
    assert response.status_code == 200
    payload = response.json()
    assert payload["version"] == booster.__version__
    assert "plugins" in payload
