# Code Map

Generated with `python refresh_docs.py`.

## booster/__init__.py

- `__getattr__` (line 38): Load optional integrations only when requested, preserving public exports.

## booster/asgi_response.py

- `parse_headers` (line 10): Combine repeated fields so restrictive cache directives cannot be hidden.
- `ASGIResponseOptimizer` (line 20): Capture one bounded response and optimize public or dynamic representations.
- `representation_headers` (line 149): Replace length, validators and negotiation fields after changing a body.
- `__init__` (line 23): Keep request state separate from the shared middleware instance.
- `__call__` (line 33): Forward streams and extensions immediately, optimizing a single body.
- `_start_response` (line 50): Decide eligibility once using both request and response privacy rules.
- `_record_response_reason` (line 68): Explain why an eligible request was not stored.
- `_collect_body` (line 78): Buffer bounded public static files while forwarding dynamic streams promptly.
- `_record_body_reason` (line 98): Explain why an eligible response body was not buffered.
- `_optimized_cacheable` (line 107): Minify and compress public bytes, preserving unrelated response fields.
- `_optimized_dynamic` (line 130): Compress private dynamic bytes without storing in shared cache.

## booster/booster.py

- `RocketBooster` (line 22): Accelerate public and static responses and adaptively optimize dynamic traffic.
- `__init__` (line 25): Initialize bounded caches or share the instance exposed by attach.
- `cache` (line 57): Return the active cache plugin managed by WorkingManager.
- `compressor` (line 62): Return the active compressor plugin managed by WorkingManager.
- `minifier` (line 67): Return the active minifier plugin managed by WorkingManager.
- `telemetry` (line 72): Return the active telemetry plugin managed by WorkingManager.
- `bypass` (line 77): Return the bypass reason tracker managed by WorkingManager.
- `cache_policy` (line 82): Return the active route selection policy.
- `invalidation_bus` (line 87): Return the active shared invalidation bus or None.
- `invalidation_bus` (line 92): Swap the invalidation bus plugin cleanly.
- `allowed_vary` (line 97): Return normalized allowed Vary headers.
- `enable_minification` (line 102): Return whether minification is enabled.
- `enable_minification` (line 107): Update minification flag on the manager.
- `enable_compression` (line 112): Return whether compression is enabled.
- `enable_compression` (line 117): Update compression flag on the manager.
- `compress_dynamic` (line 122): Return whether dynamic response compression is enabled.
- `compress_dynamic` (line 127): Update dynamic compression flag on the manager.
- `surgical_invalidation` (line 132): Return whether path-prefix invalidation is active.
- `surgical_invalidation` (line 137): Update surgical invalidation mode on the manager.
- `attach` (line 142): Register middleware and expose the cache actually serving the app.
- `cache_key` (line 150): Isolate representations by scheme, host, path and query.
- `__call__` (line 157): Accelerate static and public reads, optimize dynamic responses, and handle mutations.
- `_bypass_reason` (line 187): Explain why this request may not use the shared cache.
- `_handle_mutation` (line 197): Invalidate before and after writes, including failed or concurrent writes.
- `_invalidate` (line 207): Keep full invalidation safe by default for cross-route dependencies.
- `publish_invalidation` (line 211): Tell the other workers that cached reads are no longer valid.
- `apply_pending_invalidations` (line 215): Apply the invalidation notices published by the other workers.
- `clear_cache` (line 219): Clear the local cache and tell the other workers to clear theirs.
- `_handle_get` (line 223): Serve a public cached representation or its conditional response.
- `_send_304` (line 248): Retain origin cache and security headers on conditional cache hits.
- `_age_value` (line 258): Report the origin age plus the time the entry spent in this cache.
- `_send_cached` (line 262): Send cached content with validators matching the transformed bytes.
- `_passthrough_and_cache` (line 270): Optimize a bounded response while respecting ASGI streaming semantics.
- `get_status` (line 275): Return a host-dashboard snapshot without credentials, URLs or payloads.

## booster/bypass.py

- `BypassTracker` (line 25): Accumulate bounded reason counters for the served responses.
- `__init__` (line 28): Start with empty counters.
- `record` (line 33): Count one decision for a served response.
- `get_counts` (line 38): Return the reason counters as a stable sorted mapping.
- `reset` (line 43): Clear every counter.

## booster/cache.py

