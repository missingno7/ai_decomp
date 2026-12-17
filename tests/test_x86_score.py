"""Distance between two pieces of code. The ebp cases are from mdk_recon@f365f89:tools/test_forms.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from matchkit.x86 import score as X
except ImportError:                                                    # capstone is not installed
    X = None

MOVES = '8945f0 8945ec 8945e8 8945e4 8945e0 c3'                        # mov [ebp-10h],eax and so on
h = bytes.fromhex


@unittest.skipUnless(X, 'needs capstone')
class Ebp(unittest.TestCase):
    def grade(self, a, b):
        return X.grade(h(a), h(b))

    def test_equal(self):
        self.assertEqual(self.grade(MOVES, MOVES), (0, 0))
        self.assertEqual(X.score(h(MOVES), h(MOVES)), 0)

    def test_one_early_name_is_one_name(self):
        self.assertEqual(self.grade(MOVES, '8945ec 8945e8 8945e4 8945e0 8945f0 c3'), (0, 1))

    def test_two_names_in_one_home(self):
        self.assertEqual(self.grade('8945f0 8945ec c3', '8945f0 8945f0 c3')[0], X.MERGED)

    def test_register_is_not_right(self):
        self.assertIsNone(X.displaced(h('8b4810c3'), h('8b5810c3')))
        self.assertGreater(self.grade('8b4810c3', '8b5810c3')[0], 0)

    def test_one_exchanged_register_is_one_cause(self):
        self.assertEqual(self.grade('8b48108b48148b48188b481cc3', '8b58108b58148b58188b581cc3')[0], 2.75)

    def test_another_width_of_the_same_register_costs(self):
        self.assertEqual(self.grade('83f80c c3', '6683f80c c3'), (1, 0))      # cmp eax, 12 and cmp ax, 12

    def test_differences_point_at_the_instruction(self):
        self.assertEqual(X.differences(h(MOVES), h(MOVES)), {})
        got = X.differences(h('8945f0 83c005 c3'), h('8945f0 83c006 c3'))
        self.assertEqual(max(got, key=got.get), 3)
        self.assertEqual(set(X.differences(h('8945f0 90 c3'), h('8945f0 c3'))), {0, 3})    # missing: both sides of the gap

    def test_signature(self):
        for a, b, words in (('83c005 c3', '83c006 c3', {'immediate', 'as long', 'small', '-add', '+add', 'moved'}), ('90 c3', 'c3', {'-nop', 'shorter', 'small'}),
                            ('7c02 c3', '7e02 c3', {'jl>jle', '-jl', '+jle', 'as long', 'small'}), ('8b4810 c3', '8b5810 c3', {'register', 'allocation', 'as long', 'small'})):
            with self.subTest(a):
                self.assertEqual(X.signature(h(a), h(b)), words)

    def test_pointer_offset_is_no_home(self):
        cost, names = self.grade('8846fdc3', '8846fec3')
        self.assertEqual(names, 0)
        self.assertGreater(cost, 0)

    def test_homes_do_not_hide_an_inserted_instruction(self):
        self.assertEqual(self.grade(MOVES, '8945ec 8945e8 8945e4 8945e0 8945dc c3')[0], 0)
        self.assertEqual(self.grade(MOVES, '8945ec 8945e8 90 8945e4 8945e0 8945dc c3')[0], 6)

    def test_only_equal_code_scores_zero(self):
        for a, b, wrong in ((MOVES, MOVES, 1), ('89c3c3', '8bd8c3', 0), (MOVES, MOVES+'90', 0),
                            ('7402 9090 c3', '7401 9090 c3', 0)):      # the last one differs only in a branch distance
            for fit in ('grade', 'slots'):
                with self.subTest(b, fit=fit):
                    self.assertGreater(X.score(h(a), h(b), wrong, fit=fit), 0)


@unittest.skipUnless(X, 'needs capstone')
class Stall(unittest.TestCase):
    WANT = '8b4810 8945f0 31d2 c3'                                     # mov ecx,[eax+10h]; mov [ebp-10h],eax; xor edx,edx

    def verdict(self, *versions):
        return X.stall(h(self.WANT), [h(v) for v in versions]).split(':')[0]

    def test_levels(self):
        self.assertEqual(X.reached(h(self.WANT), h(self.WANT)), [3, 3, 3, 3])
        self.assertEqual(X.reached(h(self.WANT), h('8b5810 8945ec c3')), [1, 2, 0, 3])

    def test_verdicts(self):
        self.assertEqual(self.verdict('8b4810 8945f0 c3', '8945f0 8b4810 c3'), 'missing-alternative')
        self.assertEqual(self.verdict('8b5810 8945f0 31d2 c3', '8b5810 8945ec 31d2 c3'), 'allocation')
        self.assertEqual(self.verdict('8b5810 8945f0 31d2 c3', '8b4810 8945ec 31d2 c3'), 'coupled')

    def test_names_the_instruction(self):
        text = X.stall(h(self.WANT), [h('8b4810 8945ec c3')])
        self.assertIn('+0006 never    xor edx, edx', text)
        self.assertIn('home 0x10', text)
        self.assertNotIn('+0000', text)


@unittest.skipUnless(X, 'needs capstone')
class Esp(unittest.TestCase):
    def homes(self, code):
        return [(i.homes, i.operands) for i in X.decode(h(code), 'esp') if 'slot' in i.operands or 'arg' in i.operands]

    def test_pushes_do_not_move_a_home(self):
        # sub esp,8 / mov [esp+4],eax / push eax / mov [esp+8],eax / add esp,4 / mov [esp+4],eax
        got = self.homes('83ec08 89442404 50 89442408 83c404 89442404 83c408 c3')
        self.assertEqual([g[0] for g in got], [(4,), (4,), (4,)])

    def test_a_larger_frame_does_not_move_the_arguments(self):
        small = self.homes('83ec08 8b44240c 83c408 c3')
        large = self.homes('83ec10 8b442414 83c410 c3')
        self.assertEqual(small, large)
        self.assertEqual(small[0], ((), 'eax, dword ptr [arg4]'))

    def test_code_after_an_early_return(self):
        # sub esp,8 / test eax,eax / je L / add esp,8 / ret / L: mov [esp+4],eax / add esp,8 / ret
        got = self.homes('83ec08 85c0 7404 83c408 c3 89442404 83c408 c3')
        self.assertEqual(got[0][0], (4,))

    def test_a_branch_keeps_its_depth(self):
        # sub esp,8 / test eax,eax / push eax / je L / add esp,0ch / ret / L: mov [esp+8],eax / add esp,0ch / ret
        self.assertEqual(self.homes('83ec08 85c0 50 7404 83c40c c3 89442408 83c40c c3')[0][0], (4,))

    def test_unknown_frame(self):
        with self.assertRaises(ValueError):
            X.decode(b'\xc3', 'edi')


if __name__ == '__main__':
    unittest.main()
