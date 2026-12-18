"""The batched Watcom compile. The second half needs a compiler: set MATCHKIT_WCC386 to a 9.5 or 10.x WCC386.EXE."""
import hashlib
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from matchkit.compile import watcom as W
    from matchkit.x86 import code as C
    from matchkit.search import driver
except ImportError:                                                    # capstone is not installed
    W = None

EXE = os.environ.get('MATCHKIT_WCC386', 'C:/tools/watcom-9.5b/BINNT/WCC386.EXE')
SOURCE = '''#include <stdlib.h>
extern int g1, g2, use(int), many(int, int, int);
extern char *msg(char *);
static int count;
#define TWICE(x) \\
    ((x) + (x))

int helper(int a)
{
    return a * 3 + g1;
}

old(a, b)
int a;
long b;
{
    return a - b;
}

int target(int a, int b)
{
    int i, sum, last;
    char *s = "}{ ; not code";

    sum = 0;
    for (i = 0; i < a; i++) {
        last = use(i + b);
        sum += last * g2;
    }
    if (sum > 10)
        msg(s);
    count += sum;
    return many(sum, last, b) + helper(sum);
}

int neighbour(int x)
{
    /* } */
    return TWICE(use(x)) + target(x, 1);
}
'''
BODY = '''{
<<
    int i, last, sum;
>>
    char *s = "}{ ; not code";

    [[sum = 0;~~sum = 1;]]
    for (i = 0; i < a; i++) {
        last = use([[b + i~~i + b~~i - b]]);
        sum += [[last * g1~~last * g2~~g2 + last]];
    }
    if ([[sum > 10~~sum >= 10~~sum > 11]])
        msg([[s~~"other"]]);
    count += sum;
    return many([[last, sum~~sum, last]], b) + helper(sum);
}'''


@unittest.skipUnless(W, 'needs capstone')
class Text(unittest.TestCase):
    def test_finds_definitions(self):
        found = W.functions(SOURCE)
        self.assertEqual(list(found), ['helper', 'old', 'target', 'neighbour'])
        for name, (a, b, e) in found.items():
            self.assertTrue(SOURCE[a:].startswith('old(' if name == 'old' else 'int '+name))
            self.assertEqual((SOURCE[b], SOURCE[e-1], SOURCE[e]), ('{', '}', '\n'))

    def test_no_definition(self):
        self.assertEqual(W.functions('struct a { int f(int); };\nint t[] = { 1, 2 };\nenum e { A };\nint f(int);\n'), {})

    def test_blank_keeps_places(self):
        t = W.blank(SOURCE)
        self.assertEqual((len(t), t.count('\n')), (len(SOURCE), SOURCE.count('\n')))
        self.assertNotIn('not code', t)

    def test_sections(self):
        self.assertEqual(W.sections('{ }', ['f']), {'f': '{ }'})
        self.assertEqual(W.sections('@@ g\n{ 1 }\n@@ f\n{ 2 }\n', ['f', 'g']), {'g': '{ 1 }\n', 'f': '{ 2 }\n'})
        for text, names in (('{ }', ['f', 'g']), ('@@ f\n{ }', ['f', 'g']), ('x\n@@ f\n{ }', ['f']), ('@@ f\n{ }\n@@ f\n{ }', ['f'])):
            with self.subTest(text), self.assertRaises(ValueError):
                W.sections(text, names)

    def test_filler(self):
        for code, filler in (('90', True), ('8bc0', True), ('8d4000', True), ('8d8000000000', True), ('0000', True),
                             ('8bc1', False), ('8d4001', False), ('c3', False), ('40', False)):
            with self.subTest(code):
                self.assertEqual(C.is_filler(bytes.fromhex(code)), filler)
        self.assertEqual(C.trim(b'\xc3\x8b\xc0', 1), b'\xc3')
        self.assertEqual(C.trim(b'\xc3\x8b\xc1', 1), b'\xc3\x8b\xc1')

    def test_constants_by_use(self):
        data = b'Jump\0Begin\0'+bytes.fromhex('0000803f')+b'\0\0\0\0'
        self.assertEqual(C.literal(b'\x00\xb8', data, 0), b'Jump\0')                  # mov eax, offset
        self.assertEqual(C.literal(b'\xd8\x0d', data, 11), bytes.fromhex('0000803f'))  # fmul dword ptr
        self.assertEqual(C.literal(b'\xdc\x0d', data, 11), bytes.fromhex('0000803f00000000'))
        self.assertIsNone(C.literal(b'\xdc\x0d', data, 14))                            # runs out of the segment
        self.assertIsNone(C.literal(b'\x00\xa1', data, 11))                            # an integer load of unknown data
        self.assertEqual(C.literal(b'\x00\x68', data, 4), b'\0')                      # push offset ""