- `synchronized` (line 13): Serialize cache operations across worker threads.
- `CacheEntry` (line 24): Cached response item with metadata and expiration.
- `FastMemoryCache` (line 40): Thread-safe LRU in-memory cache supporting TTL and key invalidation.
- `guarded` (line 16): Hold the cache lock for the complete operation.
- `is_expired` (line 35): Check if entry has outlived its time to live.
- `__init__` (line 43): Initialize item and byte budgets with a monotonic default expiration.
- `compute_etag` (line 60): Generate a fast ETag for binary payload.
- `make_key` (line 65): Generate unique cache key based on request parameters.
- `get` (line 71): Retrieve entry by key if valid and not expired.
- `set` (line 83): Insert or update a cache entry with LRU eviction.
- `_insert_entry` (line 107): Insert one entry with LRU eviction under the caller's cache lock.
- `_entry_size` (line 120): Include response bodies and headers in the memory budget.
- `set_if_current` (line 125): Reject responses fetched before an invalidation or target change.
- `delete` (line 130): Remove single entry by key.
- `invalidate_path_prefix` (line 139): Invalidate all cached items whose original path starts with prefix.
- `clear` (line 148): Clear all cached entries.
- `count` (line 156): Return count of active entries.
- `get_stats` (line 161): Expose bounded resident memory counters without cache keys or payloads.

## booster/cache_policy.py

- `CachePolicy` (line 7): Allow optional route prefixes and let exclusions always take precedence.
- `__post_init__` (line 13): Reject ambiguous prefixes before middleware starts serving traffic.
- `allows` (line 20): Match complete route names or explicitly slash-terminated subtrees.
- `_matches` (line 28): Keep /public from accidentally matching /public-private.

## booster/cdn.py

- `CDNConfig` (line 14): Configuration for CDN automated cache synchronization.
- `CDNManager` (line 45): Zero-overhead multi-CDN cache purger and header generator.
- `from_env` (line 22): Auto-detect CDN credentials from environment variables.
- `__init__` (line 48): Internal implementation.
- `get_cdn_headers` (line 52): Return standardized edge caching headers compatible with all major CDNs.
- `purge_all` (line 59): Asynchronously purge edge cache across configured CDN provider.
- `_purge_cloudflare` (line 89): Purge Cloudflare Zone Cache via Client v4 API.
- `_purge_bunny` (line 99): Purge BunnyCDN Pull Zone Cache.
- `_purge_fastly` (line 106): Purge Fastly Service Cache.

## booster/cli.py

- `run_init` (line 8): Generate a Booster adapter inside the host project.
- `run_measure` (line 31): Measure one URL and report whether the engine could store it.
- `run_doctor` (line 45): Report the installed engine, its extras and the pinned source.
- `main` (line 56): Delegate to the server without loading its dependencies on core import.

## booster/compressor.py

- `is_compressible` (line 30): Determine if content type and payload size qualify for compression.
- `choose_encoding` (line 38): Select the best compression algorithm supported by client.
- `compress_payload` (line 59): Compress bytes using chosen encoding.
- `ResponseCompressor` (line 70): Handles adaptive payload compression according to client headers.
- `__init__` (line 73): Set the minimum payload size eligible for public-response compression.
- `compress` (line 77): Compress content if eligible, returning compressed bytes and encoding.

## booster/django_support.py

- `DjangoRocketMiddleware` (line 14): Cache only explicitly public, bounded and non-streaming Django responses.
- `__init__` (line 17): Initialize the downstream callable and modular WorkingManager.
- `cache` (line 50): Return the active cache plugin.
- `compressor` (line 55): Return the active compressor plugin.
- `minifier` (line 60): Return the active minifier plugin.
- `telemetry` (line 65): Return the active telemetry plugin.
- `bypass` (line 70): Return the bypass reason tracker.
- `allowed_vary` (line 75): Return normalized allowed Vary headers.
- `invalidation_bus` (line 80): Return the active shared invalidation bus or None.
- `invalidation_bus` (line 85): Swap the invalidation bus plugin cleanly.
- `get_status` (line 89): Return an operator snapshot without credentials, URLs, or payloads.
- `clear_cache` (line 93): Clear cached responses and notify peer workers.
- `__call__` (line 97): Bypass personalized requests and invalidate derived reads around writes.
- `_cached_response` (line 134): Restore headers with a length matching the cached representation.
- `_store_response` (line 154): Cache only a public response and correct validators after minification.

## booster/doctor.py

- `_distribution_metadata` (line 25): Locate the installed distribution metadata of the engine.
- `pinned_source` (line 37): Read the direct URL the installed distribution came from.
- `optional_extras` (line 55): Report which optional modules are importable.
- `report` (line 64): Collect the installation report.
- `_command_path` (line 78): Return the resolved path of an installed console script.
- `format_report` (line 85): Render the installation report as a short text block.

## booster/file_bus_lock.py

- `file_bus_lock` (line 10): Fail closed if a peer cannot release its lock within five seconds.

## booster/http_policy.py

