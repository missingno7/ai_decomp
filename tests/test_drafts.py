"""The comparison of starts for a reasoning model, without a compiler: what a worker may see, count and read."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'tools'/'probes'))
try:
    import drafts
    from matchkit.compile.watcom import Code
except ImportError:                                                    # capstone is not installed
    drafts = None

FILE = '''int before(int a) { return a + 1; }

int wanted(int a)
{
    int secret_name = a * 3;
    return secret_name;
}

int after(int a) { return a - 1; }
'''


@unittest.skipUnless(drafts, 'needs capstone')
class Drafts(unittest.TestCase):
    def test_the_tree_of_a_worker_has_no_body_of_its_function(self):
        text = drafts.emptied(FILE, 'wanted')
        self.assertNotIn('secret_name', text)
        self.assertIn('int wanted(int a)\n{\n}', text)
        self.assertIn('return a + 1;', text)                           # the neighbours stay, they are the context
        self.assertIn('return a - 1;', text)

    def test_only_scored_tries_count_and_an_exact_one_ends_them(self):
        ok, no = dict(compiled=True, exact=False), dict(compiled=False, exact=False)
        self.assertEqual(drafts.left([], 3), 3)
        self.assertEqual(drafts.left([ok, no, no, ok], 3), 1)
        self.assertEqual(drafts.left([ok, ok, ok], 3), 0)
        self.assertEqual(drafts.left([dict(compiled=True, exact=True)], 3), 0)
        self.assertEqual(drafts.left([no, no, no], 3), 0)              # texts that never compile end too

    def test_a_path_outside_the_folders_of_a_worker_is_named(self):
        allowed = ['D:/out/w/ab12', 'D:/out/cases/cd34/tree']
        self.assertEqual(drafts.outside(r'Get-Content D:\out\w\ab12\body.c; rg x D:/out/cases/cd34/tree/src', allowed), [])
        self.assertEqual(drafts.outside(r'Get-Content D:\out\cases\cd34\target.pkl', allowed), [r'D:\out\cases\cd34\target.pkl'])
        self.assertEqual(drafts.outside('type D:/Prog/game_recon/src/a.c', allowed), ['D:/Prog/game_recon/src/a.c'])
        self.assertEqual(drafts.outside('switch (x) { default:\\n break; }', allowed), [])   # C text in a command is no path

    def test_the_instructions_a_draft_has_right(self):
        want = Code(bytes.fromhex('31c0' '89d8' '40' 'c3'), (), ())     # xor eax,eax; mov eax,ebx; inc eax; ret
        same, n = drafts.right(want, want, 'ebp')
        self.assertEqual((same, n), ({0, 1, 2, 3}, 4))
        other = Code(bytes.fromhex('31c0' '89c8' '40' 'c3'), (), ())    # mov eax,ecx: the same instruction with another register
        self.assertEqual(drafts.right(want, other, 'ebp')[0], {0, 2, 3})
        short = Code(bytes.fromhex('31c0' 'c3'), (), ())
        self.assertEqual(drafts.right(want, short, 'ebp')[0], {0, 3})

    def test_stretches_of_another_draft_are_put_in_with_the_names_of_this_one(self):
        base = '{\n    int n;\n    n = first();\n    use(n);\n    last();\n}'
        donor = '{\n    int count;\n    count = first() + 1;\n    use(count);\n    finish();\n}'
        texts, stretches = drafts.options(base, donor, {})
        self.assertEqual(stretches, 2)
        self.assertEqual(len(texts), 3)                                # each stretch alone and both
        self.assertIn('{\n    int n;\n    n = first() + 1;\n    use(n);\n    last();\n}', texts)
        self.assertIn('{\n    int n;\n    n = first();\n    use(n);\n    finish();\n}', texts)


if __name__ == '__main__':
    unittest.main()
