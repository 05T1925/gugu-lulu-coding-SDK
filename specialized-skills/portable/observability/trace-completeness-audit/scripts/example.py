#!/usr/bin/env python3
"""Reconcile an independent expected-operation ledger with an exported span slice."""
import json
import sys
from pathlib import Path
from collections import defaultdict

STATUSES = {"UNSET", "OK", "ERROR"}
SAMPLING = {"kept", "dropped", "unknown"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(data):
    require(isinstance(data, dict), "input must be an object")
    expected = data.get("expected")
    spans = data.get("spans")
    require(isinstance(expected, list) and isinstance(spans, list), "expected and spans must be arrays")
    exp = {}
    for row in expected:
        require(isinstance(row, dict), "expected row must be an object")
        event_id = row.get("event_id")
        operation = row.get("operation")
        sampling = row.get("sampling", "unknown")
        require(isinstance(event_id, str) and event_id, "event_id must be a non-empty string")
        require(isinstance(operation, str) and operation, "operation must be a non-empty string")
        require(isinstance(sampling, str) and sampling in SAMPLING, "unknown sampling state")
        key = (event_id, operation)
        require(key not in exp, "duplicate expected operation")
        exp[key] = sampling

    by_key = defaultdict(list)
    spans_by_identity = defaultdict(list)
    structural = {"duplicate_span_ids": [], "missing_parent": [], "missing_link_target": [], "parent_cycles": [], "duplicate_event_refs": []}
    normalized = []
    for index, row in enumerate(spans):
        require(isinstance(row, dict), "span row must be an object")
        trace_id = row.get("trace_id")
        span_id = row.get("span_id")
        parent_id = row.get("parent_span_id")
        operation = row.get("operation")
        status = row.get("status")
        event_ids = row.get("event_ids")
        links = row.get("links", [])
        require(isinstance(trace_id, str) and trace_id, "trace_id must be non-empty")
        require(isinstance(span_id, str) and span_id, "span_id must be non-empty")
        require(parent_id is None or isinstance(parent_id, str) and parent_id, "parent_span_id is invalid")
        require(isinstance(operation, str) and operation, "operation must be non-empty")
        require(isinstance(status, str) and status in STATUSES, "unknown span status")
        require(isinstance(event_ids, list) and all(isinstance(x, str) and x for x in event_ids), "event_ids must be non-empty strings")
        require(len(event_ids) == len(set(event_ids)), "duplicate event reference in span")
        require(isinstance(links, list), "links must be an array")
        clean_links = []
        for link in links:
            require(isinstance(link, dict) and isinstance(link.get("trace_id"), str) and link["trace_id"] and isinstance(link.get("span_id"), str) and link["span_id"], "link target is invalid")
            clean_links.append((link["trace_id"], link["span_id"]))
        identity = (trace_id, span_id)
        spans_by_identity[identity].append(index)
        normalized.append({"trace_id": trace_id, "span_id": span_id, "parent_span_id": parent_id,
                           "operation": operation, "status": status, "event_ids": event_ids,
                           "links": clean_links})
        for event_id in event_ids:
            by_key[(event_id, operation)].append(index)

    for identity, indexes in spans_by_identity.items():
        if len(indexes) > 1:
            structural["duplicate_span_ids"].append({"trace_id": identity[0], "span_id": identity[1], "count": len(indexes)})
    identity_set = set(spans_by_identity)
    for row in normalized:
        if row["parent_span_id"] is not None and (row["trace_id"], row["parent_span_id"]) not in identity_set:
            structural["missing_parent"].append({"trace_id": row["trace_id"], "span_id": row["span_id"], "parent_span_id": row["parent_span_id"]})
        for target in row["links"]:
            if target not in identity_set:
                structural["missing_link_target"].append({"trace_id": row["trace_id"], "span_id": row["span_id"], "target_trace_id": target[0], "target_span_id": target[1]})

    parent_edges = {}
    for row in normalized:
        identity = (row["trace_id"], row["span_id"])
        if identity not in parent_edges:
            parent_edges[identity] = (row["trace_id"], row["parent_span_id"]) if row["parent_span_id"] else None
    done = set()
    for start in parent_edges:
        path = []
        positions = {}
        current = start
        while current is not None and current in parent_edges and current not in done:
            if current in positions:
                cycle = path[positions[current]:] + [current]
                structural["parent_cycles"].append([[t, s] for t, s in cycle])
                break
            positions[current] = len(path)
            path.append(current)
            current = parent_edges[current]
        done.update(path)

    results = []
    for key, sampling in exp.items():
        indexes = by_key.get(key, [])
        if len(indexes) == 0:
            state = "sampled_out" if sampling == "dropped" else "telemetry_missing"
            results.append({"event_id": key[0], "operation": key[1], "state": state, "sampling": sampling})
        elif len(indexes) > 1:
            results.append({"event_id": key[0], "operation": key[1], "state": "duplicate_telemetry", "span_count": len(indexes)})
        else:
            row = normalized[indexes[0]]
            results.append({"event_id": key[0], "operation": key[1], "state": "matched", "status": row["status"], "trace_id": row["trace_id"], "span_id": row["span_id"]})

    unclaimed = []
    for index, row in enumerate(normalized):
        for event_id in row["event_ids"]:
            if (event_id, row["operation"]) not in exp:
                unclaimed.append({"event_id": event_id, "operation": row["operation"], "span_index": index})
    return {"operations": results, "structural": structural, "unclaimed_spans": unclaimed,
            "complete_trace_claim": "not_proven", "operation_success_claim": "not_inferred"}


def run_tests():
    fixture = {
        "expected": [{"event_id": "a", "operation": "run", "sampling": "kept"},
                     {"event_id": "b", "operation": "tool", "sampling": "dropped"},
                     {"event_id": "c", "operation": "verify"}],
        "spans": [{"trace_id": "t", "span_id": "root", "parent_span_id": None, "operation": "run", "status": "UNSET", "event_ids": ["a"]},
                  {"trace_id": "t", "span_id": "child", "parent_span_id": "absent", "operation": "verify", "status": "ERROR", "event_ids": ["c"], "links": [{"trace_id": "other", "span_id": "x"}]}]
    }
    result = audit(fixture)
    assert [x["state"] for x in result["operations"]] == ["matched", "sampled_out", "matched"]
    assert result["operations"][0]["status"] == "UNSET"
    assert result["structural"]["missing_parent"]
    assert result["structural"]["missing_link_target"]
    assert result["complete_trace_claim"] == "not_proven"

    duplicate = dict(fixture)
    duplicate["spans"] = fixture["spans"] + [dict(fixture["spans"][0], span_id="root-2")]
    assert audit(duplicate)["operations"][0]["state"] == "duplicate_telemetry"

    parent_cycle = {"expected": [], "spans": [
        {"trace_id": "t", "span_id": "a", "parent_span_id": "b", "operation": "x", "status": "OK", "event_ids": []},
        {"trace_id": "t", "span_id": "b", "parent_span_id": "a", "operation": "y", "status": "OK", "event_ids": []}]}
    assert audit(parent_cycle)["structural"]["parent_cycles"]

    clean_parent = {"expected": [{"event_id": "e", "operation": "x"}], "spans": [
        {"trace_id": "t", "span_id": "a", "parent_span_id": None, "operation": "root", "status": "OK", "event_ids": []},
        {"trace_id": "t", "span_id": "b", "parent_span_id": "a", "operation": "x", "status": "OK", "event_ids": ["e"]}]}
    assert not audit(clean_parent)["structural"]["missing_parent"]
    assert audit(clean_parent)["complete_trace_claim"] == "not_proven"

    cross_trace_link = {"expected": [], "spans": [
        {"trace_id": "t1", "span_id": "a", "parent_span_id": None, "operation": "send", "status": "OK", "event_ids": [], "links": []},
        {"trace_id": "t2", "span_id": "b", "parent_span_id": None, "operation": "consume", "status": "OK", "event_ids": [], "links": [{"trace_id": "t1", "span_id": "a"}]}]}
    assert not audit(cross_trace_link)["structural"]["missing_link_target"]

    try:
        audit({"expected": [{"event_id": "e", "operation": "x"}, {"event_id": "e", "operation": "x"}], "spans": []})
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate expected key must reject")

    wrong_operation = {"expected": [{"event_id": "e", "operation": "wanted"}], "spans": [
        {"trace_id": "t", "span_id": "s", "parent_span_id": None, "operation": "other", "status": "OK", "event_ids": ["e"]}]}
    result = audit(wrong_operation)
    assert result["operations"][0]["state"] == "telemetry_missing"
    assert result["unclaimed_spans"] == [{"event_id": "e", "operation": "other", "span_index": 0}]
    return 7


def main(argv):
    if len(argv) == 2 and argv[1] == "--test":
        print("pass", run_tests())
        return 0
    try:
        if len(argv) == 1:
            argv = argv + [str(Path(__file__).resolve().parents[1] / "assets/fixture.json")]
        if len(argv) != 2:
            raise ValueError("usage: example.py --test | <json-file> | -")
        raw = sys.stdin.read() if argv[1] == "-" else open(argv[1], "r", encoding="utf-8").read()
        data = json.loads(raw)
        print(json.dumps(audit(data), ensure_ascii=False, indent=2))
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print("invalid input:", str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
