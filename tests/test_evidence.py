import unittest

from wskill import evidence
from wskill.evidence import Ambiguous, Evidence, Operation, Rejected

FAKE_GH = "gh" + "p_" + "B" * 36


def auth(op, elevated=False, parameters=None):
    scope = {"action": op.action, "target": op.target}
    if parameters is not None:
        scope["parameters"] = parameters
    return {"source": "user", "scope": scope, **({"elevated": True} if elevated else {})}


class FingerprintAndRedactTest(unittest.TestCase):
    def test_fingerprint_is_order_independent(self):
        a = evidence.plan_fingerprint({"a": 1, "b": [1, 2]})
        b = evidence.plan_fingerprint({"b": [1, 2], "a": 1})
        self.assertEqual(a, b)
        self.assertTrue(a.startswith("sha256:"))
        self.assertNotEqual(a, evidence.plan_fingerprint({"a": 2, "b": [1, 2]}))

    def test_redact(self):
        data = {"password": "hunter2", "headers": {"Authorization": "Bearer x"}, "note": f"use {FAKE_GH}",
                "list": [{"api_key": "k"}], "empty_token": ""}
        out = evidence.redact(data)
        self.assertEqual(out["password"], "***")
        self.assertEqual(out["headers"]["Authorization"], "***")
        self.assertEqual(out["note"], "use ***")
        self.assertEqual(out["list"][0]["api_key"], "***")
        self.assertEqual(out["empty_token"], "")

    def test_evidence_rejects_unknown_status_and_unverified(self):
        with self.assertRaises(ValueError):
            Evidence("x", "done", {})
        with self.assertRaises(ValueError):
            Evidence("x", "verified", {})


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        self.op = Operation("create-release", {"repo": "demo", "tag": "v1"}, {"notes": "n"}, actor="me")
        self.remote = {"latest": "v0"}

    def ready(self):
        ev, planned = evidence.plan(self.op, lambda: self.remote, {"clean": lambda: True})
        self.assertEqual(ev.status, "ready")
        self.assertEqual(planned["remoteState"], self.remote)
        return ev.plan_fingerprint

    def test_plan_blocked_by_check(self):
        for outcome in ("工作区不干净", False):
            ev, planned = evidence.plan(self.op, None, {"clean": lambda o=outcome: o})
            self.assertEqual(ev.status, "blocked")
            self.assertEqual(planned, {})

    def test_execute_verified(self):
        fp = self.ready()
        calls = []
        ev = evidence.execute(self.op, fp, auth(self.op), lambda: calls.append(1) or {"id": "r1"},
                              lambda: self.remote, verify=lambda r: {"method": "json-text", "state": "ok"})
        self.assertEqual((ev.status, len(calls)), ("verified", 1))
        self.assertEqual(ev.resources, [{"id": "r1"}])

    def test_execute_blocks_on_drift_without_writing(self):
        fp = self.ready()
        self.remote["latest"] = "v1"
        calls = []
        ev = evidence.execute(self.op, fp, auth(self.op), lambda: calls.append(1), lambda: self.remote)
        self.assertEqual(ev.status, "blocked")
        self.assertIn("漂移", ev.reason)
        self.assertEqual(calls, [])

    def test_execute_status_mapping(self):
        fp = self.ready()
        cases = [
            (lambda: (_ for _ in ()).throw(Rejected("409")), None, "failed"),
            (lambda: (_ for _ in ()).throw(Ambiguous("timeout")), None, "uncertain"),
            (lambda: (_ for _ in ()).throw(RuntimeError("boom")), None, "uncertain"),
            (lambda: None, None, "uncertain"),
            (lambda: {"id": "r"}, None, "submitted"),
            (lambda: {"id": "r"}, lambda r: None, "submitted"),
            (lambda: {"id": "r"}, lambda r: (_ for _ in ()).throw(Rejected("bad")), "failed"),
        ]
        for write, verify, expected in cases:
            with self.subTest(expected=expected):
                ev = evidence.execute(self.op, fp, auth(self.op), write, lambda: self.remote, verify=verify)
                self.assertEqual(ev.status, expected)

    def test_authorization_rules(self):
        fp = self.ready()
        noop = lambda: {"id": "x"}
        self.assertEqual(evidence.execute(self.op, fp, None, noop, lambda: self.remote).status, "blocked")
        wrong = {"source": "user", "scope": {"action": "other", "target": self.op.target}}
        self.assertEqual(evidence.execute(self.op, fp, wrong, noop, lambda: self.remote).status, "blocked")

        delete = Operation("delete-branch", {"repo": "demo", "branch": "old"}, {"force": False})
        ev, _ = evidence.plan(delete)
        self.assertTrue(delete.elevated)
        self.assertEqual(evidence.execute(delete, ev.plan_fingerprint, auth(delete), noop).status, "blocked")
        good = auth(delete, elevated=True, parameters={"force": False})
        self.assertEqual(evidence.execute(delete, ev.plan_fingerprint, good, noop).status, "submitted")

    def test_resume_is_read_only(self):
        self.assertEqual(evidence.resume("a", {}, [], lambda i: {}).status, "blocked")
        self.assertEqual(evidence.resume("a", {}, ["1", "2"], lambda i: {"state": "succeeded"}).status, "verified")
        self.assertEqual(evidence.resume("a", {}, ["1"], lambda i: {"state": "running"}).status, "submitted")
        self.assertEqual(evidence.resume("a", {}, ["1"], lambda i: {"state": "failed"}).status, "failed")

    def test_to_dict_is_redacted(self):
        ev = Evidence("a", "blocked", {"token": "abc"}, reason=f"saw {FAKE_GH}")
        out = ev.to_dict()
        self.assertEqual(out["target"]["token"], "***")
        self.assertNotIn(FAKE_GH, out["reason"])


if __name__ == "__main__":
    unittest.main()
