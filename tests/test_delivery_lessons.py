import json
import unittest

from tests.helpers import TempRepo, git, run_cli, write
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

    def test_churn_counts_from_git_and_stop_rule(self):
        def card(root, n):
            write(root, f"notes/lessons/L{n:04d}-c{n}.md", f"---\nid: L{n:04d}\n---\n")

        def commit(root, message):
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", message)

        with TempRepo() as root:
            folder = root / "notes" / "lessons"
            for n in range(1, 13):
                card(root, n)
            commit(root, "feat: 12 张卡")
            for n in (1, 2):                       # 第一轮删 2 张
                (folder / f"L{n:04d}-c{n}.md").unlink()
            commit(root, "refactor(lessons): 合并 3 张")  # 自报的数不算，按 Git 历史算 2
            for n in (3, 4, 5):                    # 第二轮删 3 张：未递减
                (folder / f"L{n:04d}-c{n}.md").unlink()
            (folder / "L0006-c6.md").rename(folder / "L0006-renamed.md")  # 同号改名不算删卡
            commit(root, "refactor(lessons): 第二轮")
            card(root, 13)
            commit(root, "feat: 只加卡，不打断序列")
            verdict = lessons.audit_verdict(lessons.churn(folder))
            self.assertEqual([r["count"] for r in verdict["rounds"]], [2, 3])
            self.assertFalse(verdict["stop"])
            self.assertEqual(lessons.verdict_line(verdict["current"]),
                             "本轮合并数量 3，相比上一轮（2 张）是否递减：否")

            for n in (7, 8, 9):                    # 第三轮删 3 张：连续第二轮未递减
                (folder / f"L{n:04d}-c{n}.md").unlink()
            card(root, 1)                          # 拆回 L0001：记为拆回，不抵扣
            code, payload = run_cli("lesson", "churn", "--worktree", "--root", str(root))
            self.assertEqual(code, 1)
            self.assertTrue(payload["stop"])
            self.assertEqual(payload["restored"], ["L0001"])
            self.assertEqual([d["code"] for d in payload["diagnostics"]], ["LESSON_AUDIT_STOP"])
            self.assertEqual(payload["line"], "本轮合并数量 3，相比上一轮（3 张）是否递减：否")

            git(root, "checkout", "-q", "--", ".")  # 恢复删掉的卡
            (folder / "L0001-c1.md").unlink()
            code, payload = run_cli("lesson", "churn", "--worktree", "--root", str(root))
            self.assertEqual(code, 0)
            self.assertEqual(payload["line"], "本轮合并数量 0，相比上一轮（3 张）是否递减：是")

    def test_ledger_counts_zero_rounds_and_checks_git(self):
        def commit(root, message):
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", message)

        with TempRepo() as root:
            folder = root / "notes" / "lessons"
            for n in range(1, 10):
                write(root, f"notes/lessons/L{n:04d}-c{n}.md", f"---\nid: L{n:04d}\n---\n")
            commit(root, "feat: 9 张卡")
            for n in (1, 2, 3):
                (folder / f"L{n:04d}-c{n}.md").unlink()
            commit(root, "refactor: 第一轮删 3 张")
            # 没有台账时，--record 从头建：把 Git 里还没登记的删卡算作这一轮
            code, payload = run_cli("lesson", "churn", "--record", "--note", "首轮", "--root", str(root))
            self.assertEqual(code, 0)
            self.assertEqual(payload["recorded"]["removed"], ["L0001", "L0002", "L0003"])
            # 下一轮一张没删也登记：0 张的轮次占一轮
            code, payload = run_cli("lesson", "churn", "--record", "--root", str(root))
            self.assertEqual(payload["line"], "本轮合并数量 0，相比上一轮（3 张）是否递减：是")
            self.assertEqual(payload["recorded"]["round"], 2)
            # 第三轮删 4 张：和上一轮（0 张）比，而不是和最近一个删过卡的提交（3 张）比
            for n in (4, 5, 6, 7):
                (folder / f"L{n:04d}-c{n}.md").unlink()
            code, payload = run_cli("lesson", "churn", "--worktree", "--root", str(root))
            self.assertEqual(payload["line"], "本轮合并数量 4，相比上一轮（0 张）是否递减：否")
            self.assertFalse(payload["stop"])  # 上一轮 0 张不算「在审计且没递减」
            ledger = lessons.load_ledger(folder)
            self.assertEqual([r["round"] for r in ledger], [1, 2])
            # 台账记了 Git 里没删过的卡：以 Git 为准，报错
            data = json.loads((folder / lessons.LEDGER_NAME).read_text(encoding="utf-8"))
            data["rounds"][0]["removed"].append("L0009")
            (folder / lessons.LEDGER_NAME).write_text(json.dumps(data), encoding="utf-8")
            code, payload = run_cli("lesson", "churn", "--root", str(root))
            self.assertEqual(code, 1)
            self.assertEqual([d["code"] for d in payload["diagnostics"]], ["LEDGER_MISMATCH"])
            # 轮次号乱序：台账无效
            data["rounds"][1]["round"] = 1
            (folder / lessons.LEDGER_NAME).write_text(json.dumps(data), encoding="utf-8")
            code, payload = run_cli("lesson", "churn", "--root", str(root))
            self.assertEqual((code, payload["error"]["code"]), (2, "LEDGER_INVALID"))

    def test_ledger_stop_rule(self):
        def row(n, removed):
            return {"round": n, "removed": removed}
        events = [lessons.ChurnRound("c", "s", removed=[f"L{n:04d}" for n in range(1, 9)])]
        ledger = [row(1, ["L0001", "L0002"]), row(2, ["L0003", "L0004", "L0005"])]
        verdict = lessons.ledger_verdict(events, ledger)
        self.assertEqual(verdict["current"]["count"], 3)   # L0006–L0008 还没登记，算本轮
        self.assertTrue(verdict["stop"])                   # 2 → 3 → 3：连续两轮未递减
        verdict = lessons.ledger_verdict(events[:0], [row(1, []), row(2, [])])
        self.assertFalse(verdict["stop"])                  # 连续 0 张不是「标准放宽」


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
