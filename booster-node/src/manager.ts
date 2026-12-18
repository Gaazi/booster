/** Central WorkingManager coordinating modular Node plugins and lifecycle events. */
import { BypassTracker } from "./bypass.ts";
import { FastMemoryCache } from "./cache.ts";
import { ResponseCompressor } from "./compressor.ts";
import { FULL_CLEAR, LocalInvalidationBus } from "./invalidation.ts";
import type { InvalidationBus } from "./invalidation.ts";
import { FastMinifier } from "./minifier.ts";
import { PluginRegistry } from "./plugins.ts";
import type { BoosterHookPlugin, CachePlugin, CompressorPlugin, MinifierPlugin } from "./plugins.ts";
import type { BoosterOptions, EngineCounters, EngineState } from "./engine-types.ts";
import { buildStatus } from "./status.ts";
import type { StatusSnapshot } from "./status.ts";

/** Coordinate modular plugins, invalidations, and telemetry for booster-node. */
export class WorkingManager {
  public readonly registry: PluginRegistry;
  public readonly engine: EngineState;

  constructor(options: BoosterOptions = {}) {
    this.registry = options.plugins ?? new PluginRegistry();
    const bus = options.invalidationBus ?? this.registry.get<InvalidationBus>("invalidation") ?? new LocalInvalidationBus();
    if (!this.registry.get("cache")) {
      this.registry.register("cache", new FastMemoryCache(options.maxItems ?? 2000, options.ttl ?? 300, options.maxCacheBytes));
    }
    if (!this.registry.get("compressor")) {
      this.registry.register("compressor", new ResponseCompressor(options.minCompressSize ?? 512));
    }
    if (!this.registry.get("minifier")) {
      this.registry.register("minifier", new FastMinifier());
    }
    this.registry.register("invalidation", bus);
    for (const hook of options.hooks ?? []) this.registry.addHook(hook);

    const counters: EngineCounters = { totalRequests: 0, cacheHits: 0, cacheMisses: 0 };
    this.engine = {
      cache: this.registry.get<CachePlugin>("cache")!,
      compressor: this.registry.get<CompressorPlugin>("compressor")!,
      minifier: this.registry.get<MinifierPlugin>("minifier")!,
      options,
      generation: 0,
      bus,
      sharedInvalidation: options.invalidationBus !== undefined || !(bus instanceof LocalInvalidationBus),
      bypass: new BypassTracker(),
      counters,
      registry: this.registry,
    };
  }

  /** Attach an optional lifecycle hook plugin. */
  public addHook(plugin: BoosterHookPlugin): void {
    this.registry.addHook(plugin);
  }

  /** Drain peer invalidation notices and apply them to the active cache plugin. */
  public syncInvalidations(): void {
    for (const notice of this.engine.bus.drain()) {
      this.engine.generation++;
      if (notice === FULL_CLEAR) this.engine.cache.clear();
      else this.engine.cache.invalidatePrefix(notice);
      this.notifyInvalidate(notice);
    }
  }

  /** Invalidate local cache, advance generation, publish notice, and notify hooks. */
  public invalidate(scope = FULL_CLEAR): void {
    this.engine.generation++;
    if (scope === FULL_CLEAR) this.engine.cache.clear();
    else this.engine.cache.invalidatePrefix(scope);
    this.engine.bus.publish(scope);
    this.notifyInvalidate(scope);
  }

  /** Notify registered hooks when a response enters the cache. */
  public notifyStore(path: string, statusCode: number, size: number): void {
    for (const hook of this.registry.hooks()) hook.onStore?.(path, statusCode, size);
  }

  /** Notify registered hooks on cache invalidation. */
  public notifyInvalidate(scope: string): void {
    for (const hook of this.registry.hooks()) hook.onInvalidate?.(scope);
  }

  /** Return a safe operator snapshot including active plugins. */
  public status(): StatusSnapshot {
    return buildStatus(this.engine);
  }
}