- `is_static_asset` (line 16): Check if the path represents an immutable or public static asset.
- `cache_directives` (line 22): Parse case-insensitive cache directive names without substring matches.
- `request_cacheable` (line 28): Exclude personalized, conditional and explicitly uncached requests.
- `response_age` (line 40): Read the Age header as the number of seconds the response is already old.
- `cached_response_age` (line 46): Advance the origin age by monotonic resident time for every adapter.
- `response_cacheable` (line 53): Store only responses safe for a shared representation cache.
- `response_ttl` (line 75): Bound static cache retention by the shortest declared freshness limit.
- `filtered_headers` (line 90): Remove hop-by-hop fields including fields nominated by Connection.
- `merge_vary` (line 98): Preserve existing negotiation fields while adding compression.

## booster/initializer.py

- `render_paths` (line 73): Render a path tuple for the generated module.
- `render_adapter` (line 80): Render the adapter source for the requested route policy.
- `write_adapter` (line 86): Write the adapter into a host project without overwriting existing work.
- `write_config` (line 97): Write the matching JSON site configuration into a host project.

## booster/invalidation.py

- `InvalidationBus` (line 20): Publish and observe invalidation notices.
- `LocalInvalidationBus` (line 30): Keep invalidation inside the current process.
- `FileInvalidationBus` (line 41): Exchange notices through one shared file, for workers on the same host.
- `publish` (line 23): Publish one notice for the other workers.
- `drain` (line 26): Return the notices published since the last drain.
- `publish` (line 33): Ignore the notice because no other worker exists.
- `drain` (line 36): Return no notices.
- `__init__` (line 49): Initialize one independent cursor over the bounded shared journal.
- `_header` (line 61): Initialize or migrate the journal to the shared generation protocol.
- `publish` (line 72): Append a complete notice or rotate to a full-clear generation.
- `drain` (line 83): Read complete records, treating any generation change as a full clear.

## booster/local_security.py

- `validate_target` (line 14): Reject credentials, malformed ports, special networks and gateway loops.
- `LocalAccessGuard` (line 38): Block remote clients, DNS rebinding and browser requests from other origins.
- `__init__` (line 41): Select management restrictions or the isolated gateway access policy.
- `__call__` (line 45): Validate raw host and peer before routing any HTTP request.
- `_error` (line 66): Return the precise failed local browser access boundary.
- `secure_send` (line 55): Make management responses private and prevent framing or sniffing.

## booster/manager.py

- `match_if_none_match` (line 20): Compare RFC 9110 If-None-Match header candidates against an entity tag.
- `WorkingConfig` (line 33): Typed configuration for WorkingManager defaults.
- `WorkingManager` (line 48): Coordinate modular cache, minifier, compressor, invalidation, and telemetry plugins.
- `__init__` (line 51): Initialize WorkingManager with zero-dependency default plugins unless overridden.
- `_ensure_default_plugins` (line 73): Populate default lightweight plugins only for slots left unregistered.
- `cache` (line 100): Return the active cache plugin.
- `compressor` (line 105): Return the active compressor plugin.
- `minifier` (line 110): Return the active minifier plugin.
- `telemetry` (line 115): Return the active telemetry plugin.
- `invalidation_bus` (line 120): Return the configured shared invalidation bus, or None when process-local.
- `register_plugin` (line 125): Swap an active role plugin at runtime or setup time.
- `add_hook` (line 131): Attach an optional lifecycle hook plugin.
- `sync_invalidations` (line 135): Drain peer notices from the invalidation plugin and apply them locally.
- `publish_invalidation` (line 147): Publish an invalidation scope to peer workers when shared bus is active.
- `invalidate` (line 153): Invalidate local cache and notify peers and lifecycle hooks.
- `clear` (line 166): Flush local cache, notify peers, and trigger invalidation hooks.
- `optimize_public` (line 174): Minify, store in cache plugin, run store hooks, and compress for client.
- `optimize_dynamic` (line 201): Minify and compress dynamic responses without storing in shared cache.
- `match_etag` (line 210): Compare conditional If-None-Match header against cached entity tag.
- `_notify_store` (line 214): Invoke registered store hooks.
- `_notify_invalidate` (line 220): Invoke registered invalidation hooks.
- `status` (line 226): Return a redacted operator snapshot with active plugins and telemetry.

## booster/measurement.py

- `_headers` (line 22): Lowercase the response headers for the engine's policy rules.
- `fetch_once` (line 27): Fetch the URL once and return its status, headers, size and duration.
- `percentile` (line 39): Return one percentile of the measured durations.
- `cache_verdict` (line 48): Explain whether the engine could store this response and for how long.
- `measure` (line 61): Measure one URL repeatedly and return a structured report.
- `hosting_hint` (line 85): Explain a refusal that an upstream proxy may have caused.
- `format_report` (line 102): Render the report as a short operator-friendly text block.
- `measure_or_error` (line 121): Measure the URL and return None when it cannot be reached.

