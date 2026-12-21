import importlib.util
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("borland", ROOT / "tools/probes/borland.py")
borland = importlib.util.module_from_spec(spec)
spec.loader.exec_module(borland)

NAMES = "score lives x level_no player buffer ok timer zz Map".split()
# Read from the objects that the real compilers wrote for NAMES (2026-12-21).
SEEN = {
    "hash-tc20": "ok Map x zz score lives timer buffer player level_no",
    "hash-tcpp10": "score x Map player lives timer buffer zz level_no ok",
    "hash-bc20": "x score Map player lives timer buffer zz level_no ok",
    "reversed": "Map zz timer ok buffer player level_no x lives score",
    "declared": "score lives x level_no player buffer ok timer zz Map",
}


def record(kind, body):
    return bytes([kind]) + struct.pack("<H", len(body) + 1) + body + b"\0"


class BorlandOrderTest(unittest.TestCase):
    def test_each_model_gives_the_order_of_its_compiler_and_no_other(self):
        for model, seen in SEEN.items():
            right = {m for m, predict in borland.MODELS.items() if predict(NAMES) == seen.split()}
            self.assertEqual(right, {model})

    def test_every_release_names_a_known_model(self):
        self.assertEqual({m for m, _ in borland.EXPECTED.values()}, set(borland.MODELS))
        self.assertEqual({r for r, _ in borland.EXPECTED}, set(borland.RELEASES))

    def test_publics_keep_segment_and_offset(self):
        data = record(0x96, b"\0\x04_BSS\x05_DATA") + record(0x98, b"\x48\0\0\2\1\1") + record(0x98, b"\x48\0\0\3\1\1")
        data += record(0x90, b"\0\1\2_a\x04\0\0\2_b\0\0\0") + record(0x90, b"\0\2\2_c\x02\0\0")
        self.assertEqual(borland.publics(data), {"_a": ("_BSS", 4), "_b": ("_BSS", 0), "_c": ("_DATA", 2)})


if __name__ == "__main__":
    unittest.main()
