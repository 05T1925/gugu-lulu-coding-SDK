# Research Report

> **Brief.** Design a portable agent runtime that survives restarts and streams progress.

## Executive Summary

Event-sourced runs + stateless executors give cheap recovery and replayable UX.

## architecture — Persist facts, derive state.

- [A] State lives in an append-only log ([source](https://example.com/event-sourcing))

## Actionable Implications

- Model runs as logs, not function calls
- Expose a cursor for resumable streams

## Worth Re-examining

- A single global log becomes a write hotspot

## Open Questions

- Compaction strategy for long runs

## Limitations (independent critique)

- Only one source read per angle

## Sources

- [A] [Event sourcing basics](https://example.com/event-sourcing)
