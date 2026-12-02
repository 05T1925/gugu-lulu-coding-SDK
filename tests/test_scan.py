import unittest

from tests.helpers import TempRepo, git, run_cli, write
from wskill import scan

# 测试数据用拼接构造，避免本文件自己被扫描命中。
HOME = "/Us" + "ers/"
FAKE_GH = "gh" + "p_" + "A" * 36
FAKE_AWS = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
FAKE_PEM = "-----BEGIN " + "RSA PRIVATE KEY-----"


class ScanLineTest(unittest.TestCase):
    def test_local_path_and_placeholders(self):
        self.assertEqual(scan.scan_line(f"open {HOME}alice/project", []), [("local-path", len(HOME) + 5)])
        self.assertEqual(scan.scan_line(f"see {HOME}example/x and /home/test/y", []), [])
        windows = "C:\\" + "Users\\bob\\code"
        self.assertEqual(scan.scan_line(windows, [])[0][0], "local-path")

    def test_secret_patterns(self):
        kinds = lambda text: [kind for kind, _ in scan.scan_line(text, [])]
        self.assertEqual(kinds(f"token={FAKE_GH}"), ["github-token"])
        self.assertEqual(kinds(FAKE_AWS), ["aws-access-key"])
        self.assertEqual(kinds(FAKE_PEM), ["private-key"])
        self.assertEqual(kinds('password = "' + "s3cretValue12" + '"'), ["assigned-secret"])
        self.assertEqual(kinds('password = "short"'), [])

    def test_denylist_and_ignore_mark(self):
        self.assertEqual(scan.scan_line("ACME internal", ["acme"]), [("denylist", 4)])
        self.assertEqual(scan.scan_line(f"{HOME}alice  # wskill-scan: ignore", []), [])