@unittest.skipUnless(W and Path(EXE).is_file(), 'needs a Watcom compiler, see MATCHKIT_WCC386')
class Compiled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cc = W.Compiler(EXE, hashlib.sha256(Path(EXE).read_bytes()).hexdigest(), ('-4r', '-s', '-otexan'), 't.c')
        cls.p = cls.problem('target')
        cls.right = cls.body('target')

    @classmethod
    def body(cls, name, source=SOURCE):
        _, b, e = W.functions(source)[name]
        return source[b:e]

    @classmethod
    def problem(cls, *names, source=SOURCE, **k):
        return W.Functions(cls.cc, source, names, W.compiled_target(cls.cc, SOURCE, names), **k)

    def score(self, text, p=None):
        got = (p or self.p).evaluate([text])
        return got[text].score if text in got else None

    def test_the_source_itself(self):
        self.assertEqual(self.score(self.right), 0)
        self.assertIsNone(self.p.confirm(self.right))

    def test_wrong_versions_never_score_zero(self):
        for old, new in (('g2', 'g1'), ('sum = 0', 'sum = 1'), ('not code', 'was code'), ('sum > 10', 'sum > 11'), ('helper(', 'use('),
                         ('i + b', 'i - b'), ('many(sum, last', 'many(last, sum'), ('count += sum', 'g1 += sum')):
            with self.subTest(new):
                text = self.right.replace(old, new)
                self.assertNotEqual(text, self.right)
                self.assertIsNotNone(self.score(text), 'refused or not compiled, so the case shows nothing')
                self.assertGreater(self.score(text), 0)
                self.assertIsNotNone(self.p.confirm(text))

    def test_unset_locals_are_refused(self):
        self.assertIsNone(self.score(self.right.replace('    sum = 0;\n', '')))
        self.assertEqual(self.p.refusal(self.right.replace('    sum = 0;\n', '')), 'reads a local before it is set')
        self.assertIn('E1011', self.p.refusal(self.right.replace('count +=', 'missing +=')))

    def test_one_bad_version_does_not_take_the_others_along(self):
        bad = [self.right.replace('use(', 'use(('), self.right.replace('count +=', 'missing +=')]
        got = self.p.evaluate([bad[0], self.right, bad[1], self.right.replace('10', '12')])
        self.assertEqual(sorted(r.score > 0 for r in got.values()), [False, True])

    def test_an_error_costs_one_more_run(self):
        p, runs = self.problem('target'), []
        real = p._object
        p._object = lambda text: runs.append(1) or real(text)
        texts = [self.right.replace('10', str(n)) for n in range(40)]
        texts[7] = texts[7].replace('use(', 'use((')
        self.assertEqual((len(p.batch(texts)), len(runs)), (39, 2))
        self.assertEqual(p.most, 120)

    def test_errors_with_the_name_of_the_wrong_file_cost_few_runs(self):
        """Watcom names the main file for E1071. Halving the batch took 2 log n runs for every bad version"""
        source = SOURCE.replace('int neighbour', 'extern int f(int, int);\nint neighbour', 1) if 'int neighbour' in SOURCE else SOURCE
        p, runs, real = self.problem('target', source=source), [], W.Functions._object
        texts = [self.right.replace('10', str(n)) for n in range(20, 60)]
        for k in (3, 17, 31):
            texts[k] = texts[k].replace('sum = 0;', 'sum = 0; undeclared(1); { extern void undeclared(char *, int); undeclared("", 1); }')

        def count(self_, text):
            runs.append(1)
            return real(self_, text)
        with mock.patch.object(W.Functions, '_object', count):
            got = p.batch(texts)
        self.assertEqual(sorted(set(range(40))-set(got)), [3, 17, 31])
        self.assertLessEqual(len(runs), 5)

    def test_a_version_that_hangs_the_compiler_counts_as_not_compiled(self):
        """Only that version is lost, and the limit follows the usual time"""
        p, limits, real = self.problem('target'), [], W.Compiler.__call__
        hang, good = self.right.replace('10', '77'), self.right.replace('10', '12')

        def call(cc, text, seconds=0):
            limits.append(seconds)
            if '77' in text:
                raise subprocess.TimeoutExpired('WCC386', seconds)
            return real(cc, text, seconds)
        with mock.patch.object(W.Compiler, '__call__', call):
            got = p.evaluate([self.right, hang, good])
            self.assertEqual(set(got), {self.right, good})
            self.assertIn('did not finish', p.refusal(hang))
        self.assertGreaterEqual(min(limits), 30)

    def test_too_many_copies_for_the_compiler(self):
        p = self.problem('target')
        real = p._object
        def small(text):
            p.log = ''
            return real(text) if text.count('code_seg("zv') <= 12 else None
        p._object = small
        self.assertEqual(len(p.batch([self.right.replace('10', str(n)) for n in range(40)])), 40)
        self.assertLessEqual(p.most, 12)

    def test_search_finds_the_known_source(self):
        target = W.compiled_target(self.cc, SOURCE, ['target'])
        start = SOURCE.replace('last * g2', 'last * g1').replace('sum > 10', 'sum >= 10')
        r = driver.run(W.Functions, (self.cc, start, ['target'], target), BODY, jobs=1, first=True, minutes=3)
        self.assertEqual(r.finished, 'first confirmed version', str(r))
        self.assertIn('last * g2', r.exact[0][0])
        self.assertGreater(r.curve[0][1], 0)

    def test_without_the_right_alternative_nothing_is_found(self):
        r = driver.run(W.Functions, (self.cc, SOURCE, ['target'], self.p.target), BODY.replace('~~last * g2~~g2 + last', ''), jobs=1, minutes=3)
        self.assertEqual((r.exact, r.finished), ([], 'every version in reach has been tried'))
        self.assertIn('target: ', r.stall)
        self.assertIn(r.stall, str(r))
        self.assertGreater(r.best[0][0].score, 0)

    def test_two_functions_at_once(self):
        source = SOURCE.replace('a * 3 + g1', 'a * 5 + g1')
        p = self.problem('helper', 'target', source=source)
        self.assertGreater(self.score(p.start(), p), 0)
        good = f'@@ helper\n{self.body("helper")}\n@@ target\n{self.right}\n'
        self.assertEqual(self.score(good, p), 0)
        self.assertIsNone(p.confirm(good))

    def test_confirm_sees_a_changed_neighbour(self):
        p = self.problem('helper')
        text = '/* */ int helper(int a)\n{\n    return a * 3 + g1;\n}\n#define many many2\n'
        self.assertEqual(self.score(text, p), 0)
        self.assertIn('target', p.confirm(text) or '')
        self.assertIsNone(self.problem('helper', free=['target', 'neighbour', 'old']).confirm(text))
        with self.assertRaises(ValueError):
            self.problem('helper', free=['tarket'])

    def test_a_target_that_knows_addresses(self):
        want, at = self.p.target['target'], {'g1': 0x1000, 'g2': 0x1010, 'helper': 0x200, 'use': 0x300}
        refs = tuple((k, ('at', at[v[1].strip('_')]+v[2]) if v[0] == 'symbol' and v[1].strip('_') in at else v) for k, v in want.refs)
        self.assertNotEqual(refs, want.refs)
        target = {'target': C.Code(want.data, refs)}
        for places, right in ((at, True), ({**at, 'g2': 0x1014}, False), ({}, False)):
            p = W.Functions(self.cc, SOURCE, ['target'], target, places=places)
            self.assertEqual((self.score(self.right, p) == 0, p.confirm(self.right) is None), (right, right))

    def test_a_helper_behind_its_caller(self):
        source = '''extern long late(long a, short b); extern int use(int);
int early(int a)
{
    return late(a, a) + use(a);
}
long late(long a,
          short b)
{
    return a * b;
}
'''
        target = W.compiled_target(self.cc, source, ['early', 'late'])
        p = W.Functions(self.cc, source, ['early', 'late'], target)
        self.assertEqual(p.evaluate([p.start()])[p.start()].score, 0)
        # Renaming the K&R definition conflicts with the generated prototype in a batch.
        # The normal translation unit compiles, so it can now be searched in place.
        p = W.Functions(self.cc, source.replace('long a,\n          short b)', 'a, b)\nlong a;\nshort b;'), ['early', 'late'], target)
        self.assertEqual(p.layout, 'single')
        self.assertIn(p.start(), p.evaluate([p.start()]))

    def test_what_may_follow_in_place(self):
        ends = W.Functions.ends
        for rest, refs, right in ((b'', (), True), (b'\x8b\xc0', (), True), (b'\x8d\x80'+bytes(4), (), True),
                                  (bytes(8), (1, 5), True), (b'\x90'+bytes(8)+b'\0', (2, 6), True),
                                  (b'\x40\xc3', (), False), (bytes(4)+b'\x40\xc3', (1,), False), (b'\xe8'+bytes(4)+b'\xc3', (2,), False)):
            with self.subTest(rest):
                self.assertEqual(ends(C.Code(b'\xc3'+rest, tuple((k, ('inside', 0)) for k in refs)), 1), right)

    def test_pinned_compiler(self):
        with self.assertRaises(ValueError):
            W.Compiler(EXE, '0'*64, (), 't.c').check()

    def test_the_name_of_the_file(self):
        source = SOURCE.replace('msg(s);', 'msg(__FILE__);')
        target = W.compiled_target(self.cc, source, ['target'])
        p = W.Functions(self.cc, source, ['target'], target)
        right = self.body('target', source)
        self.assertEqual((self.score(right, p), p.confirm(right)), (0, None))
        for other in ('"u.c"', '"zv00000.c.c"'):
            wrong = right.replace('__FILE__', other)
            self.assertGreater(self.score(wrong, p), 0)
            self.assertIsNotNone(p.confirm(wrong))

    def test_a_few_copies_may_differ_but_not_most(self):
        for every, right in ((5, True), (2, False), (1, False)):       # Watcom 11.0 compiles some copies differently
            class Unsteady(W.Functions):
                def copy(self, obj, i, name):
                    c = super().copy(obj, i, name)
                    return c if (i+1) % every else C.Code(c.data+b'\x40', c.refs, c.unknown)
            with self.subTest(every):
                if right:
                    self.assertEqual(Unsteady(self.cc, SOURCE, ['target'], self.p.target).steady, .8)
                else:
                    p = Unsteady(self.cc, SOURCE, ['target'], self.p.target)
                    self.assertEqual((p.layout, p.step), ('single', 1))
                    self.assertEqual(p.evaluate([p.start()])[p.start()].score, 0)
        self.assertEqual(self.p.steady, 1)

    def test_a_function_renamed_by_a_macro_is_refused_with_a_reason(self):
        with self.assertRaisesRegex(ValueError, 'no public'):
            W.compiled_target(self.cc, '#define helper other\n'+SOURCE, ['helper'])

    def test_shared_tail(self):
        """Watcom merges equal ends of neighbours. The copy gets the neighbour into its segment, and a jump to another place is wrong."""
        tail = '\n    g1 = a;\n    g2 = b;\n    use(a + b);\n    use(a - b);\n    many(a, b, g1);\n}\n'
        head = 'extern int g1, g2, use(int), many(int, int, int);\n'
        source = head+'void one(int a, int b)\n{\n    use(1);'+tail+'void two(int a, int b)\n{\n    use(2);\n    use(3);'+tail
        cc = W.Compiler(EXE, self.cc.sha256, ('-4r', '-s'), 't.c')
        want = {n: W.compiled_target(cc, source, [n])[n] for n in ('one', 'two')}
        outside = {n: [v for _, v in c.refs if v[0] == 'symbol' and v[1] == 'one_' and v[2]] for n, c in want.items()}
        self.assertEqual((len(outside['one']), len(outside['two'])), (0, 1), want)
        p = W.Functions(cc, source, ['two'], {'two': want['two']})
        right = self.body('two', source)
        self.assertEqual((self.score(right, p), p.confirm(right)), (0, None))
        for wrong in (right.replace('use(2)', 'use(5)'), right.replace('a - b', 'a * b'), right.replace('g1 = a;', 'g1 = b;')):
            self.assertGreater(self.score(wrong, p), 0)
            self.assertIsNotNone(p.confirm(wrong))
        moved = C.Code(want['two'].data, tuple((k, (v[0], v[1], v[2]+1) if v == outside['two'][0] else v) for k, v in want['two'].refs))
        self.assertGreater(self.score(right, W.Functions(cc, source, ['two'], {'two': moved})), 0)

    def test_filler_in_the_target_is_refused(self):
        code = self.p.target['target']
        with self.assertRaisesRegex(ValueError, 'filler'):
            W.Functions(self.cc, SOURCE, ['target'], {'target': W.Code(code.data+b'\x8b\xc0', code.refs)})


if __name__ == '__main__':
    unittest.main()