## booster/minifier.py

- `minify_html` (line 9): Preserve HTML verbatim; regex rewriting can change markup and text meaning.
- `minify_css` (line 14): Preserve CSS verbatim; selectors and custom properties depend on whitespace.
- `minify_json` (line 19): Remove JSON whitespace without rounding numbers or rewriting string values.
- `FastMinifier` (line 28): Optimize UTF-8 JSON while preserving all other content byte for byte.
- `minify` (line 32): Remove only insignificant JSON whitespace from explicitly UTF-8 content.

## booster/plugins.py

- `CachePlugin` (line 9): Contract for bounded in-memory or custom response cache backends.
- `MinifierPlugin` (line 46): Contract for conservative payload minifiers.
- `CompressorPlugin` (line 54): Contract for negotiated response compressors.
- `TelemetryPlugin` (line 65): Contract for request telemetry collectors.
- `BoosterHookPlugin` (line 81): Optional lifecycle hook plugin for store and invalidation events.
- `PluginRegistry` (line 96): Lightweight registry for swappable Booster plugins and lifecycle hooks.
- `make_key` (line 16): Compute a collision-safe representation key.
- `get` (line 19): Return a fresh cached entry or None.
- `set` (line 22): Store an entry within configured budgets.
- `set_if_current` (line 26): Store only if no invalidation occurred since generation.
- `delete` (line 29): Remove a single cached entry.
- `invalidate_path_prefix` (line 32): Invalidate entries matching path prefix.
- `clear` (line 35): Clear all entries and advance generation.
- `count` (line 38): Return active entry count.
- `get_stats` (line 41): Return bounded memory counters.
- `minify` (line 49): Minify content bytes safely according to content_type.
- `compress` (line 59): Compress eligible payloads and return (bytes, encoding).
- `record_request` (line 68): Record one processed request.
- `get_stats` (line 73): Return aggregate telemetry metrics.
- `reset` (line 76): Reset telemetry counters.
- `on_store` (line 86): Observe a response stored in cache.
- `on_invalidate` (line 89): Observe a cache invalidation scope.
- `__init__` (line 99): Initialize empty plugin slots and ordered lifecycle hooks.
- `register` (line 104): Register or swap a plugin for a core role.
- `get` (line 115): Return the registered plugin for role or None.
- `add_hook` (line 120): Attach a named lifecycle hook plugin, replacing any duplicate name.
- `remove_hook` (line 128): Detach a lifecycle hook plugin by name.
- `hooks` (line 134): Return registered lifecycle hooks in execution order.
- `list_plugins` (line 138): Expose safe active plugin names without leaking configuration data.

## booster/proxy.py

- `RejectCookies` (line 24): Never retain upstream credentials in a shared connection pool.
- `SpeedProxyServer` (line 32): Accelerate public origin responses without retaining personalized bodies.
- `set_ok` (line 27): Reject every upstream cookie; clients manage their own cookie state.
- `__init__` (line 35): Initialize a trusted target and modular WorkingManager.
- `cache` (line 54): Return the active cache plugin.
- `compressor` (line 59): Return the active compressor plugin.
- `minifier` (line 64): Return the active minifier plugin.
- `telemetry` (line 69): Return the active telemetry plugin.
- `invalidation_bus` (line 74): Return the active shared invalidation bus or None.
- `invalidation_bus` (line 79): Swap the invalidation bus plugin cleanly.
- `allowed_vary` (line 84): Return normalized allowed Vary headers.
- `get_client` (line 88): Reuse connections without environment proxies or a shared cookie jar.
- `set_target` (line 97): Validate a new origin and invalidate pending and stored representations.
- `_key` (line 103): Keep scheme, host and encoded path representations separate.
- `handle_request` (line 109): Route requests and invalidate all derived reads around mutations.
- `publish_invalidation` (line 131): Tell the other workers that cached reads are no longer valid.
- `apply_pending_invalidations` (line 135): Apply the invalidation notices published by the other workers.
- `clear_cache` (line 139): Clear the local cache and tell the other workers to clear theirs.
- `_check_cache` (line 143): Serve a public representation with the same validators on miss and hit.
- `_fetch_and_cache` (line 159): Fetch one raw origin response with upload and buffering limits.
- `_prepare_response` (line 187): Transform only explicitly public responses and preserve repeated headers.
- `close` (line 206): Release upstream pooled connections on shutdown.

## booster/proxy_transport.py

- `BodyTooLarge` (line 15): Signal a request exceeding the gateway upload limit.
- `request_body` (line 19): Bound request buffering even when Content-Length is missing or forged.
- `outgoing_headers` (line 31): Prevent proxy identity spoofing and request unencoded upstream content.
- `upstream_body` (line 39): Buffer small raw responses and stream larger bodies with bounded memory.
- `stream_body` (line 62): Release the pooled connection on completion, cancellation or read failure.

