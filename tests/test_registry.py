import contextlib
import copy
import importlib.util
import io
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("registry", ROOT / "skills/matching-decompilation/scripts/registry.py")
registry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registry)


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = registry.main(list(argv))
    return code, out.getvalue()


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.reg = registry.load()

    def broken(self, table, **change):
        reg = copy.deepcopy(self.reg)
        row = reg[table][0]
        for key, value in change.items():
            row.pop(key, None) if value is None else row.__setitem__(key, value)
        return registry.problems(reg)

    def test_authored_registry_is_valid(self):
        self.assertEqual(registry.problems(self.reg), [])

    def test_schema_errors_are_reported(self):
        self.assertTrue(self.broken("tools", status="best"))
        self.assertTrue(self.broken("tools", status="recommended", tests=None))
        self.assertTrue(self.broken("tools", status="superseded"))
        self.assertTrue(self.broken("tools", refs=None))
        self.assertTrue(self.broken("tools", refs=["pop2_recon:tools/omf.py"]))
        self.assertTrue(self.broken("tools", refs=["matchkit/no/such/file.py"]))
        self.assertEqual(self.broken("tools", refs=["matchkit/problem.py"]), [])
        self.assertTrue(self.broken("tools", refs=None, external=["https://github.com/a/b/blob/main/x.py"]))
        self.assertTrue(self.broken("tools", surprise="x"))
        self.assertTrue(self.broken("tried", outcome="bad"))
        self.assertTrue(self.broken("tools", id=self.reg["tools"][1]["id"]))

    def test_external_source_can_replace_a_local_ref(self):
        url = "https://github.com/a/b/blob/" + "0" * 40 + "/x.py"
        self.assertEqual(self.broken("tried", refs=None, external=[url]), [])
        self.assertEqual(self.broken("backlog", source=url), [])
        self.assertTrue(self.broken("backlog", source="https://github.com/a/b/blob/main/x.py"))
        self.assertTrue(self.broken("tools", refs=[url]))

    def test_fit_orders_exact_then_other_version_then_port(self):
        row = {"compiler": ["watcom-10.6"], "format": ["omf"]}
        self.assertEqual(registry.fit(row, [("compiler", "watcom-10.6")]), 0)
        self.assertEqual(registry.fit(row, [("compiler", "watcom")]), 0)
        self.assertEqual(registry.fit(row, [("compiler", "watcom-11.0")]), 1)
        self.assertEqual(registry.fit(row, [("compiler", "watcom-10.6"), ("format", "coff")]), 2)
        self.assertEqual(registry.fit(row, [("language", "c")]), 0)
        self.assertEqual(registry.fit({"compiler": ["msvc-5"]}, [("compiler", "msvc-5-rtm")]), 0)

    def test_queries(self):
        code, out = run("find", "--for", "compiler:msvc-5-rtm", "format:coff", "--family", "search")
        self.assertEqual(code, 0)
        self.assertLess(out.index("whole-unit-trial"), out.index("edit-search-rayman"))
        self.assertIn("retry if", run("tried", "vc5")[1])
        self.assertEqual(run("show", "no-such-entry")[0], 1)

    def test_drift_names_the_entry_behind_a_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "demo"
            repo.mkdir()

            def git(*args):
                return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                                       "-c", "core.hooksPath=", *args], check=True, capture_output=True, text=True).stdout.strip()

            git("init", "-q")
            (repo / "a.py").write_text("1\n")
            git("add", ".")
            git("commit", "-qm", "one")
            first = git("rev-parse", "--short", "HEAD")
            (repo / "a.py").write_text("2\n")
            git("commit", "-qam", "two")
            reg = {"tools": [{"id": "demo-tool", "refs": [f"demo@{first}:a.py"]}], "tried": [{"id": "t", "external": []}],
                   "repos": [{"name": "demo", "reviewed": first, "date": "2026-01-01"}]}
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                registry.drift(reg, "", Path(tmp))
            self.assertIn("1 commits since", out.getvalue())
            self.assertIn("a.py  <- demo-tool", out.getvalue())

            git("tag", "tools", first)
            reg["repos"][0]["at"] = "tools"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                registry.drift(reg, "", Path(tmp))
            self.assertEqual(out.getvalue(), "no new commits in any repository since its last review\n")


if __name__ == "__main__":
    unittest.main()
