"""Django public-response caching with privacy and content-length safeguards."""

from typing import Any, Callable, Optional

from booster.bypass import CREDENTIALS, METHOD, POLICY, REQUEST_DIRECTIVE, RESPONSE_DIRECTIVE, STATUS, STORED, STREAMED, TOO_LARGE
from booster.cache_policy import CachePolicy
from booster.http_policy import (cached_response_age, is_static_asset, request_cacheable,
                                 response_cacheable, response_ttl)
from booster.invalidation import InvalidationBus, LocalInvalidationBus
from booster.manager import WorkingConfig, WorkingManager
from booster.plugins import PluginRegistry


class DjangoRocketMiddleware:
    """Cache only explicitly public, bounded and non-streaming Django responses."""

    def __init__(
        self,
        get_response: Callable,
        allowed_vary: tuple[str, ...] = (),
        cache_policy: Optional[CachePolicy] = None,
        max_cache_bytes: int = 64 * 1024 * 1024,
        cache_ttl: float = 300.0,
        enable_minification: bool = True,
        invalidation_bus: Optional[InvalidationBus] = None,
        plugins: Optional[PluginRegistry] = None,
        manager: Optional[WorkingManager] = None,
    ) -> None:
        """Initialize the downstream callable and modular WorkingManager."""
        self.get_response = get_response
        if manager is not None:
            self.manager = manager
        else:
            config = WorkingConfig(
                cache_ttl=cache_ttl,
                max_cache_items=1000,
                max_cache_bytes=max_cache_bytes,
                enable_minification=enable_minification,
                enable_compression=False,
                allowed_vary=allowed_vary,
            )
            self.manager = WorkingManager(
                config=config,
                cache_policy=cache_policy,
                registry=plugins,
                invalidation_bus=invalidation_bus,
            )

    @property
    def cache(self) -> Any:
        """Return the active cache plugin."""
        return self.manager.cache

    @property
    def compressor(self) -> Any:
        """Return the active compressor plugin."""
        return self.manager.compressor

    @property
    def minifier(self) -> Any:
        """Return the active minifier plugin."""
        return self.manager.minifier

    @property
    def telemetry(self) -> Any:
        """Return the active telemetry plugin."""
        return self.manager.telemetry

    @property
    def bypass(self) -> Any:
        """Return the bypass reason tracker."""
        return self.manager.bypass

    @property
    def allowed_vary(self) -> tuple[str, ...]:
        """Return normalized allowed Vary headers."""
        return self.manager.allowed_vary

    @property
    def invalidation_bus(self) -> Optional[InvalidationBus]:
        """Return the active shared invalidation bus or None."""
        return self.manager.invalidation_bus

    @invalidation_bus.setter
    def invalidation_bus(self, bus: Optional[InvalidationBus]) -> None:
        """Swap the invalidation bus plugin cleanly."""
        self.manager.register_plugin("invalidation", bus or LocalInvalidationBus())

    def get_status(self) -> dict[str, Any]:
        """Return an operator snapshot without credentials, URLs, or payloads."""
        return self.manager.status()

    def clear_cache(self) -> None:
        """Clear cached responses and notify peer workers."""
        self.manager.clear()

    def __call__(self, request: Any) -> Any:
        """Bypass personalized requests and invalidate derived reads around writes."""
        self.manager.sync_invalidations()
        method = request.method.upper()
        if method in {"POST", "PUT", "DELETE", "PATCH"}:
            self.manager.bypass.record(METHOD)
            self.manager.invalidate(request.path)
            try:
                return self.get_response(request)
            finally:
                self.manager.invalidate(request.path)
        headers = {k.lower(): v for k, v in request.headers.items()}
        is_static = is_static_asset(request.path)
        if method != "GET":
            self.manager.bypass.record(METHOD)
            return self.get_response(request)
        if not self.manager.cache_policy.allows(request.path):
            self.manager.bypass.record(POLICY)
            return self.get_response(request)
        if getattr(getattr(request, "user", None), "is_authenticated", False):
            self.manager.bypass.record(CREDENTIALS)
            return self.get_response(request)
        if headers.get("cookie") or headers.get("authorization"):
            self.manager.bypass.record(CREDENTIALS)
            return self.get_response(request)
        if not request_cacheable(headers):
            self.manager.bypass.record(REQUEST_DIRECTIVE)
            return self.get_response(request)
        query = request.META.get("QUERY_STRING", "").encode("latin1")
        key = self.cache.make_key("GET:" + request.scheme + ":" + headers.get("host", ""), request.path, query)
        cached = self.cache.get(key)
        if cached:
            return self._cached_response(cached, headers.get("if-none-match"))
        generation = self.cache.generation
        response = self.get_response(request)
        return self._store_response(request.path, key, response, generation, is_static=is_static)

    def _cached_response(self, cached: Any, if_none_match: Optional[str] = None) -> Any:
        """Restore headers with a length matching the cached representation."""
        from django.http import HttpResponse
        if self.manager.match_etag(if_none_match, cached.etag):
            response = HttpResponse(b"", status=304)
            for name, value in cached.headers:
                if name.lower() not in {b"content-length", b"content-type", b"etag", b"age"}:
                    response[name.decode("latin1")] = value.decode("latin1")
            response["ETag"] = cached.etag
            response["Age"] = cached_response_age(cached.headers, cached.created_at)
            return response
        response = HttpResponse(cached.body, status=cached.status_code, content_type=cached.content_type)
        for name, value in cached.headers:
            if name.lower() not in {b"content-length", b"etag", b"content-md5", b"digest", b"content-digest", b"repr-digest"}:
                response[name.decode("latin1")] = value.decode("latin1")
        response["Content-Length"] = str(len(cached.body))
        response["ETag"] = cached.etag
        response["Age"] = cached_response_age(cached.headers, cached.created_at)
        return response

    def _store_response(self, path: str, key: str, response: Any, generation: int,
                        is_static: bool = False) -> Any:
        """Cache only a public response and correct validators after minification."""
        headers = {k.lower(): v for k, v in response.items()}
        if response.status_code != 200:
            self.manager.bypass.record(STATUS)
            return response
        if response.streaming:
            self.manager.bypass.record(STREAMED)
            return response
        if response.cookies or not response_cacheable(headers, is_static=is_static, allowed_vary=self.allowed_vary):
            self.manager.bypass.record(RESPONSE_DIRECTIVE)
            return response
        if len(response.content) > 2_000_000:
            self.manager.bypass.record(TOO_LARGE)
            return response
        content_type = response.get("Content-Type", "text/html")
        if self.manager.enable_minification:
            response.content = self.minifier.minify(response.content, content_type)
        for name in ("ETag", "Content-MD5", "Digest", "Content-Digest", "Repr-Digest"):
            if response.has_header(name):
                del response[name]
        response["Content-Length"] = str(len(response.content))
        entry = self.cache.set_if_current(generation, key, path, 200,
                                          [(k.encode("latin1"), v.encode("latin1")) for k, v in response.items()],
                                          response.content, content_type,
                                          response_ttl(headers, self.cache.default_ttl))
        if entry:
            response["ETag"] = entry.etag
            self.manager.bypass.record(STORED)
            self.manager._notify_store(path, 200, len(response.content))
        return response