## booster/server.py

- `lifespan` (line 28): Close pooled upstream connections when the gateway stops.
- `serve_dashboard` (line 50): Serve the management and telemetry dashboard.
- `get_stats` (line 57): Return live telemetry metrics and cache status.
- `check_update_api` (line 69): Force an active check for available updates.
- `apply_update_api` (line 76): Manually apply an available patch or report instructions.
- `set_target` (line 83): Update target website URL for the accelerator.
- `_track_background_task` (line 95): Retain a task reference until completion and log unexpected failures.
- `clear_cache` (line 110): Flush in-memory cache and reset telemetry.
- `is_port_open` (line 119): Quickly check if a local port has an active listening server.
- `detect_local` (line 127): Scan common development ports for running applications.
- `find_local_target` (line 132): Find a development server with concurrent bounded loopback probes.
- `gateway_redirect` (line 145): Keep old gateway links working on the isolated upstream origin.
- `proxy_gateway` (line 154): Proxy requests through the caching and optimization engine.
- `launch_browser` (line 159): Open user browser to the dashboard.
- `main` (line 164): Launch the local dashboard and acceleration gateway.
- `serve_local` (line 177): Run dashboard and gateway on separate origins with shared lifecycle.
- `_done` (line 99): Internal implementation.
- `stop_servers` (line 189): Stop both origins together on a terminal interrupt or termination.

## booster/site_config.py

- `SiteConfig` (line 30): One site's route policy and cache limits.
- `attach_from_config` (line 88): Attach the engine to an application using a declarative configuration.
- `_paths` (line 95): Validate a list of absolute route prefixes.
- `_optional_paths` (line 105): Validate an optional list of absolute route prefixes.
- `_positive_number` (line 112): Validate a positive numeric setting.
- `_boolean` (line 120): Reject misspelled booleans instead of coercing strings to true.
- `_positive_bytes` (line 127): Validate a whole-byte budget before it reaches the cache.
- `_invalidation_file` (line 135): Accept only an explicit notice path or no shared bus.
- `from_dict` (line 43): Build a configuration from a mapping and reject unknown settings.
- `from_file` (line 60): Read a configuration from a JSON file.
- `cache_policy` (line 67): Build the route policy for this site.
- `attach_options` (line 71): Build the keyword arguments for the engine attach call.

## booster/state_store.py

- `SQLiteStateStore` (line 12): Persist Booster snapshots and invalidation records in WAL-mode SQLite.
- `__init__` (line 15): Initialize the SQLite state store with WAL journaling and busy timeout.
- `_connect` (line 21): Open a configured SQLite connection with WAL mode and busy timeout.
- `_init_schema` (line 29): Create indexed operational tables if missing.
- `save_snapshot` (line 51): Persist a redacted status snapshot without keys, paths, or payloads.
- `record_invalidation` (line 71): Record one cache invalidation event scope.
- `recent_invalidations` (line 79): Return recent invalidation scopes ordered newest-first.
- `check_integrity` (line 89): Verify database health using PRAGMA quick_check.

## booster/telemetry.py

- `RequestLog` (line 11): Record of an individual processed HTTP request.
- `TelemetryTracker` (line 23): Thread-safe statistics accumulator for the booster engine.
- `__init__` (line 26): Initialize locked counters and a bounded redacted log collection.
- `record_request` (line 39): Record an incoming request and update aggregate statistics.
- `_append_log` (line 64): Append one redacted log while the caller holds the telemetry lock.
- `get_stats` (line 82): Return summary metrics for dashboard and monitoring.
- `reset` (line 108): Reset all tracked performance metrics.

## booster/updater.py

- `parse_version` (line 23): Parse a semantic version string into a (major, minor, patch) tuple.
- `classify_update` (line 36): Classify update level: 'none', 'patch', 'minor', or 'major'.
- `fetch_latest_release` (line 50): Query GitHub releases API for the latest released version.
- `apply_patch_update` (line 67): Safely apply a patch update in the background using pip.
- `check_for_updates` (line 79): Check releases without changing installed code unless explicitly opted in.
- `_remember_update` (line 111): Save one checked result without duplicating cache bookkeeping.
- `_build_update_message` (line 118): Format a clear human-readable status message for the dashboard and CLI.
- `run_monthly_heartbeat_check` (line 133): Execute low-frequency background check for passive/headless server instances.
- `start_heartbeat_daemon` (line 153): Run monthly update check in a quiet background daemon loop.

## scripts/__init__.py


## scripts/build_bundle.py

