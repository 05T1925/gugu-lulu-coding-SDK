# Input contract and interpretation

## JSON shape

```json
{
  "expected": [
    {"event_id": "evt-1", "operation": "tool.call", "sampling": "kept"}
  ],
  "spans": [
    {
      "trace_id": "trace-a",
      "span_id": "span-1",
      "parent_span_id": null,
      "operation": "tool.call",
      "status": "UNSET",
      "event_ids": ["evt-1"],
      "links": []
    }
  ]
}
```

- `expected` is an independent operation ledger, not reconstructed from traces. `event_id` and `operation` form the correlation key. `sampling` is optional and defaults to `unknown`.
- `spans` is the supplied trace slice. `trace_id` and `span_id` identify a span; `parent_span_id` is a same-trace parent reference or `null`; `links` contains explicit related span references, each with `trace_id` and `span_id`.
- `status` is one of `UNSET`, `OK`, or `ERROR`. It reports span status, not a transaction result or proof that a business operation committed.
- Each span's `event_ids` is a list of pseudonymous IDs only. Payloads and tool inputs/outputs are intentionally excluded.

## Classifications

For each expected key:

- One matching span → `matched`, carrying the span status and trace/span identity.
- No matching span + sampling `dropped` → `sampled_out`.
- No matching span + sampling `kept` or `unknown` → `telemetry_missing`; the intended operation's execution outcome remains unknown.
- More than one matching span → `duplicate_telemetry`; do not collapse records until retries versus duplicate export are separately identified.

Unreferenced event IDs in observed spans are `unclaimed_spans`. Repeated event references inside one span are reported as malformed input. Duplicate `(trace_id, span_id)` identities, missing parent IDs, missing link targets and parent cycles are structural findings.

## Non-claims

The checker cannot prove that `expected` is complete, that a source ledger is persistent, that sampling metadata is truthful, that an exporter has delivered data, or that an operation is correct. A trace with all parent references present can still be missing children. Links add relationships but do not merge traces or replace the parent field. Wall-clock order is not a substitute for causal IDs.

## Sources used for this contract

- OpenTelemetry, Traces Data Model: https://opentelemetry.io/docs/specs/otel/trace/data-model/
- OpenTelemetry, Tracing API: https://opentelemetry.io/docs/specs/otel/trace/api/
- CloudEvents v1.0.2 specification: https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md
- OpenAI Agents JS tracing guide: https://openai.github.io/openai-agents-js/guides/tracing/
