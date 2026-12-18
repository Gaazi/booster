/** Compile-check the public package exports generated from canonical TypeScript. */
import {booster, FastMemoryCache, ResponseCompressor, FastMinifier, PluginRegistry, WorkingManager} from "booster-node";
import type {BoosterMiddleware, BoosterOptions} from "booster-node";

const registry = new PluginRegistry();
const manager = new WorkingManager({plugins: registry});
const options: BoosterOptions = {maxCacheBytes: 1024, ttl: 30, compressDynamic: false, plugins: registry};
const middleware: BoosterMiddleware = booster(options);
const cache = new FastMemoryCache(10, 30, options.maxCacheBytes);
const compressor = new ResponseCompressor(100);
const minifier = new FastMinifier();
void [middleware, manager, cache, compressor, minifier];