- `check_sha` (line 11): Accept only a full lowercase Git commit identifier.
- `package_kind` (line 18): Reject unsafe names and identify the three expected distributions.
- `check_packages` (line 31): Require exactly one wheel, source distribution and Node archive.
- `create_bundle` (line 39): Create a compressed download containing distributions and their hashes.
- `read_manifest` (line 55): Validate commit provenance and the archive's complete file inventory.
- `verify_bundle` (line 76): Check every package hash before optionally writing verified files.
- `main` (line 91): Create a bundle or verify a downloaded build from the command line.

## scripts/ci_runs.py

- `api` (line 15): Read repository metadata with the authenticated GitHub CLI.
- `matching_run` (line 26): Reject failed, PR, fork, other-branch and different-commit builds.
- `find_build` (line 40): Return a successful dev run with an available exact-commit artifact.
- `main` (line 58): Reuse dev artifacts only for a demo push of the identical commit.

## scripts/promote_demo.py

- `command` (line 14): Run an exact command in the repository and surface any failure.
- `check_checkout` (line 24): Require a clean dev checkout matching the current remote source.
- `prepare_demo` (line 37): Catch up an outdated local demo without replacing unpublished work.
- `verified_download` (line 47): Download and validate the trusted exact-commit compressed dev build.
- `promote` (line 65): Verify first, then use the shared merge helper and immediately push demo.
- `verify_promotion` (line 90): Push immediately and verify the authorized merge retained the tested tree.
- `main` (line 100): Preview promotion unless this invocation explicitly authorizes it.

## run.py


## setup_plugin.py

- `environment_python` (line 16): Locate the plugin interpreter independently of the current directory.
- `run_checked` (line 21): Run an exact argument vector and surface installation or startup failures.
- `setup_environment` (line 26): Install dependencies only on first use or when project requirements change.
- `main` (line 43): Prepare the plugin, optionally check setup, and open the local dashboard.

## booster-node/src/bypass.ts

- `BypassTracker` (line 17): Count why a response was not stored, without recording any request data.
- `record` (line 21): Count one decision for a served response.
- `getCounts` (line 26): Return the reason counters as a stable sorted mapping.
- `reset` (line 31): Clear every counter.

## booster-node/src/cache.ts

- `CacheHeaders` (line 5): TypeScript declaration.
- `CacheEntry` (line 7): TypeScript declaration.
- `constructor` (line 17): Copy bytes so origin buffers cannot mutate a stored representation.
- `computeETag` (line 28): Generate a weak validator that remains valid across negotiated encodings.
- `ageSeconds` (line 33): Return elapsed monotonic time independently of system clock adjustments.
- `isExpired` (line 36): Expire at the exact configured lifetime boundary.
- `FastMemoryCache` (line 39): TypeScript declaration.
- `constructor` (line 48): Validate explicit zero budgets instead of silently replacing them with defaults.
- `makeKey` (line 58): Preserve the existing public key API without ambiguous delimiter collisions.
- `get` (line 63): Read a fresh entry and refresh its LRU position.
- `set` (line 73): Admit only entries fitting both budgets while retaining the return-value API.
- `delete` (line 89): Update byte accounting whenever an entry leaves the cache.
- `invalidatePrefix` (line 97): Invalidate matching paths without changing unaffected entries.
- `clear` (line 106): Clear all cache indexes and release the resident body budget.
- `size` (line 109): Report the number of resident entries.

## booster-node/src/cli.ts

- `InitOptions` (line 7): TypeScript declaration.
- `runInit` (line 16): Generate the adapter and, when asked, the matching site configuration.
- `usage` (line 26): Print the command help.
- `parseArgs` (line 37): Parse the command arguments without a dependency on a parser library.
- `measureSample` (line 53): Fetch one bounded-time sample for the measurement command.
- `runMeasure` (line 64): Measure one URL and report whether the engine could store the response.
- `runDoctor` (line 91): Report the runtime and the engine version.
- `measureCommand` (line 101): Parse measurement arguments and report failures with a nonzero process exit.
- `runMeasure` (line 108): TypeScript declaration.
- `main` (line 114): Run the command and report the created files.

## booster-node/src/compressor.ts

- `CompressionResult` (line 20): TypeScript declaration.
- `isCompressible` (line 25): TypeScript declaration.
- `chooseEncoding` (line 35): TypeScript declaration.
- `compressBuffer` (line 50): TypeScript declaration.
- `ResponseCompressor` (line 65): TypeScript declaration.
- `constructor` (line 68): TypeScript declaration.
- `compress` (line 72): TypeScript declaration.

## booster-node/src/engine-types.ts

