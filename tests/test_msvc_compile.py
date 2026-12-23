"""The batched Visual C++ compile. The second half needs a compiler: set MATCHKIT_MSVC to the root of Visual C++ 5.0 or 6.0."""
import hashlib
import os
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from matchkit.compile import msvc as V
    from matchkit.compile.source import definitions
    from matchkit.search import driver
    from matchkit.x86.code import Code
except ImportError:                                                    # capstone is not installed
    V = None

ROOT = Path(os.environ.get('MATCHKIT_MSVC', 'C:/tools/msvc5_sp3'))
EXE = ROOT/'VC/BIN/CL.EXE'
SOURCE = '''#include <string.h>
#define TWICE(x) ((x) + (x))
extern int g1, g2;
extern "C" int use(int);
struct Node { Node *next; int value; float weight; Node(); int Sum(int); int Inline() { return value; } };
static int count;
static int later(int);
CHECK_SIZE(Node, 12)
Node::Node() : next(0), value(1)
{
    weight = 1.5f;
}

int Node::Sum(int limit)
{
    int i, sum = 0;
    static int calls;

    calls++;
    for (i = 0; i < limit; i++)
        sum += use(i) * value;
    if (weight > 2.25)
        sum = TWICE(sum);
    return sum + (int)strlen("text }{") + count;
}

int pick(int a)
{
    switch (a) {
    case 0: return g1;
    case 1: return use(g2);
    case 2: return 7;
    case 3: return use(3);
    case 4: return g1 - g2;
    }
    return later(a);
}
int pick(char *s) { return use(*s); }

static int later(int a)
{
    count = a;
    return use(a) + 1;
}
'''.replace('CHECK_SIZE(Node, 12)\n', '#define CHECK_SIZE(a, b)\nCHECK_SIZE(Node, 12)\n')


@unittest.skipUnless(V, 'capstone is not installed')
class Text(unittest.TestCase):
    def test_definitions(self):
        found = definitions(SOURCE)
        self.assertEqual(list(found), ['Node::Node', 'Node::Sum', 'pick', 'pick#2', 'later'])
        a, b, e = found['Node::Node']
        self.assertEqual((SOURCE[a:a+12], SOURCE[b], SOURCE[e-1]), ('Node::Node()', '{', '}'))

    def test_headers(self):
        text = '''namespace N { extern "C" { void plain() { } }
            T &A<int>::operator[](int i) const { } bool A::operator()(int a) { } }
            int table[] = { 1, 2 }; struct S { int f() { return 1; } }; A::~A() throw() { }
            B::B(int a) : A(a), x(f(a)) { } enum { one };'''
        self.assertEqual(list(definitions(text)), ['plain', 'A<int>::operator[]', 'A::operator()', 'A::~A', 'B::B'])

    def test_plain_names(self):
        for symbol, name in (('?Load@CBindMgr@@QAEHPAD@Z', 'CBindMgr::Load'), ('??0Node@@QAE@XZ', 'Node::Node'), ('??1A@N@@UAE@XZ', 'N::A::~A'),
                             ('_main', 'main'), ('_Proc@16', 'Proc'), ('?f@@YAXXZ', 'f'), ('??_GNode@@QAEPAXI@Z', None)):
            self.assertEqual(V.plain(symbol), name)

    def test_names_of_imports_and_statics(self):
        self.assertEqual([V.imported(n) for n in ('__imp__Sleep@4', '__imp___stricmp', '__imp_?f@@YAXXZ')], ['Sleep', '_stricmp', '?f@@YAXXZ'])
        self.assertEqual(V.bound({'_n$S12': 5, '_m$S1': 1, '_m$S2': 2, '_g': 3}), {'_n$S': 5, '_g': 3})


    def test_a_score_belongs_to_the_whole_version(self):
        source = 'int first(int a) { return a; }\nint second(int a) { return a + 1; }\n'

        def problem():                                                 # second is exact only behind the changed first
            p = V.Functions.__new__(V.Functions)
            p.source, p.names, p.frame, p.fit, p.layout = source, ['first', 'second'], 'esp', 'grade', 'whole'
            p.places, p.target = definitions(source), {'second': Code(b'\x33\xc0\xc3')}
            p.batch = lambda texts, wanted=None: {i: {'first': Code(b'\xc3'), 'second': Code(b'\x33\xc0\xc3' if 'a + 0' in t else b'\x33\xc9\xc3')}
                                                  for i, t in enumerate(texts)}
            return p
        p = problem()
        start = p.start()
        right = start.replace('return a;', 'return a + 0;')
        self.assertEqual(problem().evaluate([right])[right].score, 0)
        self.assertNotEqual(p.evaluate([start])[start].score, 0)
        self.assertEqual(p.evaluate([right])[right].score, 0)


