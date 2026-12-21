#!/usr/bin/env python3
"""Audit a frozen run manifest without fetching or executing dependencies."""
import json
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(data):
    require(isinstance(data, dict), "input must be an object")
    checkpoint = data.get("checkpoint")
    manifest = data.get("manifest")
    retained = data.get("retained")
    current = data.get("current")
    require(isinstance(checkpoint, dict) and isinstance(manifest, dict), "checkpoint and manifest are required")
    require(isinstance(retained, list) and isinstance(current, dict), "retained and current are required")

    def ident(obj, fields, label):
        require(all(isinstance(obj.get(k), str) and obj[k] for k in fields), label + " identity is incomplete")

    fields = ("manifest_id", "manifest_digest")
    ident(checkpoint, fields + ("schema_version",), "checkpoint")
    ident(manifest, fields + ("schema_version",), "manifest")
    if checkpoint["manifest_id"] != manifest["manifest_id"] or checkpoint["manifest_digest"] != manifest["manifest_digest"]:
        return {"decision": "manifest_mismatch", "continue": False, "issues": ["checkpoint_ref_differs"]}
    if checkpoint["schema_version"] != manifest["schema_version"]:
        return {"decision": "manifest_mismatch", "continue": False, "issues": ["checkpoint_schema_differs"]}
    schemas = current.get("schema_versions")
    if not isinstance(schemas, list) or not all(isinstance(x, str) and x for x in schemas):
        raise ValueError("current.schema_versions must be a string array")
    ident(current, ("policy_epoch", "authorization_epoch"), "current")
    if manifest["schema_version"] not in schemas:
        return {"decision": "migrate_required", "continue": False, "issues": ["checkpoint_schema_unsupported"]}
    artifacts = manifest.get("artifacts")
    require(isinstance(artifacts, list), "manifest.artifacts must be an array")
    index = {}
    for item in retained:
        require(isinstance(item, dict), "retained entry must be an object")
        ident(item, ("source", "artifact_id", "version", "digest"), "retained")
        require(type(item.get("available")) is bool, "retained.available must be boolean")
        key = (item["source"], item["artifact_id"], item["version"])
        require(key not in index, "duplicate retained artifact")
        index[key] = item
    issues = []
    seen_artifacts = set()
    for artifact in artifacts:
        require(isinstance(artifact, dict), "artifact must be an object")
        ident(artifact, ("source", "artifact_id", "version", "digest"), "artifact")
        key = (artifact["source"], artifact["artifact_id"], artifact["version"])
        require(key not in seen_artifacts, "duplicate manifest artifact")
        seen_artifacts.add(key)
        found = index.get(key)
        if found is None or not found["available"]:
            issues.append({"artifact": list(key), "reason": "artifact_unavailable"})
        elif found["digest"] != artifact["digest"]:
            issues.append({"artifact": list(key), "reason": "integrity_mismatch"})
    if issues:
        decision = "integrity_mismatch" if any(x["reason"] == "integrity_mismatch" for x in issues) else "artifact_unavailable"
        return {"decision": decision, "continue": False, "issues": issues}
    if current.get("authorized") is not True:
        return {"decision": "authorization_revoked", "continue": False, "issues": ["current_authorization_missing_or_denied"]}
    if current.get("authorization_epoch") != current.get("policy_epoch"):
        return {"decision": "authorization_stale", "continue": False, "issues": ["current_policy_not_revalidated"]}
    return {"decision": "continue_pinned", "continue": True, "issues": [],
            "current_policy_epoch": current.get("policy_epoch"),
            "frozen_policy_epoch": manifest.get("policy_epoch"),
            "policy_epoch_changed": current.get("policy_epoch") != manifest.get("policy_epoch"),
            "digest_bytes_verified": False}


def tests():
    base = {
        "checkpoint": {"manifest_id": "r", "manifest_digest": "m1", "schema_version": "2"},
        "manifest": {"manifest_id": "r", "manifest_digest": "m1", "schema_version": "2", "policy_epoch": "p1", "artifacts": [{"source": "s", "artifact_id": "a", "version": "1", "digest": "d1"}]},
        "retained": [{"source": "s", "artifact_id": "a", "version": "1", "digest": "d1", "available": True}],
        "current": {"schema_versions": ["2"], "policy_epoch": "p1", "authorization_epoch": "p1", "authorized": True}}
    assert audit(base)["decision"] == "continue_pinned"
    changed = json.loads(json.dumps(base)); changed["current"]["policy_epoch"] = "p2"
    assert audit(changed)["decision"] == "authorization_stale"
    changed["current"]["authorization_epoch"] = "p2"
    assert audit(changed)["decision"] == "continue_pinned" and audit(changed)["policy_epoch_changed"]
    denied = json.loads(json.dumps(base)); denied["current"]["authorized"] = False
    assert audit(denied)["decision"] == "authorization_revoked"
    missing = json.loads(json.dumps(base)); missing["retained"] = []
    assert audit(missing)["decision"] == "artifact_unavailable"
    tampered = json.loads(json.dumps(base)); tampered["retained"][0]["digest"] = "d2"
    assert audit(tampered)["decision"] == "integrity_mismatch"
    mismatch = json.loads(json.dumps(base)); mismatch["checkpoint"]["manifest_digest"] = "other"
    assert audit(mismatch)["decision"] == "manifest_mismatch"
    migration = json.loads(json.dumps(base)); migration["current"]["schema_versions"] = ["3"]
    assert audit(migration)["decision"] == "migrate_required"
    duplicate = json.loads(json.dumps(base)); duplicate["retained"].append(dict(duplicate["retained"][0]))
    try:
        audit(duplicate)
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate retained identity must reject")
    missing_epoch = json.loads(json.dumps(base)); del missing_epoch["current"]["authorization_epoch"]
    try:
        audit(missing_epoch)
    except ValueError:
        pass
    else:
        raise AssertionError("missing authorization epoch must reject")
    skew = json.loads(json.dumps(base))
    skew["checkpoint"]["schema_version"] = "1"
    skew["current"]["schema_versions"] = ["1", "2"]
    assert audit(skew)["decision"] == "manifest_mismatch"
    return 11


def main(argv):
    if len(argv) == 2 and argv[1] == "--test":
        print("pass", tests())
        return 0
    try:
        if len(argv) == 1:
            from pathlib import Path
            argv = argv + [str(Path(__file__).resolve().parents[1] / "assets/fixture.json")]
        if len(argv) != 2:
            raise ValueError("usage: example.py --test | <json-file> | -")
        raw = sys.stdin.read() if argv[1] == "-" else open(argv[1], "r", encoding="utf-8").read()
        print(json.dumps(audit(json.loads(raw)), ensure_ascii=False, indent=2))
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print("invalid input:", str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
