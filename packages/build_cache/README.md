# sprout_build_cache

Content-addressed shared build cache and optional authenticated remote cooking
for Sprout (`ENGINE.md` §6.3, issue #89).

The package contains zero `unsafe` code and uses only the Carrot standard
library plus the official `crypto` package (SHA-256 and constant-time equality
comparison).

## Modules

- `key.ct` — `CACHE_ACTION_DOMAIN`, `CacheError`, `InputDigest`, `CookAction`,
  `CookArtifact`, `sha256_hex`, `is_valid_sha256_hex`, and `digests_eq`.
  - Canonical, domain-separated (`"sprout.cook.v1\0"`), big-endian
    length-prefixed SHA-256 action keys with inputs sorted by `logical_path`
    (rejecting duplicate logical paths and invalid digests) while preserving
    caller-supplied flag ordering.
  - Constant-time artifact integrity verification (`verify` and
    `verify_for_key`) using `crypto.constant_time_eq`.
- `store.ct` — `CacheTier`, `CacheMetrics`, `CacheBackend`, and
  `MemoryCacheStore`.
  - Bounded byte-capacity in-memory LRU cache verifying every artifact's
    SHA-256 digest on both `put` and `get`.
  - Corrupt or tampered entries are immediately evicted on read, recorded in
    `corrupt_rejections`, and surfaced as `CacheError.CorruptArtifact` so the
    build coordinator recomputes them cleanly.
- `coordinator.ct` — `WorkerCredentials`, `verify_worker_token`,
  `CookExecutor`, `RemoteCookClient`, `CookSource`, `CookOutcome`, and
  `BuildCoordinator`.
  - Tiered lookup order: `Local` cache → `Shared` cache (promotes verified
    hits into `Local`) → optional authenticated `RemoteCookClient` (verifies
    returned artifact digest and action key) → automatic graceful fallback to
    local `CookExecutor`.
  - Constant-time worker token authentication. Builds always succeed offline
    without remote workers, and cached rebuilds hit cache with zero cook
    invocations.

## Verification

```sh
carrot fmt packages/build_cache
carrot check packages/build_cache
carrot lint packages/build_cache --deny-warnings
carrot test packages/build_cache
python scripts/unsafe_inventory.py
```
