import importlib.util
import json
from pathlib import Path
import unittest

SCRIPT = (Path(__file__).resolve().parents[1] /
          "skills/matching-decompilation/scripts/search_collisions.py")
spec = importlib.util.spec_from_file_location("search_collisions", SCRIPT)
search = importlib.util.module_from_spec(spec)
spec.loader.exec_module(search)


class SearchCollisionsTest(unittest.TestCase):
    def row(self, losses, env="A", **other):
        return json.dumps(dict(env=env, target="same", state="ok",
                               result=dict(losses=losses, **other)))

    def test_equal_target_hides_regression_in_exact_peer(self):
        rows = [self.row(["p", "q"]), '{"state":"compile_error"}',
                self.row([], env="B"), self.row([]), self.row(["p", "q"])]
        report = search.audit(rows, ["env", "target"], ["result.losses"], ("state", "ok"))
        self.assertEqual(report, {"selected": 4, "excluded": 1, "groups": 2,
                                  "conflicts": [{"example_lines": [1, 4],
                                                 "different": ["result.losses"]}]})

    def test_same_loss_count_different_identity_and_binding_order(self):
        rows = [self.row(["p"], calls=[1, 2], data={"a": 1, "b": 2}, exact=True),
                self.row(["q"], calls=[2, 1], data={"b": 2, "a": 1}, exact=1)]
        fields = ["result.losses", "result.calls", "result.exact", "result.data"]
        report = search.audit(rows, ["env", "target"], fields)
        self.assertEqual(report["conflicts"][0]["different"], fields[:3])

    def test_missing_data_never_means_an_empty_loss_list(self):
        for bad in ["{}", "invalid", self.row(None)]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "line 2"):
                search.audit([self.row([]), bad], ["target"], ["result.losses"])
        with self.assertRaisesRegex(ValueError, "no records"):
            search.audit([self.row([])], ["target"], ["result.losses"], ("state", "absent"))
