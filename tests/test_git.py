import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pairloom.git import GitError, history, parse_history, pending


class StreamTests(unittest.TestCase):
    def test_nul_protocol_preserves_paths(self):
        header = b"\0" + b"a" * 40 + b"\0\0"
        paths = [b"tab\tfile", b"\nA", b"R100", b"bad-\xff", b"\\backslash"]
        raw = header + b"".join(b"A\0" + p + b"\0" for p in paths)
        (commit,) = parse_history(raw)
        self.assertTrue(commit.root)
        self.assertEqual(
            [c.path.encode("utf-8", "surrogateescape") for c in commit.changes], paths
        )

    def test_malformed_stream_rejected(self):
        header = b"\0" + b"1" * 40 + b"\0\0"
        for raw in [
            b"\0",
            b"truncated",
            b"nonempty\0",
            header + b"\nR100\0x\0",
            header + b"Z\0evil\0",
            header + b"M\0\0",
        ]:
            with self.subTest(raw=raw), self.assertRaises(GitError):
                parse_history(raw)

    def test_sha256_names_and_empty_commits(self):
        key = b"e" * 64
        raw = b"\0" + key + b"\0" + b"f" * 64 + b"\0\0" + b"f" * 64 + b"\0\0"
        first, second = parse_history(raw)
        self.assertTrue(first.root)
        self.assertFalse(second.root)
        self.assertFalse(second.changes)


@unittest.skipUnless(shutil.which("git"), "needs Git")
class LiveRepo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Local Tests")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.autocrlf", "false")
        self.file("old name", "example\n")
        self.commit()

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, capture_output=True, check=True
        ).stdout

    def file(self, name, value="contents"):
        (self.repo / name).write_text(value, encoding="utf-8")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "test", "--allow-empty")

    def test_real_rename_and_empty_commit(self):
        self.git("mv", "old name", "新 名字")
        self.commit()
        self.commit()
        data = history(self.repo, 10)
        self.assertTrue(data[0].root)
        (change,) = data[1].changes
        self.assertEqual((change.before, change.path), ("old name", "新 名字"))
        self.assertEqual(data[2].changes, ())
        self.assertEqual(history(self.repo, 2), data[1:])

    def test_merge_is_observed_once_against_first_parent(self):
        self.git("checkout", "-qb", "feature")
        self.file("feature")
        self.commit()
        self.git("checkout", "-q", "main")
        self.file("main")
        self.commit()
        self.git("merge", "--no-ff", "-qm", "combine", "feature")
        commits = history(self.repo, 10)
        self.assertEqual(len(commits), 3)
        self.assertEqual([c.path for c in commits[-1].changes], ["feature"])

    @unittest.skipIf(os.name == "nt", "Windows filenames exclude newlines")
    def test_literal_newline(self):
        self.file("a\nM\tb")
        self.commit()
        self.assertEqual(history(self.repo, 1)[0].changes[0].path, "a\nM\tb")

    def test_rename_in_index_and_working_tree(self):
        self.git("mv", "old name", "new name")
        self.file("untracked")
        self.assertEqual(pending(self.repo)[0].before, "old name")
        self.assertEqual(len(pending(self.repo, working=True)), 1)
        self.commit()
        self.file("new name", "changed")
        self.assertFalse(pending(self.repo))
        self.assertEqual(pending(self.repo, working=True)[0].path, "new name")

    def test_unresolved_merge_blocks_both_review_modes(self):
        self.git("checkout", "-qb", "feature")
        self.file("old name", "incoming\n")
        self.commit()
        self.git("checkout", "-q", "main")
        self.file("old name", "current\n")
        self.commit()
        with self.assertRaises(subprocess.CalledProcessError):
            self.git("merge", "feature")
        self.assertTrue(self.git("ls-files", "--unmerged"))
        for working in (False, True):
            with self.subTest(working=working), self.assertRaisesRegex(GitError, "unmerged"):
                pending(self.repo, working=working)
        self.file("old name", "resolved\n")
        self.git("add", "old name")
        for working in (False, True):
            self.assertEqual(pending(self.repo, working=working)[0].path, "old name")

    def test_cli_end_to_end(self):
        from pairloom.cli import parser, run

        for i in range(4):
            self.file("a", str(i))
            self.file("test a", "test " + str(i))
            self.commit()
        for i in range(5):
            self.file("b", "unrelated " + str(i))
            self.commit()
        self.file("a", "pending")
        self.git("add", "a")
        before = self.git("status", "--porcelain")
        data = run(parser().parse_args(["review", "--repo", str(self.repo)]))
        self.assertEqual(data["suggestions"][0]["path"], "test a")
        self.assertEqual(self.git("status", "--porcelain"), before)
        replay = run(parser().parse_args(["replay", "--repo", str(self.repo)]))
        self.assertEqual(replay["replay"]["trials"], 6)

    def test_empty_review_and_bad_repo(self):
        from pairloom.cli import parser, run

        with self.assertRaises(ValueError):
            run(parser().parse_args(["review", "--repo", str(self.repo)]))
        with self.assertRaises(GitError):
            history(self.repo / "not-a-checkout", 20)
