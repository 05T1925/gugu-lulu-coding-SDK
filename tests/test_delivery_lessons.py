import json
import unittest

from tests.helpers import TempRepo, run_cli, write
from wskill import delivery, flow, lessons, materials


class DeliveryTest(unittest.TestCase):
    def test_lifecycle(self):
        with TempRepo(git_init=False) as root:
            (root / ".wskill").mkdir()
            manifest = delivery.create(root, "order-refund", {"title": "订单退款入口", "kind": "requirement"})
            name = manifest["name"]
            self.assertRegex(name, r"^\d{4}-\d{2}-\d{2}-order-refund$")
            with self.assertRaises(delivery.DeliveryError) as ctx:
                delivery.create(root, name, {"title": "dup"})
            self.assertEqual(ctx.exception.code, "EXISTS")

            delivery.update(root, name, {"repos": [{"repo": "app", "branch": "me/feat/order-refund"}]})
            delivery.update(root, name, {"repos": {"repo": "app", "branch": "me/feat/order-refund"}})
            self.assertEqual(len(delivery.load(root, name)["repos"]), 1)

            with self.assertRaises(delivery.DeliveryError) as ctx:
                delivery.close(root, name)
            self.assertEqual(ctx.exception.code, "INCOMPLETE")
            delivery.update(root, name, {"mrs": ["!12"], "summary": "入口上线，退款原因待补"})
            closed = delivery.close(root, name)
            self.assertEqual(closed["status"], "closed")
            with self.assertRaises(delivery.DeliveryError):
                delivery.update(root, name, {"summary": "x"})

    def test_validation_and_list(self):
        with TempRepo(git_init=False) as root:
            with self.assertRaises(delivery.DeliveryError) as ctx:
                delivery.create(root, "Bad Slug", {"title": "x"})
            self.assertEqual(ctx.exception.code, "BAD_SLUG")
            with self.assertRaises(delivery.DeliveryError) as ctx:
                delivery.create(root, "x", {"title": "x", "kind": "nope"})
            self.assertEqual(ctx.exception.code, "INVALID_MANIFEST")
            delivery.create(root, "alpha", {"title": "Alpha 调研", "kind": "research"})
            delivery.create(root, "beta", {"title": "Beta", "kind": "bugfix"})
            self.assertEqual(len(delivery.list_all(root, "in-progress")), 2)
            self.assertEqual([m["title"] for m in delivery.list_all(root, None, ["调研"])], ["Alpha 调研"])

    def test_cli(self):
        with TempRepo(git_init=False) as root:
            (root / ".wskill").mkdir()
            code, payload = run_cli("delivery", "create", "demo", "--root", str(root),
                                    stdin=json.dumps({"title": "演示", "kind": "learning"}))
            self.assertEqual(code, 0)
            name = payload["manifest"]["name"]
            code, payload = run_cli("delivery", "list", "演示", "--root", str(root))
            self.assertEqual([m["name"] for m in payload["items"]], [name])
            code, payload = run_cli("delivery", "show", "missing", "--root", str(root))
            self.assertEqual((code, payload["error"]["code"]), (1, "NOT_FOUND"))


class LessonTest(unittest.TestCase):
    def test_create_numbering_and_validity(self):
        with TempRepo(git_init=False) as root:
            folder = root / "notes" / "lessons"
            first = lessons.create(folder, "Worktree 只隔离工作目录", "pitfall", ["git", "worktree"])
            second = lessons.create(folder, "中文标题", "pattern", [], slug="cn-title")
            self.assertTrue(first.name.startswith("L0001-worktree"))
            self.assertEqual(second.name, "L0002-cn-title.md")
            library = materials.load_library(root)
            self.assertEqual(len([m for m in library.materials if m.kind == "lesson"]), 2)
            # 刚建的卡还是模板：占位没填、「要点」为空，检查会拦下，直到写完
            self.assertEqual(sorted(d.code for d in library.diagnostics if d.code.startswith("LESSON")),
                             ["LESSON_PLACEHOLDER", "LESSON_PLACEHOLDER", "LESSON_SECTIONS", "LESSON_SECTIONS",
                              "LESSON_TAGS_MISSING"])
            with self.assertRaises(ValueError):
                lessons.create(folder, "x", "bogus", [])

    def test_numbering_skips_merged_ids(self):
        with TempRepo(git_init=False) as root:
            folder = root / "notes" / "lessons"
            lessons.create(folder, "第一张", "pattern", [], slug="one")
            write(root, "packages/core/rules/r.md", "- 某条要求（由原 L0007 并入）\n")
            self.assertEqual(lessons.next_id(folder), "L0008")
            third = lessons.create(folder, "第三张", "pattern", [], slug="three")
            self.assertEqual(third.name, "L0008-three.md")


