---
name: run-manifest-guard
description: "Use when resuming a long-running or checkpointed Agent task after skill, tool, policy, workflow, or schema versions may have changed. Compare the run's frozen dependency manifest with the exact retained artifacts and current authorization; distinguish safe pinned continuation, explicit migration, missing evidence, and revoked permission."
agent_created: true
---

# 离线检查：运行清单与检查点一致性

## Purpose

Audit whether a task can continue against the exact dependencies and policy snapshot it started with. Do not select newer dependencies automatically, grant permission, execute the workflow, or infer that prior side effects did not occur.

## Workflow

1. Read the run's immutable manifest reference from its checkpoint. Require an exact manifest identifier and digest; never reconstruct missing historical state from current defaults.
2. Compare checkpoint identity and schema with the manifest. If the checkpoint refers to a different manifest or unsupported schema, stop for explicit migration or route to a compatible worker.
3. For each pinned artifact, compare `(source, artifact_id, version, digest)` against the retained artifact record. A newer catalog entry does not replace the run's pinned bytes. Continue only when the exact old artifact remains available and its digest verifies.
4. Check current policy separately from historical policy. A version match is not authorization. Revocation blocks new protected actions; it does not erase evidence that an earlier effect may already have happened.
5. Preserve unknown side-effect outcomes for read-only reconciliation. Do not relaunch writes, reuse an approval for changed arguments, or mark the run complete solely because the model claims success.
6. Treat `continue_pinned` as a compatibility result only. The caller must still enforce authorization and reconcile any external action receipt.
7. Run `scripts/example.py --test`; pass a JSON document path or `-` to audit a single redacted manifest. The checker does not open referenced artifacts or verify cryptographic digests against bytes; it compares supplied digest declarations only.

## Decision labels

- `continue_pinned`: checkpoint and frozen manifest match; all pinned artifact declarations are available and unchanged; current policy permits continuation.
- `migrate_required`: checkpoint schema or execution contract changed. Require an explicit, tested migration path.
- `artifact_unavailable`: an exact pinned artifact or version cannot be retrieved. Do not silently substitute latest.
- `integrity_mismatch`: a pinned digest differs from the declared retained artifact.
- `authorization_revoked`: current policy denies the required action. Stop protected writes; read-only reconciliation may still be separately permitted.
- `authorization_stale`: policy epoch changed but the supplied authorization evidence was not revalidated against the current epoch. Stop until current authorization is checked.
- `manifest_mismatch`: checkpoint reference or schema disagrees. Missing identity fields are input errors (exit 2). Do not synthesize history.

## Resources

Use [the manifest contract](references/manifest-contract.md) for fields and interpretation, and the synthetic fixture at `assets/fixture.json`. The helper only inspects supplied JSON metadata and has no network or execution adapter.
