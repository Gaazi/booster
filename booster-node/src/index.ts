/** TypeScript-owned Express/Connect middleware with conservative public caching. */
import { FastMemoryCache, CacheEntry } from "./cache.ts";
import { ResponseCompressor } from "./compressor.ts";
import { FastMinifier } from "./minifier.ts";
import { requestAllowed, responseBlocksCache, routeAllowed } from "./policy.ts";
import { interceptResponse, serveCached } from "./response.ts";
import { guardExplicitHeaders } from "./header-guard.ts";
import { REASONS } from "./bypass.ts";
import { FULL_CLEAR } from "./invalidation.ts";
import { WorkingManager } from "./manager.ts";
import { PluginRegistry } from "./plugins.ts";
import type { StatusSnapshot } from "./status.ts";
import type { BoosterOptions, BoosterMiddleware, EngineState, ResponseContext } from "./engine-types.ts";
export type { BoosterOptions, BoosterMiddleware, NextFunction } from "./engine-types.ts";
export type { CompressionResult } from "./compressor.ts";
export { BypassTracker, REASONS } from "./bypass.ts";
export { FileInvalidationBus, LocalInvalidationBus, FULL_CLEAR } from "./invalidation.ts";
export type { InvalidationBus } from "./invalidation.ts";
export { WorkingManager } from "./manager.ts";
export { PluginRegistry } from "./plugins.ts";
export type { BoosterHookPlugin, CachePlugin, CompressorPlugin, MinifierPlugin, PluginRole } from "./plugins.ts";
export { buildStatus } from "./status.ts";
export type { StatusSnapshot } from "./status.ts";
export { loadSiteConfig, siteConfigFrom, optionsFrom } from "./site-config.ts";
export type { SiteConfig } from "./site-config.ts";
export { routeAllowed } from "./policy.ts";
export type { RoutePolicy } from "./policy.ts";

export const STATIC_EXTENSIONS: string[] = [
  ".css", ".js", ".mjs", ".woff", ".woff2", ".ttf", ".eot", ".otf",
  ".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".map"
];

/** Classify assets for callers; extensions never override credential privacy. */
export function isStaticAsset(path: string): boolean {
  const clean = (path || "").split("?")[0].toLowerCase();
  return ["/static/", "/assets/", "/public/"].some(prefix => clean.startsWith(prefix))
    || STATIC_EXTENSIONS.some(extension => clean.endsWith(extension));
}

/** Clear before/after mutations and invalidate older in-flight capture contexts. */
function trackMutation(manager: WorkingManager, ctx: ResponseContext): void {
  const invalidate = (): void => {
    manager.invalidate(FULL_CLEAR);
  };
  invalidate();
  ctx.res.once("finish", invalidate);
  ctx.res.once("close", invalidate);
}

/** Record why this request may not use the shared cache. */
function bypassReason(ctx: ResponseContext): string | null {
  const {req} = ctx;
  if (req.user !== undefined || req.session !== undefined || req.auth !== undefined) return REASONS.PERSONALIZED;
  if ("cookie" in req.headers || "authorization" in req.headers) return REASONS.CREDENTIALS;
  if (!requestAllowed(req)) return REASONS.REQUEST_DIRECTIVE;
  return null;
}

/** Construct one bounded engine via WorkingManager while preserving the existing API. */
export function booster(options: BoosterOptions = {}): BoosterMiddleware {
  const manager = new WorkingManager(options);
  const engine: EngineState = manager.engine;
  const middleware = ((req, res, next): void => {
    const url = req.originalUrl || req.url || "/";
    const path = url.split("?")[0];
    manager.syncInvalidations();
    engine.counters.totalRequests++;
    const selected = routeAllowed(path, options);
    const ctx: ResponseContext = {
      engine, req, res, path, generation: engine.generation,
      key: JSON.stringify([req.headers.host || "", url]),
      eligible: selected && requestAllowed(req) && !responseBlocksCache(res, options.allowedVary ?? []),
    };
    if (req.method !== "GET") guardExplicitHeaders(res);
    if (["POST", "PUT", "PATCH", "DELETE"].includes(req.method || "")) {
      engine.bypass.record(REASONS.METHOD);
      trackMutation(manager, ctx); next(); return;
    }
    if (!["GET", "HEAD"].includes(req.method || "")) {
      engine.bypass.record(REASONS.METHOD);
      next(); return;
    }
    if (!selected) engine.bypass.record(REASONS.POLICY);
    else {
      const reason = bypassReason(ctx);
      if (reason) engine.bypass.record(reason);
    }
    const cached = ctx.eligible ? engine.cache.get(ctx.key) : null;
    if (cached) {
      engine.counters.cacheHits++;
      serveCached(ctx, cached);
      return;
    }
    engine.counters.cacheMisses++;
    if (req.method === "GET" && selected) interceptResponse(ctx);
    next();
  }) as BoosterMiddleware;
  middleware.status = (): StatusSnapshot => manager.status();
  return middleware;
}

export { FastMemoryCache, CacheEntry, ResponseCompressor, FastMinifier };
