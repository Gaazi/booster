"""Conservative ASGI caching and compression for explicitly public responses."""

import time
from pathlib import Path
from typing import Any, Callable

from booster.asgi_response import ASGIResponseOptimizer, parse_headers, representation_headers
from booster.http_policy import cached_response_age, request_cacheable
from booster.cache_policy import CachePolicy
from booster.invalidation import InvalidationBus, LocalInvalidationBus
from booster.manager import WorkingConfig, WorkingManager
from booster.plugins import PluginRegistry
from booster.bypass import CREDENTIALS as BYPASS_CREDENTIALS
from booster.bypass import METHOD as BYPASS_METHOD
from booster.bypass import PERSONALIZED as BYPASS_PERSONALIZED
from booster.bypass import POLICY as BYPASS_POLICY
from booster.bypass import REQUEST_DIRECTIVE as BYPASS_REQUEST_DIRECTIVE

parse_asgi_headers = parse_headers


class RocketBooster:
    """Accelerate public and static responses and adaptively optimize dynamic traffic."""

    def __init__(self, app: Any, cache_ttl: float = 300.0, max_cache_items: int = 2000,
                 enable_minification: bool = True, enable_compression: bool = True,
                 min_compress_size: int = 512, compress_dynamic: bool = False,
                 surgical_invalidation: bool = False,
                 cache_policy: CachePolicy | None = None,
                 max_cache_bytes: int = 64 * 1024 * 1024,
                 invalidation_bus: InvalidationBus | None = None,
                 allowed_vary: tuple[str, ...] = (),
                 plugins: PluginRegistry | None = None,
                 manager: WorkingManager | None = None,
                 state_db_path: str | Path | None = None,
                 _instance: "RocketBooster | None" = None) -> None:
        """Initialize bounded caches or share the instance exposed by attach."""
        if _instance is not None:
            self.__dict__.update(_instance.__dict__)
            self.app = app
            return
        self.app = app
        if manager is not None:
            self.manager = manager
        else:
            config = WorkingConfig(
                cache_ttl=cache_ttl, max_cache_items=max_cache_items,
                max_cache_bytes=max_cache_bytes, min_compress_size=min_compress_size,
                enable_minification=enable_minification, enable_compression=enable_compression,
                compress_dynamic=compress_dynamic, surgical_invalidation=surgical_invalidation,
                allowed_vary=allowed_vary, state_db_path=state_db_path,
            )
            self.manager = WorkingManager(config=config, cache_policy=cache_policy,
                                          registry=plugins, invalidation_bus=invalidation_bus)

    @property
    def cache(self) -> Any:
        """Return the active cache plugin managed by WorkingManager."""
        return self.manager.cache

    @property
    def compressor(self) -> Any:
        """Return the active compressor plugin managed by WorkingManager."""
        return self.manager.compressor

    @property
    def minifier(self) -> Any:
        """Return the active minifier plugin managed by WorkingManager."""
        return self.manager.minifier

    @property
    def telemetry(self) -> Any:
        """Return the active telemetry plugin managed by WorkingManager."""
        return self.manager.telemetry

    @property
    def bypass(self) -> Any:
        """Return the bypass reason tracker managed by WorkingManager."""
        return self.manager.bypass

    @property
    def cache_policy(self) -> CachePolicy:
        """Return the active route selection policy."""
        return self.manager.cache_policy

    @property
    def invalidation_bus(self) -> InvalidationBus | None:
        """Return the active shared invalidation bus or None."""
        return self.manager.invalidation_bus

    @invalidation_bus.setter
    def invalidation_bus(self, bus: InvalidationBus | None) -> None:
        """Swap the invalidation bus plugin cleanly."""
        self.manager.register_plugin("invalidation", bus or LocalInvalidationBus())

    @property
    def allowed_vary(self) -> tuple[str, ...]:
        """Return normalized allowed Vary headers."""
        return self.manager.allowed_vary

    @property
    def enable_minification(self) -> bool:
        """Return whether minification is enabled."""
        return self.manager.enable_minification

    @enable_minification.setter
    def enable_minification(self, value: bool) -> None:
        """Update minification flag on the manager."""
        self.manager.enable_minification = value

    @property
    def enable_compression(self) -> bool:
        """Return whether compression is enabled."""
        return self.manager.enable_compression

    @enable_compression.setter
    def enable_compression(self, value: bool) -> None:
        """Update compression flag on the manager."""
        self.manager.enable_compression = value

    @property
    def compress_dynamic(self) -> bool:
        """Return whether dynamic response compression is enabled."""
        return self.manager.compress_dynamic

    @compress_dynamic.setter
    def compress_dynamic(self, value: bool) -> None:
        """Update dynamic compression flag on the manager."""
        self.manager.compress_dynamic = value

    @property
    def surgical_invalidation(self) -> bool:
        """Return whether path-prefix invalidation is active."""
        return self.manager.surgical_invalidation

    @surgical_invalidation.setter
    def surgical_invalidation(self, value: bool) -> None:
        """Update surgical invalidation mode on the manager."""
        self.manager.surgical_invalidation = value

    @classmethod
    def attach(cls, app: Any, **kwargs: Any) -> "RocketBooster":
        """Register middleware and expose the cache actually serving the app."""
        if any(layer.cls is cls for layer in app.user_middleware):
            raise ValueError("Booster is already attached to this application")
        instance = cls(app=app.router, **kwargs)
        app.add_middleware(cls, _instance=instance, **kwargs)
        return instance

    def cache_key(self, scope: dict[str, Any], headers: dict[str, str]) -> str:
        """Isolate representations by scheme, host, path and query."""
        authority = scope.get("scheme", "http") + ":" + headers.get("host", "")
        raw_path = scope.get("raw_path", scope.get("path", "/").encode("utf-8")).decode("latin1")
        return self.cache.make_key("GET:" + authority, raw_path,
                                   scope.get("query_string", b""))

    async def __call__(self, scope: dict[str, Any], receive: Callable, send: Callable) -> None:
        """Accelerate static and public reads, optimize dynamic responses, and handle mutations."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        self.apply_pending_invalidations()
        method = scope.get("method", "GET").upper()
        path = scope.get("path", "/")
        if method in ("POST", "PUT", "DELETE", "PATCH"):
            await self._handle_mutation(scope, receive, send)
            return
        headers = parse_headers(scope.get("headers", []))
        if method != "GET" or not self.cache_policy.allows(path):
            self.bypass.record(BYPASS_METHOD if method != "GET" else BYPASS_POLICY)
            await self.app(scope, receive, send)
            return

        reason = self._bypass_reason(scope, headers)
        if reason is not None:
            self.bypass.record(reason)
            if self.compress_dynamic:
                await self._passthrough_and_cache(scope, receive, send, path, headers)
            else:
                await self.app(scope, receive, send)
            return

        if await self._handle_get(scope, receive, send, path, headers):
            return
        await self._passthrough_and_cache(scope, receive, send, path, headers)

    def _bypass_reason(self, scope: dict[str, Any], headers: dict[str, str]) -> str | None:
        """Explain why this request may not use the shared cache."""
        if any(scope.get(key) for key in ("user", "auth", "session")):
            return BYPASS_PERSONALIZED
        if headers.get("cookie") or headers.get("authorization"):
            return BYPASS_CREDENTIALS
        if not request_cacheable(headers):
            return BYPASS_REQUEST_DIRECTIVE
        return None

    async def _handle_mutation(self, scope: dict[str, Any], receive: Callable, send: Callable) -> None:
        """Invalidate before and after writes, including failed or concurrent writes."""
        path = scope.get("path", "/")
        self.bypass.record(BYPASS_METHOD)
        self._invalidate(path)
        try:
            await self.app(scope, receive, send)
        finally:
            self._invalidate(path)

    def _invalidate(self, path: str) -> None:
        """Keep full invalidation safe by default for cross-route dependencies."""
        self.manager.invalidate(path)

    def publish_invalidation(self, prefix: str) -> None:
        """Tell the other workers that cached reads are no longer valid."""
        self.manager.publish_invalidation(prefix)

    def apply_pending_invalidations(self) -> None:
        """Apply the invalidation notices published by the other workers."""
        self.manager.sync_invalidations()

    def clear_cache(self) -> None:
        """Clear the local cache and tell the other workers to clear theirs."""
        self.manager.clear()

    async def _handle_get(self, scope: dict[str, Any], receive: Callable, send: Callable,
                          path: str, headers: dict[str, str]) -> bool:
        """Serve a public cached representation or its conditional response."""
        cached = self.cache.get(self.cache_key(scope, headers))
        if cached is None:
            return False
        start = time.perf_counter()
        if self.manager.match_etag(headers.get("if-none-match"), cached.etag):
            await self._send_304(send, cached)
            size, encoding, status = 0, None, 304
        else:
            body, encoding = cached.body, None
            if self.enable_compression:
                body, encoding = self.compressor.compress(body, cached.content_type,
                                                          headers.get("accept-encoding", ""))
            stored_headers = [(key, value) for key, value in cached.headers if key.lower() != b"age"]
            stored_headers.append((b"age", self._age_value(cached)))
            await self._send_cached(send, cached.status_code, cached.content_type, body,
                                    cached.etag, encoding, stored_headers)
            size, status = len(body), cached.status_code
        self.telemetry.record_request("GET", "[redacted]", status,
                                     (time.perf_counter() - start) * 1000, True,
                                     len(cached.body), size, encoding or "none")
        return True

    async def _send_304(self, send: Callable, cached: Any) -> None:
        """Retain origin cache and security headers on conditional cache hits."""
        headers = representation_headers(cached.headers, b"", cached.etag, None)
        headers = [(key, value) for key, value in headers if key.lower() not in
                   {b"content-length", b"content-type", b"age"}]
        headers.append((b"age", self._age_value(cached)))
        await send({"type": "http.response.start", "status": 304, "headers": headers})
        await send({"type": "http.response.body", "body": b""})

    @staticmethod
    def _age_value(cached: Any) -> bytes:
        """Report the origin age plus the time the entry spent in this cache."""
        return cached_response_age(cached.headers, cached.created_at).encode("ascii")

    async def _send_cached(self, send: Callable, status: int, content_type: str, body: bytes,
                           etag: str, encoding: str | None,
                           stored_headers: list[tuple[bytes, bytes]]) -> None:
        """Send cached content with validators matching the transformed bytes."""
        headers = representation_headers(stored_headers, body, etag, encoding)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    async def _passthrough_and_cache(self, scope: dict[str, Any], receive: Callable,
                                     send: Callable, path: str, req_headers: dict[str, str]) -> None:
        """Optimize a bounded response while respecting ASGI streaming semantics."""
        await self.app(scope, receive, ASGIResponseOptimizer(self, scope, send))

    def get_status(self) -> dict[str, Any]:
        """Return a host-dashboard snapshot without credentials, URLs or payloads."""
        return self.manager.status()
