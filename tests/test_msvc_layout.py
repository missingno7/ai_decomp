"""The MSVC data-layout kit without a compiler: the name hash, its controls and the probe generator."""
import contextlib
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'/'probes'))
import msvc_layout as kit                                              # noqa: E402


class MsvcLayout(unittest.TestCase):
    def test_bucket_known_names(self):
        # the worked example of the kit (selftest prints each step)
        self.assertEqual(kit.bucket('g_hWnd'), 187)
        self.assertEqual(kit.bucket('g_hInst'), 79)

    def test_wrong_hash_is_a_different_order(self):
        # the control the kit relies on: a plausible but wrong hash must not give the same buckets
        def wrong(n):
            h = 0
            for c in n.encode():
                h = ((h >> 5) + 4 * h + c) & 0xFFFFFFFF
            return (h ^ (h >> 16)) & 0x3FF
        names = ['g_hWnd', 'g_hInst', 'g_weapons', 'g_nBitmaps']
        self.assertNotEqual([kit.bucket(n) for n in names], [wrong(n) for n in names])

    def test_controls_reject(self):
        obs = ['a', 'b', 'c']
        self.assertIs(kit.compare('x', kit.perturb(obs), obs, True)['matches'], False)
        self.assertEqual(kit.verdict([{'role': 'rule', 'matches': True}, {'role': 'control', 'matches': True}]),
                         'INCONCLUSIVE')

    def test_selftest_passes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(kit.cmd_selftest(None), 0)


if __name__ == '__main__':
    unittest.main()
