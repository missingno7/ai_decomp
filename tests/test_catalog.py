import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import catalog  # noqa: E402


def info(name, about="", readme="", files=("src",), language="C", topics=(), fork=False):
    return {"nameWithOwner": "someone/" + name, "description": about, "readme": readme, "files": list(files),
            "primaryLanguage": {"name": language} if language else None, "topics": list(topics), "isFork": fork,
            "stargazerCount": 1, "createdAt": "2026-01-01T00:00:00Z", "pushedAt": "2026-02-01T00:00:00Z"}


def listed(tool="", notes="", progress=None, methods=("Matching decomp",)):
    return {"listing": {"game": "A Game", "platform": "PC", "methods": list(methods), "tool": tool, "notes": notes,
                        "progress": progress}}


class Decide(unittest.TestCase):
    """Each case is a kind of repository that the first version of the rules put in the wrong place."""

    def check(self, expected, entry, repository):
        level, reason = catalog.decide(entry, repository)
        self.assertEqual(expected, level or reason)

    def test_own_words_decide(self):
        self.check("stated", {}, info("x-decomp", "Matching decompilation of X"))
        self.check("signs", {}, info("x-decomp", "X", "The rebuilt x.exe is **byte-identical** to the shipped one."))
        self.check("signs", {}, info("x-decomp", "X", files=("src", "objdiff.json")))
        self.check("no sign of matching", {}, info("x-decomp", "Decompilation of X"))

    def test_a_list_alone_is_the_weakest_level(self):
        self.check("listed", listed(), info("x", "Decompilation of X"))
        self.check("stated", listed(), info("x", "Decompilation of X", files=("src", "x.sha1")))

    def test_identical_assets_are_not_a_matching_program(self):
        self.check("no sign of matching", {}, info("x-decomp", "X", "Repacked archives are byte-identical to the disc."))

    def test_denial(self):
        self.check("says it does not match", listed(), info("x", "Decompilation of X", "This is not a matching decompilation."))
        self.check("says it does not match", listed(), info("x", "A non-matching decompilation of X"))
        self.check("says it does not match", {}, info("x-decomp", "X", "Its output is **not** byte-identical to the original."))

    def test_an_unfinished_function_is_not_a_denial(self):
        self.check("signs", {}, info("x-decomp", "X", "Matching decompilation. x.exe is not yet byte exact."))
        self.check("stated", {}, info("x-decomp", "Matching decompilation of X", "A byte match is the proof, not the end goal."))

    def test_empty_repositories_have_no_source(self):
        self.check("no source", listed(), info("x", "Decompilation of X", files=("README.md", "LICENSE"), language=None))
        self.check("no source", {}, info("x", "X matching decompilation claim and progress."))

    def test_assembly_listings_and_ports_are_left_out(self):
        self.check("assembly only", {}, info("x-disassembly", "Byte-exact disassembly of X", language="Assembly"))
        self.check("port or mod", {}, info("x-port", "Native PC port of X"))
        self.check("listed", listed(), info("x-decomp", "Complete decompilation and Linux port of X"))


class Row(unittest.TestCase):
    def test_compilers_follow_the_platform(self):
        text = "Built with Watcom C/C++ 10.6. The tools need Visual Studio 2022. Compare the CodeWarrior version."
        names, versions = catalog.compilers({}, info("x", readme=text), "DOS")
        self.assertEqual((["Watcom"], ["Watcom C/C++ 10.6"]), (names, versions))

    def test_the_better_known_copy_stays(self):
        rows = [{"repo": "a/x", "stars": 1, "created": "2025"}, {"repo": "b/x", "stars": 9, "created": "2026"}]
        same = {"a/x": info("x", readme="word " * 100), "b/x": info("x", readme="word " * 100)}
        self.assertEqual(["b/x"], [r["repo"] for r in catalog.without_copies(rows, same)])

    def test_overrides_win(self):
        rows = catalog.apply_overrides([{"repo": "A/x", "platform": "?"}, {"repo": "a/y", "platform": "PC"}],
                                       {"drop": [{"repo": "a/Y", "why": "a tool"}], "fix": [{"repo": "a/x", "platform": "DOS"}],
                                        "add": [{"repo": "https://gitlab.com/a/z"}]})
        self.assertEqual([("A/x", "DOS"), ("https://gitlab.com/a/z", "")], [(r["repo"], r["platform"]) for r in rows])


class Fetch(unittest.TestCase):
    def test_one_bad_repository_does_not_lose_its_batch(self):
        def answer(query):
            if '"bad"' in query:
                raise ValueError("no answer")
            return {}
        saved = []
        with mock.patch.object(catalog, "graphql", answer), \
                mock.patch.object(catalog, "save", lambda path, value: saved.extend(value)):
            with self.assertRaises(RuntimeError):
                catalog.fetch_repositories(["a/one", "a/two", "a/bad", "a/four"])
        self.assertEqual(["a/four", "a/one", "a/two"], sorted(saved))


class Table(unittest.TestCase):
    def test_table_is_well_formed(self):
        rows = catalog.load()
        names = [r["repo"].lower() for r in rows]
        self.assertGreater(len(rows), 1000)
        self.assertEqual(sorted(set(names)), names)
        for r in rows:
            self.assertEqual(catalog.FIELDS, list(r))
            self.assertIn(r["level"], ("stated", "signs", "listed"), r["repo"])
            self.assertIn(r["kind"], ("game", "tool", "other"), r["repo"])

    def test_find_hides_the_weakest_level_unless_asked(self):
        rows = [{"repo": "a/x", "level": "listed", "platform": "DOS", "compiler": "Watcom", "versions": "", "kind": "game",
                 "stars": "1"}]
        self.assertEqual([], catalog.select(rows, compiler="watcom"))
        self.assertEqual(rows, catalog.select(rows, compiler="watcom", where="dos", everything=True))


if __name__ == "__main__":
    unittest.main()
