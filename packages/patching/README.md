# sprout_patching

Signed, chunked, resumable delta patching with atomic staging and rollback for
Sprout (`ENGINE.md` §13.11, issue #93).

The package contains zero `unsafe` code and uses only the Carrot standard
library plus the official `crypto` (SHA-256, Ed25519, constant-time compare)
and `json` packages. Tests generate ephemeral Ed25519 key pairs in memory; no
signing keys are committed to the repository.

## Modules

- `manifest.ct` — `PATCH_SCHEMA_VERSION`, `MAX_CHUNKS`, `MAX_CHUNK_BYTES`,
  `MAX_DELTA_OPS`, `MAX_TARGET_BYTES`, `PatchError`, `ChunkDesc`, `DeltaOp`,
  `PatchManifest`, `sha256_hex`, `sign_manifest`, and `verify_manifest`.
  - Canonical, domain-separated (`"sprout.patch.manifest.v1\0"`), big-endian
    length-prefixed signing payload covering every manifest field except
    `signature_hex`.
  - Strict bounds validation covering schema version, labels, lowercase SHA-256
    hex digests, contiguous chunk indices, operation offsets, and total
    reconstructed size.
- `delta.ct` — `DeltaBundle`, `build_chunked_delta`, `verify_chunk`, and
  `apply_verified_delta`.
  - Deterministic block-matching delta builder that emits `CopyBase` operations
    for reused base regions and packs literal bytes into fixed-upper-bound
    chunks with exact SHA-256 digests.
  - Strictly bounds-checked applier verifying base digest, every chunk length
    and digest, every operation range, `target_size`, and `target_sha256_hex`
    before returning the reconstructed payload.
- `transaction.ct` — `InstallState`, `TxPhase`, `StoredChunk`, and
  `UpdateTransaction`.
  - `begin` verifies the manifest signature plus `base_version` and
    `base_sha256_hex` before entering `Downloading` or accepting any chunk.
  - `receive_chunk` immediately verifies length and SHA-256, deduplicates valid
    retries on resume, and returns remaining `missing_chunks()`.
  - `to_checkpoint_json` / `from_checkpoint_json` persist and restore resume
    state while re-verifying the manifest signature, stored chunk digests, and
    any staged or backup build integrity.
  - `stage` builds and verifies the complete new payload in an isolated slot
    without touching the active install; `commit` atomically promotes it while
    retaining `previous_backup`; `rollback` aborts staged updates or restores
    the previous playable build after a failed post-commit health check.

## Verification

```sh
carrot fmt packages/patching
carrot check packages/patching
carrot lint packages/patching --deny-warnings
carrot test packages/patching
python scripts/unsafe_inventory.py
```
