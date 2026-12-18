"""Central WorkingManager coordinating modular Booster plugins and request lifecycle."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from booster.bypass import STORED, TOO_LARGE, BypassTracker
from booster.cache import FastMemoryCache
from booster.cache_policy import CachePolicy
from booster.compressor import ResponseCompressor
from booster.invalidation import FULL_CLEAR, InvalidationBus, LocalInvalidationBus
from booster.minifier import FastMinifier
from booster.plugins import BoosterHookPlugin, PluginRegistry
from booster.state_store import SQLiteStateStore
from booster.telemetry import TelemetryTracker


def match_if_none_match(header_value: Optional[str], etag: Optional[str]) -> bool:
    """Compare RFC 9110 If-None-Match header candidates against an entity tag."""
    if not header_value or not etag:
        return False
    target = etag.strip().removeprefix("W/")
    for candidate in header_value.split(","):
        token = candidate.strip()
        if token == "*" or token.removeprefix("W/") == target:
            return True
    return False


@dataclass(frozen=True)
class WorkingConfig:
    """Typed configuration for WorkingManager defaults."""

    cache_ttl: float = 300.0
    max_cache_items: int = 2000
    max_cache_bytes: int = 64 * 1024 * 1024
    min_compress_size: int = 512
    enable_minification: bool = True
    enable_compression: bool = True
    compress_dynamic: bool = False
    surgical_invalidation: bool = False
    allowed_vary: Tuple[str, ...] = ()
    state_db_path: Optional[str | Path] = None


class WorkingManager:
    """Coordinate modular cache, minifier, compressor, invalidation, and telemetry plugins."""

    def __init__(
        self,
        config: Optional[WorkingConfig] = None,
        cache_policy: Optional[CachePolicy] = None,
        registry: Optional[PluginRegistry] = None,
        invalidation_bus: Optional[InvalidationBus] = None,
    ) -> None:
        """Initialize WorkingManager with zero-dependency default plugins unless overridden."""
        cfg = config or WorkingConfig()
        self.config = cfg
        self.cache_policy = cache_policy or CachePolicy()
        self.bypass = BypassTracker()
        self.shared_invalidation = invalidation_bus is not None
        self.allowed_vary = tuple(field.lower() for field in cfg.allowed_vary)
        self.enable_minification = cfg.enable_minification
        self.enable_compression = cfg.enable_compression
        self.compress_dynamic = cfg.compress_dynamic
        self.surgical_invalidation = cfg.surgical_invalidation
        self.registry = registry or PluginRegistry()
        self._ensure_default_plugins(cfg, invalidation_bus)
        self.state_store = SQLiteStateStore(cfg.state_db_path) if cfg.state_db_path else None

    def _ensure_default_plugins(
        self, cfg: WorkingConfig, invalidation_bus: Optional[InvalidationBus]
    ) -> None:
        """Populate default lightweight plugins only for slots left unregistered."""
        if self.registry.get("cache") is None:
            self.registry.register(
                "cache",
                FastMemoryCache(
                    max_items=cfg.max_cache_items,
                    default_ttl=cfg.cache_ttl,
                    max_bytes=cfg.max_cache_bytes,
                ),
            )
        if self.registry.get("compressor") is None:
            self.registry.register("compressor", ResponseCompressor(min_size=cfg.min_compress_size))
        if self.registry.get("minifier") is None:
            self.registry.register("minifier", FastMinifier())
        if self.registry.get("telemetry") is None:
            self.registry.register("telemetry", TelemetryTracker())
        if invalidation_bus is not None:
            self.registry.register("invalidation", invalidation_bus)
        elif self.registry.get("invalidation") is None:
            self.registry.register("invalidation", LocalInvalidationBus())
        else:
            self.shared_invalidation = not isinstance(self.registry.get("invalidation"), LocalInvalidationBus)

    @property
    def cache(self) -> Any:
        """Return the active cache plugin."""
        return self.registry.get("cache")

    @property
    def compressor(self) -> Any:
        """Return the active compressor plugin."""
        return self.registry.get("compressor")

    @property
    def minifier(self) -> Any:
        """Return the active minifier plugin."""
        return self.registry.get("minifier")

    @property
    def telemetry(self) -> Any:
        """Return the active telemetry plugin."""
        return self.registry.get("telemetry")

    @property
    def invalidation_bus(self) -> Optional[InvalidationBus]:
        """Return the configured shared invalidation bus, or None when process-local."""
        bus = self.registry.get("invalidation")
        return None if isinstance(bus, LocalInvalidationBus) else bus

    def register_plugin(self, role: str, plugin: Any, name: Optional[str] = None) -> None:
        """Swap an active role plugin at runtime or setup time."""
        self.registry.register(role, plugin, name=name)
        if role == "invalidation":
            self.shared_invalidation = not isinstance(plugin, LocalInvalidationBus)

    def add_hook(self, plugin: BoosterHookPlugin) -> None:
        """Attach an optional lifecycle hook plugin."""
        self.registry.add_hook(plugin)

    def sync_invalidations(self) -> None:
        """Drain peer notices from the invalidation plugin and apply them locally."""
        bus = self.registry.get("invalidation")
        if bus is None:
            return
        for notice in bus.drain():
            if notice == FULL_CLEAR:
                self.cache.clear()
            else:
                self.cache.invalidate_path_prefix(notice)
            self._notify_invalidate(notice)

    def publish_invalidation(self, prefix: str) -> None:
        """Publish an invalidation scope to peer workers when shared bus is active."""
        bus = self.invalidation_bus
        if bus is not None:
            bus.publish(prefix)

    def invalidate(self, path: str, surgical: Optional[bool] = None) -> None:
        """Invalidate local cache and notify peers and lifecycle hooks."""
        use_surgical = self.surgical_invalidation if surgical is None else surgical
        scope = path if use_surgical else FULL_CLEAR
        if use_surgical:
            self.cache.invalidate_path_prefix(path)
        else:
            self.cache.clear()
        self.publish_invalidation(scope)
        self._notify_invalidate(scope)
        if self.state_store is not None:
            self.state_store.record_invalidation(scope)

    def clear(self) -> None:
        """Flush local cache, notify peers, and trigger invalidation hooks."""
        self.cache.clear()
        self.publish_invalidation(FULL_CLEAR)
        self._notify_invalidate(FULL_CLEAR)
        if self.state_store is not None:
            self.state_store.record_invalidation(FULL_CLEAR)

    def optimize_public(
        self,
        path: str,
        key: str,
        generation: int,
        original_headers: List[Tuple[bytes, bytes]],
        raw_body: bytes,
        content_type: str,
        accept_encoding: str,
        ttl: float,
    ) -> Tuple[bytes, Optional[str], Optional[str]]:
        """Minify, store in cache plugin, run store hooks, and compress for client."""
        body = self.minifier.minify(raw_body, content_type) if self.enable_minification else raw_body
        entry = self.cache.set_if_current(generation, key, path, 200, original_headers, body, content_type, ttl)
        admitted_limit = getattr(self.cache, "max_bytes", None)
        header_bytes = sum(len(k) + len(v) for k, v in original_headers)
        if entry is not None and (admitted_limit is None or len(body) + header_bytes <= admitted_limit):
            self.bypass.record(STORED)
            self._notify_store(path, 200, len(body))
        elif entry is not None:
            self.bypass.record(TOO_LARGE)
        etag = entry.etag if entry is not None else None
        encoding: Optional[str] = None
        if self.enable_compression:
            body, encoding = self.compressor.compress(body, content_type, accept_encoding)
        return body, encoding, etag

    def optimize_dynamic(
        self, raw_body: bytes, content_type: str, accept_encoding: str
    ) -> Tuple[bytes, Optional[str]]:
        """Minify and compress dynamic responses without storing in shared cache."""
        body = self.minifier.minify(raw_body, content_type) if self.enable_minification else raw_body
        if not self.enable_compression:
            return body, None
        return self.compressor.compress(body, content_type, accept_encoding)

    def match_etag(self, header_value: Optional[str], etag: Optional[str]) -> bool:
        """Compare conditional If-None-Match header against cached entity tag."""
        return match_if_none_match(header_value, etag)

    def _notify_store(self, path: str, status_code: int, size: int) -> None:
        """Invoke registered store hooks."""
        for hook in self.registry.hooks():
            if hasattr(hook, "on_store"):
                hook.on_store(path, status_code, size)

    def _notify_invalidate(self, scope: str) -> None:
        """Invoke registered invalidation hooks."""
        for hook in self.registry.hooks():
            if hasattr(hook, "on_invalidate"):
                hook.on_invalidate(scope)

    def status(self) -> Dict[str, Any]:
        """Return a redacted operator snapshot with active plugins and telemetry."""
        from booster import __version__

        metrics = self.telemetry.get_stats()
        metrics.pop("recent_logs", None)
        metrics["bypass_reasons"] = self.bypass.get_counts()
        snapshot = {
            "active": True,
            "version": __version__,
            "cache": self.cache.get_stats(),
            "metrics": metrics,
            "plugins": self.registry.list_plugins(),
            "configuration": {
                "cache_ttl_seconds": self.cache.default_ttl,
                "include_paths": self.cache_policy.include_paths,
                "exclude_paths": self.cache_policy.exclude_paths,
                "compression": self.enable_compression,
                "minification": self.enable_minification,
                "dynamic_compression": self.compress_dynamic,
                "surgical_invalidation": self.surgical_invalidation,
                "invalidation": "shared" if self.shared_invalidation else "process",
                "allowed_vary": list(self.allowed_vary),
            },
        }
        if self.state_store is not None:
            self.state_store.save_snapshot(snapshot)
        return snapshot