- `BoosterOptions` (line 8): TypeScript declaration.
- `BoosterMiddleware` (line 26): TypeScript declaration.
- `status` (line 29): Return an operator snapshot without cache keys, payloads or request data.
- `EngineCounters` (line 31): TypeScript declaration.
- `EngineState` (line 36): TypeScript declaration.
- `ResponseContext` (line 48): TypeScript declaration.

## booster-node/src/file-bus-lock.ts

- `withFileBusLock` (line 5): Fail closed if a peer cannot release its lock within five seconds.

## booster-node/src/header-guard.ts

- `protectedHeaders` (line 5): Preserve both supported writeHead header forms while replacing edge directives.
- `guardExplicitHeaders` (line 22): Fail closed on manual writeHead; automatic verified end headers remain intact.

## booster-node/src/index.ts

- `isStaticAsset` (line 35): Classify assets for callers; extensions never override credential privacy.
- `trackMutation` (line 42): Clear before/after mutations and invalidate older in-flight capture contexts.
- `invalidate` (line 46): TypeScript declaration.
- `bypassReason` (line 52): Record why this request may not use the shared cache.
- `booster` (line 61): Construct one bounded engine via WorkingManager while preserving the existing API.

## booster-node/src/initializer.ts

- `buildMiddleware` (line 34): Build the middleware for this site from its configuration or its prefixes.
- `renderPaths` (line 41): Render a path array for the generated module.
- `renderAdapter` (line 46): Render the adapter source for the requested route policy.
- `writeAdapter` (line 54): Write the adapter into a host project without overwriting existing work.
- `mkdirSync` (line 60): TypeScript declaration.
- `writeFileSync` (line 61): TypeScript declaration.
- `writeConfig` (line 66): Write the matching JSON site configuration into a host project.
- `mkdirSync` (line 72): TypeScript declaration.
- `writeFileSync` (line 80): TypeScript declaration.

## booster-node/src/invalidation.ts

- `InvalidationBus` (line 10): Publish and observe invalidation notices.
- `publish` (line 11): TypeScript declaration.
- `drain` (line 12): TypeScript declaration.
- `LocalInvalidationBus` (line 16): Keep invalidation inside the current process.
- `publish` (line 18): Ignore the notice because no other worker exists.
- `drain` (line 20): Return no notices.
- `FileInvalidationBus` (line 24): Exchange notices through one shared file, for workers on the same host.
- `constructor` (line 32): Open the shared notice file for reading and later appending.
- `header` (line 43): Initialize or migrate the generation header shared with Python.
- `publish` (line 59): Append one notice for the other workers.
- `drain` (line 70): Read the notices written since the last drain.
- `close` (line 88): Retain the lifecycle API; each operation now closes its own file handle.

## booster-node/src/manager.ts

- `WorkingManager` (line 15): Coordinate modular plugins, invalidations, and telemetry for booster-node.
- `constructor` (line 19): TypeScript declaration.
- `addHook` (line 50): Attach an optional lifecycle hook plugin.
- `syncInvalidations` (line 55): Drain peer invalidation notices and apply them to the active cache plugin.
- `invalidate` (line 65): Invalidate local cache, advance generation, publish notice, and notify hooks.
- `notifyStore` (line 74): Notify registered hooks when a response enters the cache.
- `notifyInvalidate` (line 79): Notify registered hooks on cache invalidation.
- `status` (line 84): Return a safe operator snapshot including active plugins.

## booster-node/src/minifier.ts

- `minifyHTML` (line 5): Preserve formatting and quoted content; use a frontend build tool for HTML.
- `minifyCSS` (line 10): Preserve CSS strings, custom properties and significant whitespace.
- `minifyJSON` (line 15): Remove whitespace outside JSON strings without rounding numbers or rewriting keys.
- `FastMinifier` (line 25): TypeScript declaration.
- `minify` (line 26): TypeScript declaration.

## booster-node/src/plugins.ts

- `CachePlugin` (line 5): TypeScript declaration.
- `makeKey` (line 11): TypeScript declaration.
- `get` (line 12): TypeScript declaration.
- `set` (line 13): TypeScript declaration.
- `delete` (line 15): TypeScript declaration.
- `invalidatePrefix` (line 16): TypeScript declaration.
- `clear` (line 17): TypeScript declaration.
- `CompressorPlugin` (line 20): TypeScript declaration.
- `compress` (line 22): TypeScript declaration.
- `MinifierPlugin` (line 25): TypeScript declaration.
- `minify` (line 26): TypeScript declaration.
- `BoosterHookPlugin` (line 29): TypeScript declaration.
- `PluginRegistry` (line 40): Lightweight registry for swappable Node engine plugins and lifecycle hooks.
- `constructor` (line 44): TypeScript declaration.
- `register` (line 50): Register or swap a plugin implementation for a core role.
- `addHook` (line 65): Attach a named lifecycle hook plugin, replacing any duplicate name.
- `removeHook` (line 73): Detach a lifecycle hook plugin by name.
- `hooks` (line 80): Return registered lifecycle hooks in execution order.
- `listPlugins` (line 85): Expose active plugin names without leaking configuration or request data.

