"""Lightweight plugin contracts and registry for Booster."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Protocol, Tuple, runtime_checkable


@runtime_checkable
class CachePlugin(Protocol):
    """Contract for bounded in-memory or custom response cache backends."""

    generation: int
    default_ttl: float
    max_bytes: int

    def make_key(self, method: str, path: str, query: bytes = b"") -> str:
        """Compute a collision-safe representation key."""

    def get(self, key: str) -> Any:
        """Return a fresh cached entry or None."""

    def set(self, key: str, path: str, status_code: int, headers: List[Tuple[bytes, bytes]],
            body: bytes, content_type: str = "text/html", ttl: Optional[float] = None) -> Any:
        """Store an entry within configured budgets."""

    def set_if_current(self, generation: int, *args: Any) -> Any:
        """Store only if no invalidation occurred since generation."""

    def delete(self, key: str) -> bool:
        """Remove a single cached entry."""

    def invalidate_path_prefix(self, prefix: str) -> int:
        """Invalidate entries matching path prefix."""

    def clear(self) -> None:
        """Clear all entries and advance generation."""

    def count(self) -> int:
        """Return active entry count."""

    def get_stats(self) -> Dict[str, int]:
        """Return bounded memory counters."""


@runtime_checkable
class MinifierPlugin(Protocol):
    """Contract for conservative payload minifiers."""

    def minify(self, content: bytes, content_type: str) -> bytes:
        """Minify content bytes safely according to content_type."""


@runtime_checkable
class CompressorPlugin(Protocol):
    """Contract for negotiated response compressors."""

    min_size: int

    def compress(self, content: bytes, content_type: str,
                 accept_encoding: str) -> Tuple[bytes, Optional[str]]:
        """Compress eligible payloads and return (bytes, encoding)."""


@runtime_checkable
class TelemetryPlugin(Protocol):
    """Contract for request telemetry collectors."""

    def record_request(self, method: str, path: str, status: int, duration_ms: float,
                       cache_hit: bool, original_bytes: int, final_bytes: int,
                       encoding: str = "none") -> None:
        """Record one processed request."""

    def get_stats(self) -> Dict[str, Any]:
        """Return aggregate telemetry metrics."""

    def reset(self) -> None:
        """Reset telemetry counters."""


@runtime_checkable
class BoosterHookPlugin(Protocol):
    """Optional lifecycle hook plugin for store and invalidation events."""

    name: str

    def on_store(self, path: str, status_code: int, size: int) -> None:
        """Observe a response stored in cache."""

    def on_invalidate(self, scope: str) -> None:
        """Observe a cache invalidation scope."""


VALID_ROLES = frozenset({"cache", "minifier", "compressor", "telemetry", "invalidation"})


class PluginRegistry:
    """Lightweight registry for swappable Booster plugins and lifecycle hooks."""

    def __init__(self) -> None:
        """Initialize empty plugin slots and ordered lifecycle hooks."""
        self._slots: Dict[str, Tuple[str, Any]] = {}
        self._hooks: List[BoosterHookPlugin] = []

    def register(self, role: str, plugin: Any, name: Optional[str] = None) -> None:
        """Register or swap a plugin for a core role."""
        if role not in VALID_ROLES:
            raise ValueError(f"Unknown plugin role: {role!r}")
        if plugin is None:
            raise ValueError(f"Plugin for {role!r} cannot be None")
        plugin_name = (name or type(plugin).__name__).strip()
        if not plugin_name:
            raise ValueError("Plugin name cannot be empty")
        self._slots[role] = (plugin_name, plugin)

    def get(self, role: str) -> Any:
        """Return the registered plugin for role or None."""
        entry = self._slots.get(role)
        return entry[1] if entry is not None else None

    def add_hook(self, plugin: BoosterHookPlugin) -> None:
        """Attach a named lifecycle hook plugin, replacing any duplicate name."""
        plugin_name = getattr(plugin, "name", "").strip()
        if not plugin_name:
            raise ValueError("Hook plugin must define a non-empty name")
        self._hooks = [item for item in self._hooks if item.name != plugin_name]
        self._hooks.append(plugin)

    def remove_hook(self, name: str) -> bool:
        """Detach a lifecycle hook plugin by name."""
        before = len(self._hooks)
        self._hooks = [item for item in self._hooks if item.name != name]
        return len(self._hooks) < before

    def hooks(self) -> Tuple[BoosterHookPlugin, ...]:
        """Return registered lifecycle hooks in execution order."""
        return tuple(self._hooks)

    def list_plugins(self) -> Dict[str, Any]:
        """Expose safe active plugin names without leaking configuration data."""
        slots = {role: name for role, (name, _) in sorted(self._slots.items())}
        slots["hooks"] = [hook.name for hook in self._hooks]
        return slots
