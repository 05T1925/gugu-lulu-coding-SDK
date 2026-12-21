---
name: trace-completeness-audit
description: "Use this skill when Agent or distributed-system traces are being used to claim that required work ran, completed, or succeeded. Reconcile an independently supplied operation ledger with exported spans, separate missing telemetry from business failure, and report structural gaps without guessing causality."
agent_created: true
---

# 追踪完整性离线检查

## Purpose

Use this offline checker to reconcile required operation evidence against a partial trace export. It does not execute tools, query a telemetry backend, infer that unobserved work failed, or prove that an application-side ledger is durable.

## Workflow

1. Obtain an independently maintained list of required operations. Each expectation is identified by `(event_id, operation)` and can include `sampling: "kept" | "dropped" | "unknown"`. Never derive the expected list from the spans being audited.
2. Supply only trace metadata: trace and span IDs, optional parent span ID, operation name, status (`UNSET`, `OK`, `ERROR`), and event IDs. Do not include prompts, arguments, outputs, credentials, or personal data.
3. Run `scripts/example.py --test` for bundled tests, or pass a JSON file / `-` for a single audit. Keep the input and result local unless their content is approved for export.
4. Read result categories precisely:
   - `matched`: one observed span is linked to one expected operation. This proves only that the supplied export contains a matching span.
   - `sampled_out`: the expectation explicitly says sampling dropped the span. This is not execution failure.
   - `telemetry_missing`: expected but no matching span was supplied; execution outcome is unknown.
   - `duplicate_telemetry`: multiple spans claim the same expected operation; investigate retries and identity before deduplicating.
   - `unclaimed_spans`: observed event references have no corresponding expectation; review ledger coverage and correlation rules.
   - `missing_parent` / `parent_cycle`: structural issues in the supplied span slice. Absence of a referenced parent proves the supplied trace is incomplete; presence of all parents does not prove that all children were exported.
5. Treat span `UNSET` as not explicitly classified, not as `OK`. Treat span status separately from the business result in the source ledger. Do not use timestamps to invent parentage or causality; use IDs and explicit links.
6. For high-impact conclusions, verify the exporter lifecycle separately: queueing, flush completion, retry outcome, sampling decision and backend receipt are separate facts. A trace processor's flush result is not automatically a durable business acknowledgement.

## Input and safety boundaries

The JSON contract and semantics are in `references/api_reference.md`; the runnable example is `assets/fixture.json`. The checker uses only Python's standard library and does not access the network or filesystem other than reading the input file. It prints metadata-derived findings only. Keep event IDs pseudonymous and do not include sensitive payloads.
