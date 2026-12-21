# Run manifest contract

## Example

```json
{
  "checkpoint": {
    "manifest_id": "run-1",
    "manifest_digest": "sha256:manifest-a",
    "schema_version": "2"
  },
  "manifest": {
    "manifest_id": "run-1",
    "manifest_digest": "sha256:manifest-a",
    "schema_version": "2",
    "artifacts": [
      {"source": "registry-a", "artifact_id": "skill-x", "version": "3.1.0", "digest": "sha256:artifact-a"}
    ],
    "policy_epoch": "epoch-7"
  },
  "retained": [
    {"source": "registry-a", "artifact_id": "skill-x", "version": "3.1.0", "digest": "sha256:artifact-a", "available": true}
  ],
  "current": {
    "schema_versions": ["2"],
    "policy_epoch": "epoch-7",
    "authorization_epoch": "epoch-7",
    "authorized": true
  }
}
```

The `manifest_digest` field is an opaque identifier in the sample. Real systems must compute a canonical manifest digest using a defined serialization and cryptographic hash; comparing a string is not byte-level integrity verification.

## Interpretation

- A manifest freezes what the run selected; a registry answers what can be selected now. Keep these facts distinct.
- `source + artifact_id` provides namespace-scoped artifact identity. Version alone may collide across sources. Digest pins content, while authorization is evaluated separately.
- A new catalog version does not itself invalidate a pinned run. Continue only if the exact artifact bytes remain available, the checkpoint schema is compatible, and current authorization was checked against the current policy epoch. A changed epoch with stale authorization evidence requires revalidation.
- Revoked policy takes precedence over version compatibility. Retain history and reconcile already-dispatched side effects with a read-only capability if authorized.
- If an execution's exact inputs, manifest, or prior effect receipts are missing, report unknown or stop. Do not reconstruct the past from the current catalog.

## Scope limits

This checker does not implement signatures, registry retrieval, policy evaluation, checkpointer durability, migration, distributed locking, or side-effect idempotency. It cannot prove that a declared manifest digest matches actual bytes. A production adapter must fetch artifacts by immutable digest, validate a trusted signature/issuer, check current policy at the action boundary, and verify external receipts.

## Sources

- Agent Skills specification (version metadata is optional): https://agentskills.io/specification
- Temporal safe workflow deployments (deterministic replay and versioning): https://docs.temporal.io/develop/safe-deployments
- LangGraph persistence (thread-scoped checkpoints vs cross-thread stores): https://docs.langchain.com/oss/python/langgraph/persistence
- OpenTelemetry trace data model (partial data and asynchronous relationships): https://opentelemetry.io/docs/specs/otel/trace/data-model/
