import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/matching-decompilation/scripts/omf_controls.py"
spec = importlib.util.spec_from_file_location("omf_controls", SCRIPT)
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)


def fixture_runs(raw, allow_omitted=False):
    """Independent check of the tiny fixture subset, not a general OMF parser."""
    cells = {}
    pos = 0
    size = None
    while pos < len(raw):
        kind = raw[pos]
        end = pos + 3 + int.from_bytes(raw[pos + 1:pos + 3], "little")
        if end > len(raw):
            return None
        if sum(raw[pos:end]) % 256 and (raw[end - 1] or not allow_omitted):
            return None
        body = raw[pos + 3:end - 1]
        if kind == 0x98:
            size = int.from_bytes(body[1:3], "little")
        elif kind == 0xA0:
            offset = int.from_bytes(body[1:3], "little")
            for index, value in enumerate(body[3:], offset):
                if index >= size or index in cells:
                    return None
                cells[index] = value
        pos = end
    runs = []
    for i in sorted(cells):
        if i - 1 not in cells:
            runs.append((i, bytearray()))
        runs[-1][1].append(cells[i])
    return runs


class ControlsTests(unittest.TestCase):
    def test_both_policies_with_independent_decoder(self):
        for omitted in (False, True):
            with self.subTest(omitted=omitted):
                failures = controls.check_reader(lambda b: fixture_runs(b, omitted),
                                                  allow_omitted=omitted)
                self.assertEqual(failures, [])

    def test_intentionally_wrong_adapter_exposes_lost_coverage(self):
        def loses_holes(raw):
            result = fixture_runs(raw)
            if result and len(result) > 1:
                return [(0, b"A\0\0B")]
            return result
        failures = controls.check_reader(loses_holes)
        self.assertEqual(len(failures), 1)
        self.assertTrue(failures[0].startswith("hole:"))

    def test_omission_changes_only_one_verdict(self):
        failures = controls.check_reader(lambda b: fixture_runs(b, True))
        self.assertEqual(len(failures), 1)
        self.assertTrue(failures[0].startswith("omitted:"))

    def test_crashes_are_not_format_rejections(self):
        def broken(raw):
            raise IndexError("unexpected failure")
        with self.assertRaises(IndexError):
            controls.check_reader(broken)
