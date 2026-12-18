"""The whole process on a small file: an inlined helper that is right alone and wrong in its caller. Needs a Watcom compiler."""
import hashlib
import os
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from matchkit.compile import watcom as W
    from matchkit.solve import check, family, solve
    from matchkit.search import driver
except ImportError:                                                    # capstone is not installed
    W = None

EXE = os.environ.get('MATCHKIT_WCC386', 'C:/tools/watcom-9.5b/BINNT/WCC386.EXE')
HEAD = 'extern int g1, g2; extern short tab[]; extern int use(int); extern void put(int, int);\n'
HELPER = '''void place(int a, short k)
{
    int n;
    n = tab[k];
    g1 = a + n;
    g2 = k;
    put(a, n);
}
'''
CALLERS = '''void one(int x)
{
    int i;
    for (i = 0; i < 5; i++) place(x + i, (short)(i + 1));
    use(g1);
}
void two(int x, int y)
{
    if (x > y) place(x, 3); else place(y, 4);
    use(x - y);
}
int apart(int x)
{
    return use(x) + 1;
}
'''


@unittest.skipUnless(W and Path(EXE).is_file(), 'needs a Watcom compiler, see MATCHKIT_WCC386')
class Process(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cc = W.Compiler(EXE, hashlib.sha256(Path(EXE).read_bytes()).hexdigest(), ('-4r', '-s', '-otexan', '-oe=3000'), 't.c')
        cls.right = HEAD+HELPER+CALLERS

    def target(self, name):
        return W.compiled_target(self.cc, self.right, [name])[name]

    def test_family(self):
        self.assertEqual(family(self.cc, self.right, 'one'), (['place'], ['two']))
        self.assertEqual(family(self.cc, self.right, 'apart'), ([], []))

    def test_another_program_is_said_before_the_search(self):
        for old, new, said in (('', '', ''), ('a + n;', 'n + a;', ''), ('tab[k]', 'tab[k + 2]', ''), ('g2 = k;', 'g1 = k;', 'g2'), ('put(a, n)', 'use(a)', 'put_ 1:0'),
                               ('g2 = k;', 'g2 = 300;', '300 0:1')):
            with self.subTest(new):
                self.assertIn(said, (got := check(self.cc, self.right.replace(old, new) if old else self.right, 'place', self.target)))
                self.assertTrue(said or not got, got)

    def test_each_kept_best_has_facts_and_a_faithful_choice(self):
        source = 'extern void other(int, int);\n'+self.right
        _, b, e = W.functions(source)['place']
        wrong = source[b:e].replace('put(a, n)', 'other(a, n)')
        faithful = source[b:e].replace('tab[k]', 'tab[k + 2]')
        template = '[['+wrong+'~~'+faithful+']]'
        args = (self.cc, source, ['place'], {'place': self.target('place')})
        r = driver.run(W.Functions, args, template, minutes=.1, jobs=1)
        self.assertEqual(len(r.best_facts), len(r.best))
        self.assertTrue(r.best_facts[0], r.best_facts)
        self.assertEqual(r.best[0][0].bytes, 0)                         # a wrong call can beat a faithful body
        self.assertIn('other(a, n)', r.best[0][2])
        self.assertIsNotNone(r.faithful, r.best_facts)
        self.assertEqual(r.best_facts[r.best.index(r.faithful)], '')
        self.assertEqual(r.faithful[2], faithful)
        self.assertIn('another program', str(r))
        self.assertIn('no told() differences', str(r))

    def test_nonreproducing_batch_searches_in_place(self):
        source = ('extern int use(int);\n#pragma aux f parm [esi] value [edi]\n'
                  'int f(int x) { return use(x)+1; }\n')
        cc = replace(self.cc, flags=('-zq', '-oaxt', '-s', '-5r', '-fpc'))
        target = W.compiled_target(cc, source, ['f'])
        p = W.Functions(cc, source, ['f'], target)
        self.assertEqual((p.layout, p.step), ('single', 1))
        self.assertIn('differ from the normal build', p.calibration)
        good = p.start()
        bad = good.replace('+1', '+2')
        got = p.evaluate([good, bad, '{ invalid syntax; }'])
        self.assertEqual(set(got), {good, bad})
        self.assertEqual(got[good].score, 0)
        self.assertGreater(got[bad].score, 0)
        r = solve(cc, source, 'f', target.get, minutes=.05, jobs=1, report=lambda _: None)
        self.assertTrue(r.exact, str(r))
        self.assertEqual(len(r.best_facts), len(r.best))
        self.assertIsNotNone(r.faithful)

    def test_parts_are_compiled_once(self):
        """A version that changes one caller costs one caller, and a helper that has to stay exact is checked first"""
        names = ['place', 'one', 'two']
        want = {n: self.target(n) for n in names}
        p = W.Functions(self.cc, self.right, names, want, hold=('place',))
        self.assertEqual(p.links(), {'place': ('place',), 'one': ('one', 'place'), 'two': ('place', 'two')})
        text = p.start()
        self.assertEqual(dict(p.evaluate([text])[text].parts), {'place': 0, 'one': 0, 'two': 0})
        before = p.cost
        other = text.replace('use(x - y)', 'use(y - x)')
        got = p.evaluate([other, text])
        self.assertEqual(p.cost-before, len(W.sections(other, names)['two']))
        self.assertEqual([n for n, s in got[other].parts if s], ['two'])
        broken = text.replace('g2 = k;', 'g2 = a;')
        before = p.cost
        self.assertNotIn(broken, p.evaluate([broken]))
        self.assertEqual(p.cost-before, len(W.sections(broken, names)['place']))
        self.assertIn('place', p.refusal(broken))

    def test_the_call_is_to_blame_for_its_helper(self):
        names = ['place', 'one']
        source = self.right.replace('    g1 = a + n;\n    g2 = k;\n', '    g2 = k;\n    g1 = a + n;\n')
        p = W.Functions(self.cc, source, names, {n: self.target(n) for n in names})
        blame, lines = p.blame(p.start()), p.start().split('\n')
        worst = max((i for i in blame if 'i++' in lines[i]), key=blame.get, default=None)
        self.assertIsNotNone(worst, blame)
        self.assertTrue(all(blame.get(i) for i, x in enumerate(lines) if 'g2 = k' in x))
        right = W.Functions(self.cc, self.right, names, {n: self.target(n) for n in names})
        self.assertEqual(right.blame(right.start()), {})

    def test_a_wrong_helper_is_found_from_its_caller(self):
        wrong = self.right.replace('    g1 = a + n;\n    g2 = k;\n', '    g2 = k;\n    g1 = n + a;\n')
        r = solve(self.cc, wrong, 'one', self.target, minutes=2, jobs=1, report=lambda x: None)
        self.assertTrue(r.exact, str(r))
        self.assertIn('@@ place', r.exact[0][0])
        self.assertNotIn('@@ two', r.exact[0][0])                      # it is wrong now too, so it is no evidence and may change


if __name__ == '__main__':
    unittest.main()