@unittest.skipUnless(V and EXE.exists(), 'needs Visual C++')
class Compiled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pins = tuple((str(EXE.parent/n), hashlib.sha256((EXE.parent/n).read_bytes()).hexdigest()) for n in ('CL.EXE', 'C1XX.DLL', 'C2.EXE'))
        cls.cc = [V.Compiler(str(EXE), pins, ('/W3', o), 'game.cpp', system=(str(ROOT/'VC/INCLUDE'),), path=(str(ROOT/'SHAREDIDE/BIN'),))
                  for o in ('/O2', '/O1')]

    def problem(self, name='Node::Sum', source=SOURCE, **more):
        t = V.compiled_target(self.cc[0], SOURCE, [name])
        return V.Functions(self.cc[0], source, [name], t, **more)

    def test_every_function_agrees_with_itself(self):
        for name in ('Node::Node', 'Node::Sum', 'later'):
            p = self.problem(name)
            self.assertEqual(p.layout, 'expanded')
            self.assertEqual(p.evaluate([p.start()])[p.start()].score, 0, name)

    def test_a_compiler_can_ask_for_whole_files(self):
        import dataclasses
        cc = dataclasses.replace(self.cc[0], layouts=('whole',))
        t = V.compiled_target(cc, SOURCE, ['Node::Sum'])
        p = V.Functions(cc, SOURCE, ['Node::Sum'], t)
        self.assertEqual(p.layout, 'whole')
        self.assertEqual(p.evaluate([p.start()])[p.start()].score, 0)
        with self.assertRaises(ValueError):
            V.Functions(dataclasses.replace(cc, layouts=('cut',)), SOURCE, ['Node::Sum'], t)

    def test_references(self):
        refs = [r for _, r in self.problem().target['Node::Sum'].refs]
        self.assertIn(('symbol', '_use', 0), refs)
        self.assertIn(('constant', b'text }{\0'), refs)
        self.assertIn(('constant', struct.pack('<d', 2.25)), refs)
        self.assertTrue(any(r[0] == 'symbol' and 'calls' in r[1] and r[1].endswith('$S') for r in refs))    # without its number

    def test_a_switch_table_belongs_to_the_function(self):
        o = V.Object(self.cc[0]([SOURCE], real=True)[0][0])
        code = o.code('?pick@@YAHH@Z')
        self.assertGreaterEqual(sum(r[0] == 'inside' for _, r in code.refs), 6)
        self.assertEqual(max(k for k, _ in code.refs)+4, len(code.data))

    def test_overloads_need_a_symbol(self):
        with self.assertRaisesRegex(ValueError, 'say which'):
            self.problem('pick')

    def test_versions(self):
        p = self.problem()
        good = p.start().replace('i < limit', 'limit > i')
        bad = p.start().replace('* value', '+ value')
        broken = p.start().replace('sum = 0', 'sum = nothing')
        unset = p.start().replace('sum = 0', 'sum')
        got = p.evaluate([good, bad, broken, unset])
        self.assertEqual(set(got), {good, bad})
        self.assertIn("'nothing' : undeclared identifier", p.refusal(broken))
        self.assertEqual(p.refusal(unset), 'reads a local before it is set: sum')
        self.assertEqual(p.refusal(good), 'compiles alone')
        self.assertEqual(got[good].score, 0)
        self.assertGreater(got[bad].score, 0)
        self.assertIsNone(p.confirm(good))
        self.assertIn('differs', p.confirm(bad))

    def test_another_constant_is_not_exact(self):
        p = self.problem()
        bad = p.start().replace('2.25', '2.5')
        self.assertGreater(p.evaluate([bad])[bad].score, 0)
        self.assertIsNotNone(p.confirm(bad))

    def test_macros_in_a_version(self):
        p = self.problem()
        t = p.start().replace('TWICE(sum)', 'sum * 2')
        self.assertEqual([r.score for r in p.evaluate([t, p.start()]).values()], [0, 0])

    def test_a_version_that_swallows_the_next(self):
        p = self.problem()
        got = p.evaluate([p.start(), p.start().replace('return', 'TWICE( return')])
        self.assertEqual([r.score for r in got.values()], [0])

    def test_neighbours_are_protected(self):
        p = self.problem()
        t = '@@ Node::Sum\nint changed(int a) { return a; }\n#define use changed\n'+p.source[p.places['Node::Sum'][0]:p.places['Node::Sum'][2]]+'\n'
        self.assertIsNotNone(p.confirm(t))
        macro = p.start().rstrip()+'\n#undef TWICE\n#define later(a) use(a)\n'
        self.assertIsNotNone(p.confirm(macro))

    def test_the_other_image(self):
        other = V.Build(self.cc[1], V.compiled_target(self.cc[1], SOURCE, ['Node::Sum']), {})
        p = self.problem(also=(other,))
        self.assertIsNone(p.confirm(p.start()))
        wrong = {'Node::Sum': Code(other.target['Node::Sum'].data[:-1]+b'\x90\xc3', other.target['Node::Sum'].refs)}
        self.assertIn('other image', self.problem(also=(V.Build(self.cc[1], wrong, {}),)).confirm(p.start()))

    def test_unbound_symbols_are_reported(self):
        target = V.compiled_target(self.cc[0], SOURCE, ['later'])
        places = {'_use': 0x1000, '_count': 0x2000, '?later@@YAHH@Z': 0x3000}
        data = {'later': Code(target['later'].data, tuple((k, ('at', 0x1000 if 'use' in v[1] else 0x2000)) for k, v in target['later'].refs))}
        symbol = next(v[1] for _, v in target['later'].refs if 'count' in v[1])
        p = V.Functions(self.cc[0], SOURCE, ['later'], data, places=places | {symbol: 0x2000})
        self.assertIsNone(p.confirm(p.start()))
        p = V.Functions(self.cc[0], SOURCE, ['later'], data, places={'_use': 0x1000})
        self.assertEqual(p.evaluate([p.start()])[p.start()].score, 0)
        self.assertIn('no name', p.confirm(p.start()))
        p = V.Functions(self.cc[0], SOURCE, ['later'], data, places=places | {symbol: 0x2004})
        self.assertGreater(p.evaluate([p.start()])[p.start()].score, 0)

    def test_search(self):
        changed = SOURCE.replace('sum += use(i) * value;', 'sum = sum - use(i) + value;').replace('weight > 2.25', 'weight < 3')
        p = self.problem(source=changed)
        template = p.start().replace('sum = sum - use(i) + value;', 'sum += use(i) [[-~~+~~*~~^]] value;').replace('weight < 3', 'weight [[<~~>~~>=]] [[3~~2.25~~2.5]]')
        r = driver.run(V.Functions, (self.cc[0], changed, ['Node::Sum'], p.target), template, jobs=1)
        self.assertEqual(len(r.exact), 1, r)
        self.assertIn('> 2.25', r.exact[0][0])

    def test_pins(self):
        with self.assertRaises(ValueError):
            V.Compiler(str(EXE), ((str(EXE), '0'*64),), (), 'a.cpp').check()
        with self.assertRaises(ValueError):
            V.Compiler(str(EXE), (), (), 'a.cpp').check()


if __name__ == '__main__':
    unittest.main()