## booster-node/src/policy.ts

- `responseBlocksCache` (line 11): Retain outer host privacy decisions on hits as well as misses.
- `varyAccepted` (line 20): Accept only the negotiation fields the site declared it may ignore.
- `directives` (line 27): Parse directives without substring matching or ambiguous duplicate values.
- `requestAllowed` (line 37): Check credentials and caller revalidation before any shared lookup.
- `originAge` (line 47): Include already-aged origin responses when computing their remaining lifetime.
- `responseTTL` (line 56): Bound RAM TTL by all origin freshness policies and prohibit private variants.
- `RoutePolicy` (line 77): Select cacheable routes without embedding website-specific rules.
- `matches` (line 83): Match complete route names or explicitly slash-terminated subtrees.
- `routeAllowed` (line 88): Apply the route policy: exclusions win, and an empty include list selects nothing.
- `CacheVerdict` (line 97): Explain whether the engine could store a response and for how long.
- `cacheVerdict` (line 104): Judge a plain header record with the engine's own cacheability rules.
- `snapshotHeaders` (line 117): Save original end-to-end headers without connection-specific transport fields.
- `edgePolicy` (line 130): Protect private and uncacheable replies from edge storage.

## booster-node/src/response.ts

- `varyEncoding` (line 11): Merge encoding variation without erasing the host's existing Vary fields.
- `canTransform` (line 18): Skip encoded, partial, explicitly immutable or oversized transformations.
- `compress` (line 28): Negotiate compression consistently on cold responses and warm hits.
- `varyEncoding` (line 31): TypeScript declaration.
- `storeBody` (line 41): Store immutable origin bytes only while the request's mutation epoch matches.
- `edgePolicy` (line 58): TypeScript declaration.
- `serveCached` (line 67): Replay validators and security headers, including body-free conditional hits.
- `edgePolicy` (line 75): TypeScript declaration.
- `interceptResponse` (line 90): Preserve stream/callback behavior without retaining any streamed chunks.
- `guardExplicitHeaders` (line 94): TypeScript declaration.

## booster-node/src/site-config.ts

- `SiteConfig` (line 12): One site's route policy and cache limits.
- `paths` (line 24): Validate a list of absolute route prefixes.
- `positive` (line 36): Validate a positive numeric setting.
- `siteConfigFrom` (line 45): Build a configuration from a parsed JSON document and reject unknown settings.
- `optionalSettings` (line 59): TypeScript declaration.
- `optionalSettings` (line 64): Reject malformed optional settings instead of silently disabling a shared bus.
- `loadSiteConfig` (line 78): Read a configuration from one JSON file.
- `optionsFrom` (line 87): Build the engine options for a declarative configuration.

## booster-node/src/status.ts

- `StatusSnapshot` (line 6): TypeScript declaration.
- `buildStatus` (line 26): Build the snapshot for one running engine.

```mermaid
graph TD
  __init__ --> booster
  __init__ --> cache
  __init__ --> cache_policy
  __init__ --> cdn
  __init__ --> compressor
  __init__ --> django_support
  __init__ --> invalidation
  __init__ --> manager
  __init__ --> minifier
  __init__ --> plugins
  __init__ --> proxy
  __init__ --> site_config
  __init__ --> state_store
  __init__ --> telemetry
  asgi_response --> bypass
  asgi_response --> http_policy
  booster --> asgi_response
  booster --> bypass
  booster --> cache_policy
  booster --> http_policy
  booster --> invalidation
  booster --> manager
  booster --> plugins
  cli --> doctor
  cli --> initializer
  cli --> measurement
  cli --> server
  django_support --> bypass
  django_support --> cache_policy
  django_support --> http_policy
  django_support --> invalidation
  django_support --> manager
  django_support --> plugins
  invalidation --> file_bus_lock
  local_security --> asgi_response
  manager --> bypass
  manager --> cache
  manager --> cache_policy
  manager --> compressor
  manager --> invalidation
  manager --> minifier
  manager --> plugins
  manager --> state_store
  manager --> telemetry
  measurement --> http_policy
  proxy --> asgi_response
  proxy --> http_policy
  proxy --> invalidation
  proxy --> local_security
  proxy --> manager
  proxy --> plugins
  proxy --> proxy_transport
  proxy_transport --> http_policy
  run --> server
  server --> cdn
  server --> local_security
  server --> proxy
  server --> updater
  site_config --> cache_policy
  site_config --> invalidation
  telemetry --> cache
```