class FlowTest(unittest.TestCase):
    def test_stage_machine_blocks_unfilled_and_gates_close(self):
        with TempRepo(git_init=False) as root:
            manifest = delivery.create(root, "fix-login", {"title": "登录超时", "kind": "bugfix"})
            name = manifest["name"]
            started = flow.start(root, name, "bugfix")
            self.assertEqual(started["state"]["current"], "reproduce")
            with self.assertRaises(delivery.DeliveryError) as ctx:
                flow.start(root, name, "bugfix")
            self.assertEqual(ctx.exception.code, "FLOW_EXISTS")
            with self.assertRaises(delivery.DeliveryError) as ctx:
                flow.advance(root, name)
            self.assertEqual(ctx.exception.code, "STAGE_UNFILLED")

            stages = ["reproduce", "locate", "fix", "regression", "closeout"]
            for index, stage in enumerate(stages):
                status = flow.status(root, name)
                self.assertEqual(status["current"], stage)
                path = status["file"]
                text = open(path, encoding="utf-8").read().replace(flow.PLACEHOLDER, "已写")
                open(path, "w", encoding="utf-8").write(text)
                delivery.update(root, name, {"summary": "根因是连接池耗尽", "artifacts": ["fix.patch"]})
                if index < len(stages) - 1:
                    with self.assertRaises(delivery.DeliveryError) as ctx:
                        delivery.close(root, name)
                    self.assertIn("工作流还在", str(ctx.exception))
                if stage in flow.human_gates(root, "bugfix"):
                    with self.assertRaises(delivery.DeliveryError) as ctx:
                        flow.advance(root, name)
                    self.assertEqual(ctx.exception.code, "HUMAN_GATE")
                    with self.assertRaises(delivery.DeliveryError):
                        flow.advance(root, name, approved_by="   ")
                    result = flow.advance(root, name, approved_by="用户A")
                else:
                    result = flow.advance(root, name)
            self.assertIsNone(result["state"]["current"])
            self.assertEqual(delivery.close(root, name)["status"], "closed")
            records = flow.history(root, name)
            self.assertEqual([r["stage"] for r in records], stages)
            gated = [r for r in records if r["gate"]]
            self.assertEqual([(r["stage"], r["approved_by"]) for r in gated], [("fix", "用户A")])
            self.assertTrue(all(r["approved_by"] is None for r in records if not r["gate"]))

    def test_human_gate_via_cli(self):
        with TempRepo(git_init=False) as root:
            (root / ".wskill").mkdir()
            name = delivery.create(root, "gate-cli", {"title": "门禁", "kind": "bugfix"})["name"]
            flow.start(root, name, "bugfix")

            def fill() -> None:
                path = flow.status(root, name)["file"]
                text = open(path, encoding="utf-8").read().replace(flow.PLACEHOLDER, "已写")
                open(path, "w", encoding="utf-8").write(text)

            for _ in range(2):  # reproduce、locate 不是门禁
                fill()
                flow.advance(root, name)
            fill()
            code, payload = run_cli("flow", "status", name, "--root", str(root))
            self.assertEqual(code, 0)
            self.assertEqual(payload["current"], "fix")
            self.assertIn("fix", payload["human_gates"])
            code, payload = run_cli("flow", "advance", name, "--root", str(root))
            self.assertEqual((code, payload["error"]["code"]), (1, "HUMAN_GATE"))
            code, payload = run_cli("flow", "advance", name, "--root", str(root), "--approved-by", "用户A")
            self.assertEqual(code, 0)
            self.assertEqual(flow.status(root, name)["current"], "regression")

    def test_unknown_workflow_and_missing_flow(self):
        with TempRepo(git_init=False) as root:
            name = delivery.create(root, "x", {"title": "x", "kind": "research"})["name"]
            with self.assertRaises(delivery.DeliveryError) as ctx:
                flow.start(root, name, "nope")
            self.assertEqual(ctx.exception.code, "WORKFLOW_UNKNOWN")
            with self.assertRaises(delivery.DeliveryError) as ctx:
                flow.status(root, name)
            self.assertEqual(ctx.exception.code, "FLOW_MISSING")


class DecisionLedgerTest(unittest.TestCase):
    def test_append_only_and_supersedes(self):
        with TempRepo(git_init=False) as root:
            name = delivery.create(root, "pay", {"title": "支付回调", "kind": "requirement"})["name"]
            first = flow.decide(root, name, {"type": "root-cause", "subject": "重复扣款", "action": "accept",
                                             "reason": "回调没有幂等键", "evidence": [{"source": "code", "fact": "x"}]})
            self.assertEqual(first["id"], "dec-001")
            second = flow.decide(root, name, {"type": "root-cause", "subject": "重复扣款", "action": "accept",
                                              "reason": "其实是客户端重试", "supersedes": "dec-001"})
            items = flow.decisions(root, name)
            self.assertEqual([(i["id"], i["active"]) for i in items], [("dec-001", False), ("dec-002", True)])
            self.assertEqual(second["supersedes"], "dec-001")
            for bad in ({"type": "x", "subject": "s", "action": "accept", "reason": "r"},
                        {"type": "review", "subject": "s", "action": "maybe", "reason": "r"},
                        {"type": "review", "subject": "s", "action": "pass"},
                        {"type": "review", "subject": "s", "action": "pass", "reason": "r", "supersedes": "dec-999"}):
                with self.assertRaises(delivery.DeliveryError):
                    flow.decide(root, name, bad)
            self.assertEqual(len(flow.decisions(root, name)), 2)

    def test_cli_decide(self):
        with TempRepo(git_init=False) as root:
            write(root, ".wskill/.keep", "")
            name = delivery.create(root, "cli", {"title": "t", "kind": "research"})["name"]
            code, payload = run_cli("decide", name, "--root", str(root),
                                    stdin=json.dumps({"type": "scope", "subject": "范围", "action": "defer",
                                                      "reason": "第二期再做"}))
            self.assertEqual(code, 0)
            code, payload = run_cli("decisions", name, "--root", str(root))
            self.assertEqual(payload["items"][0]["action"], "defer")


if __name__ == "__main__":
    unittest.main()
