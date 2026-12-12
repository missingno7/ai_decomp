import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import check_skill


class ReviewTests(unittest.TestCase):
    def test_select_whole_sections_without_partial_word_matches(self):
        doc = "# Intro\n## LE reader\nfirst\n## Other\nleaves\n## DOS\nsupports LE.\n"
        self.assertEqual(check_skill.matching_sections(doc, "le"),
                         ["## LE reader\nfirst", "## DOS\nsupports LE."])
        self.assertEqual(check_skill.matching_sections(doc, "unknown"), [])

    def test_unknown_topic_is_an_error(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_skill.main(["--review", "missing-topic-xyz"]), 1)

    def test_real_git_history_drift_and_missing_pins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "example"

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", str(repo), "-c", "user.name=Test", "-c",
                     "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                     "-c", "core.autocrlf=false",
                     *args], text=True).strip()

            repo.mkdir()
            git("init", "-q")
            for name in ("unchanged", "changed", "removed"):
                (repo / name).write_bytes(b"before\n")
            git("add", ".")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            (repo / "changed").write_bytes(b"after\n")
            (repo / "removed").unlink()
            git("commit", "-qam", "revision")
            later = git("rev-parse", "HEAD")
            (repo / "unchanged").write_bytes(b"local edit\n")
            pins = {(base, p): {"test.md"} for p in ["", "unchanged", "changed", "removed"]}
            errors, skipped = [], set()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                n = check_skill.review_evidence({"example": pins, "absent": pins}, errors,
                                                skipped, review=True, parent=root)
            self.assertEqual((n, errors, skipped), (4, [], {"absent"}))
            message = output.getvalue()
            self.assertIn(f"changed: example@{base}:changed", message)
            self.assertIn(f"absent: example@{base}:removed", message)
            self.assertNotIn("unchanged", message)
            self.assertEqual((repo / "unchanged").read_bytes(), b"local edit\n")

            # Viewing a historical revision is different from finding a newer copy.
            git("checkout", "-q", "--detach", base)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                check_skill.review_evidence({"example": {(later, "changed"): {"other.md"}}},
                                            errors, skipped, review=True, parent=root)
            self.assertIn("pin outside HEAD history", output.getvalue())
            self.assertEqual(errors, [])

            other = root / "other"
            other.mkdir()
            subprocess.check_call(["git", "-C", str(other), "init", "-q"])
            same_pin = {(base, "unchanged"): {"test.md"}}
            n = check_skill.review_evidence({"example": same_pin, "other": same_pin},
                                            errors, skipped, parent=root)
            self.assertEqual(n, 1)
            self.assertEqual(len(errors), 1)
            self.assertIn("unresolved evidence other@", errors[0])
            check_skill.review_evidence({"example": {(base, "missing-file.xyz"): {"guide.md"}}},
                                        errors, skipped, parent=root)
            self.assertEqual(len(errors), 2)
            self.assertIn("missing-file.xyz", errors[-1])
