/** Verify modular PluginRegistry and WorkingManager integration in TypeScript. */
import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { booster, PluginRegistry, WorkingManager } from "./engine.ts";
import type { BoosterHookPlugin, CompressorPlugin } from "../src/index.ts";

test("PluginRegistry validates roles and manages lifecycle hooks", () => {
  const registry = new PluginRegistry();
  assert.throws(() => registry.register("invalid" as any, {}));
  assert.throws(() => registry.register("cache", null));

  const events: string[] = [];
  const hook: BoosterHookPlugin = {
    name: "audit",
    onStore: (path) => events.push(`store:${path}`),
    onInvalidate: (scope) => events.push(`inv:${scope}`),
  };
  registry.addHook(hook);
  registry.addHook({ name: "audit", onStore: () => events.push("dup") });
  assert.equal(registry.hooks().length, 1);
  assert.equal(registry.removeHook("audit"), true);
  assert.equal(registry.removeHook("audit"), false);
});

test("WorkingManager supports swapped compressor plugin and lifecycle hooks", async (t) => {
  const registry = new PluginRegistry();
  const customCompressor: CompressorPlugin = {
    minSize: 10,
    compress: (content) => ({ data: content, encoding: null }),
  };
  registry.register("compressor", customCompressor, "PassthroughCompressor");

  const stored: string[] = [];
  const invalidated: string[] = [];
  const middleware = booster({
    plugins: registry,
    hooks: [{
      name: "tracker",
      onStore: (path) => stored.push(path),
      onInvalidate: (scope) => invalidated.push(scope),
    }],
  });

  const server = http.createServer((req, res) => {
    middleware(req as any, res, () => {
      if (req.method === "POST") {
        res.statusCode = 200;
        res.end("ok");
        return;
      }
      res.setHeader("Content-Type", "text/plain");
      res.setHeader("Cache-Control", "public, max-age=60");
      res.end("hello world ".repeat(10));
    });
  });

  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => { server.closeAllConnections(); server.close(); });
  const port = (server.address() as import("node:net").AddressInfo).port;

  const getRes = await fetch(`http://127.0.0.1:${port}/public.txt`, {
    headers: { "Accept-Encoding": "gzip" },
  });
  assert.equal(getRes.status, 200);
  assert.equal(getRes.headers.get("content-encoding"), null);
  assert.deepEqual(stored, ["/public.txt"]);

  await fetch(`http://127.0.0.1:${port}/mutate`, { method: "POST" });
  assert.ok(invalidated.includes("*"));

  const status = middleware.status();
  assert.equal(status.plugins?.["compressor"], "PassthroughCompressor");
  assert.deepEqual(status.plugins?.["hooks"], ["tracker"]);

  const direct = new WorkingManager();
  assert.equal(direct.status().cache.items, 0);
});
