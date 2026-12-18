/** Lightweight plugin contracts and registry for booster-node. */
import type { CacheEntry, CacheHeaders } from "./cache.ts";
import type { CompressionResult } from "./compressor.ts";

export interface CachePlugin {
  readonly defaultTTL: number;
  readonly maxItems: number;
  readonly maxCacheBytes: number;
  readonly residentBytes: number;
  readonly size: number;
  makeKey(method: string, path: string, query?: string): string;
  get(key: string): CacheEntry | null;
  set(key: string, path: string, statusCode: number, headers: CacheHeaders,
      body: Buffer | string, contentType: string, ttl?: number): CacheEntry;
  delete(key: string): boolean;
  invalidatePrefix(prefix: string): number;
  clear(): void;
}

export interface CompressorPlugin {
  readonly minSize: number;
  compress(content: Buffer, contentType: string, acceptEncoding: string): CompressionResult;
}

export interface MinifierPlugin {
  minify(content: Buffer, contentType: string): Buffer;
}

export interface BoosterHookPlugin {
  readonly name: string;
  onStore?(path: string, statusCode: number, size: number): void;
  onInvalidate?(scope: string): void;
}

export type PluginRole = "cache" | "compressor" | "minifier" | "invalidation";

const VALID_ROLES = new Set<string>(["cache", "compressor", "minifier", "invalidation"]);

/** Lightweight registry for swappable Node engine plugins and lifecycle hooks. */
export class PluginRegistry {
  private readonly slots: Map<string, { name: string; plugin: unknown }>;
  private hookList: BoosterHookPlugin[];

  constructor() {
    this.slots = new Map();
    this.hookList = [];
  }

  /** Register or swap a plugin implementation for a core role. */
  public register(role: PluginRole, plugin: unknown, name?: string): void {
    if (!VALID_ROLES.has(role)) throw new Error(`Unknown plugin role: ${role}`);
    if (plugin === null || plugin === undefined) throw new Error(`Plugin for ${role} cannot be empty`);
    const resolvedName = (name ?? (plugin as { constructor?: { name?: string } }).constructor?.name ?? role).trim();
    if (!resolvedName) throw new Error("Plugin name cannot be empty");
    this.slots.set(role, { name: resolvedName, plugin });
  }

  /** Return the registered plugin for role or null. */
  public get<T = unknown>(role: PluginRole): T | null {
    const entry = this.slots.get(role);
    return entry ? (entry.plugin as T) : null;
  }

  /** Attach a named lifecycle hook plugin, replacing any duplicate name. */
  public addHook(plugin: BoosterHookPlugin): void {
    const name = (plugin.name || "").trim();
    if (!name) throw new Error("Hook plugin must define a non-empty name");
    this.hookList = this.hookList.filter((item) => item.name !== name);
    this.hookList.push(plugin);
  }

  /** Detach a lifecycle hook plugin by name. */
  public removeHook(name: string): boolean {
    const before = this.hookList.length;
    this.hookList = this.hookList.filter((item) => item.name !== name);
    return this.hookList.length < before;
  }

  /** Return registered lifecycle hooks in execution order. */
  public hooks(): readonly BoosterHookPlugin[] {
    return this.hookList;
  }

  /** Expose active plugin names without leaking configuration or request data. */
  public listPlugins(): Record<string, unknown> {
    const summary: Record<string, unknown> = {};
    for (const role of Array.from(this.slots.keys()).sort()) {
      summary[role] = this.slots.get(role)!.name;
    }
    summary["hooks"] = this.hookList.map((hook) => hook.name);
    return summary;
  }
}