class ScanRepoTest(unittest.TestCase):
    def test_staged_reports_line_numbers_without_echoing(self):
        with TempRepo() as root:
            write(root, "app.py", "a = 1\nb = 2\n")
            git(root, "add", ".")
            git(root, "commit", "-q", "-m", "base")
            write(root, "app.py", f"a = 1\nkey = '{FAKE_GH}'\nb = 2\npath = '{HOME}carol/x'\n")
            git(root, "add", "app.py")
            code, payload = run_cli("scan", "--staged", "--root", str(root))
            self.assertEqual(code, 1)
            found = sorted((d["line"], d["code"]) for d in payload["diagnostics"])
            self.assertEqual(found, [(2, "github-token"), (4, "local-path")])
            self.assertNotIn(FAKE_GH, str(payload))

    def test_since_worktree_all_and_denylist_file(self):
        with TempRepo() as root:
            git(root, "checkout", "-q", "-b", "feature")
            write(root, "notes.txt", "Mentioned ACME here\n")
            git(root, "add", ".")
            git(root, "commit", "-q", "-m", "feat")
            write(root, ".wskill/denylist.local.txt", "# comment\nacme\n")
            code, payload = run_cli("scan", "--since", "main", "--root", str(root))
            self.assertEqual(code, 1)
            self.assertEqual(payload["diagnostics"][0]["code"], "denylist")
            self.assertEqual(payload["denylist_size"], 1)
            write(root, "new.txt", f"{HOME}dave/secret\n")
            code, payload = run_cli("scan", "--worktree", "--root", str(root))
            self.assertEqual({d["path"] for d in payload["diagnostics"]}, {"new.txt", ".wskill/denylist.local.txt"})
            code, payload = run_cli("scan", "--all", "--root", str(root), "--exclude", "notes.txt")
            self.assertEqual(code, 0)

    def test_since_scans_each_commit_and_its_message(self):
        with TempRepo() as root:
            write(root, ".wskill/denylist.local.txt", "acme\nprojectx\n")
            git(root, "checkout", "-q", "-b", "feature")
            write(root, "doc.md", "intro\nuses Acme client\n")
            git(root, "add", "doc.md")
            git(root, "commit", "-q", "-m", "docs: add doc")
            first = git(root, "rev-parse", "--short", "HEAD").strip()
            write(root, "doc.md", "intro\nuses a generic client\n")
            git(root, "add", "doc.md")
            git(root, "commit", "-q", "-m", "docs: rename for ProjectX\n\nbody line")
            second = git(root, "rev-parse", "--short", "HEAD").strip()
            # 净 diff 里只剩通用写法，但中间提交和第二个提交的说明都推上去了
            net = git(root, "diff", "main...HEAD")
            self.assertNotIn("Acme", net)
            code, payload = run_cli("scan", "--since", "main", "--root", str(root))
            self.assertEqual(code, 1)
            found = sorted((d["path"], d["line"]) for d in payload["diagnostics"])
            self.assertEqual(found, sorted([(f"doc.md@{first}", 2), (f":提交说明@{second}", 1)]))
            self.assertNotIn("Acme", str(payload))
            self.assertNotIn("ProjectX", str(payload))

    def test_push_scans_only_commits_being_pushed(self):
        with TempRepo() as root:
            write(root, ".wskill/denylist.local.txt", "acme\n")
            git(root, "init", "-q", "--bare", str(root / "remote.git"))
            git(root, "remote", "add", "origin", str(root / "remote.git"))
            write(root, ".gitignore", "remote.git/\n.wskill/\n")
            write(root, "old.md", "acme was here before\n")  # 已推送的历史，pre-push 不再管
            git(root, "add", ".")
            git(root, "commit", "-q", "-m", "old")
            git(root, "push", "-q", "origin", "main")
            pushed = git(root, "rev-parse", "HEAD").strip()
            write(root, "new.md", "mentions Acme\n")
            git(root, "add", "new.md")
            git(root, "commit", "-q", "-m", "add")
            git(root, "rm", "-q", "new.md")
            git(root, "commit", "-q", "-m", "drop it again")
            head = git(root, "rev-parse", "HEAD").strip()
            first = git(root, "rev-parse", "--short", "HEAD~1").strip()
            stdin = f"refs/heads/main {head} refs/heads/main {pushed}\n"
            code, payload = run_cli("scan", "--push", "--root", str(root), stdin=stdin)
            self.assertEqual(code, 1)
            self.assertEqual([d["path"] for d in payload["diagnostics"]], [f"new.md@{first}"])
            # 新分支：远端没有这个引用，扫所有远端分支都没有的提交（同样只有那两个）
            stdin = f"refs/heads/topic {head} refs/heads/topic {'0' * 40}\n"
            code, payload = run_cli("scan", "--push", "--root", str(root), stdin=stdin)
            self.assertEqual([d["path"] for d in payload["diagnostics"]], [f"new.md@{first}"])
            # 删除远端分支：不扫
            stdin = f"(delete) {'0' * 40} refs/heads/topic {head}\n"
            code, payload = run_cli("scan", "--push", "--root", str(root), stdin=stdin)
            self.assertEqual((code, payload["diagnostics"]), (0, []))

    def test_large_file_in_history_is_flagged_even_if_deleted(self):
        with TempRepo() as root:
            git(root, "checkout", "-q", "-b", "feature")
            (root / "big.bin").write_bytes(b"x" * 2048)
            git(root, "add", "big.bin")
            git(root, "commit", "-q", "-m", "add big")
            git(root, "rm", "-q", "big.bin")
            git(root, "commit", "-q", "-m", "remove big")
            found = scan.large_files(root, "since", "main", limit=1024)
            self.assertEqual([(d.path, d.code) for d in found], [("big.bin", "large-file")])
            self.assertEqual(scan.large_files(root, "since", "main", limit=4096), [])
            (root / "staged.bin").write_bytes(b"y" * 2048)
            git(root, "add", "staged.bin")
            self.assertEqual([d.path for d in scan.large_files(root, "staged", limit=1024)], ["staged.bin"])

    def test_parse_diff_skips_deleted_files(self):
        diff = "+++ /dev/null\n@@ -1 +0,0 @@\n-gone\n+++ b/x.txt\n@@ -0,0 +5,2 @@\n+one\n+two\n"
        lines = list(scan._parse_diff(diff))
        self.assertEqual([(l.path, l.line, l.text) for l in lines], [("x.txt", 5, "one"), ("x.txt", 6, "two")])


if __name__ == "__main__":
    unittest.main()
