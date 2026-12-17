"""Templates written from one body. The first version must be that body, and the other forms must be in reach."""
import random
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from matchkit.problem import Problem, Result                           # noqa: E402
from matchkit.search import auto, driver, population                   # noqa: E402
from matchkit.search.csyntax import Parser                             # noqa: E402
from matchkit.search.template import Template, statements              # noqa: E402

BODY = '''{
    short i, n; long total, *p;
    int a[4];
    total = 0; n = 0;
    for (i = 0; i < 10; i++) { total += a[i] * n; p[n] = i; n++; }
    i = 0;
    while (i < n) { f(i, total + 4); i++; }
    if (n > 5 || total) { g(); q = 1; h = 1; } else { k(); h = 1; }
    switch (n) { case 1: f(1); x = 2; break; case 2: g(); break; default: h2(); }
    if (n == 3) x = y + 4; else x = z;
    x = y ? 1 : 2;
    return total;
}'''
# what a programmer wrote -> what the search may start from. Each side has to be in reach of the other unless marked.
FORMS = {
    'bound': ('if (x > 5) f();', 'if (x >= 6) f();'),
    'side of a branch': ('if (x == 5) { f(); g(); } else { g(); h(); }', 'if (x != 5) { g(); h(); } else { f(); g(); }'),
    'if/else and ?:': ('if (x == 5) y = 1; else y = 2;', 'y = (x == 5) ? 1 : 2;'),
    'tail in both branches': ('if (x) { f(); } else { g(); } y = 1;', 'if (x) { f(); y = 1; } else { g(); y = 1; }'),
    'for and while': ('for (i = 0; i < n; i++) { f(i); }', 'i = 0; while (i < n) { f(i); i++; }'),
    'for and do': ('for (i = 0; i < n; i++) { f(i); }', 'i = 0; if (i < n) do { f(i); i++; } while (i < n);'),
    'two steps': ('for (i = 0; i < n; i++, p++) { f(p); }', 'i = 0; while (i < n) { f(p); i++; p++; }'),
    'linked list': ('for (p = list; p; p = p->next) { f(p); }', 'p = list; while (p) { f(p); p = p->next; }'),
    'two in one': ('x = y = 0;', 'x = 0; y = 0;'),
    'step inside': ('p[n++] = x;', 'p[n] = x; n++;'),
    'compound': ('x += y * 2;', 'x = x + y * 2;'),
    'compound and': ('x &= ~y;', 'x = x & ~y;'),
    'order of a sum': ('x = y + z;', 'x = z + y;'),
    'order of a comparison': ('if (x < y) f();', 'if (y > x) f();'),
    'across a call': ('x = 1; f(y);', 'f(y); x = 1;'),
    'order of assignments': ('x = 1; y = z; w = 3;', 'w = 3; x = 1; y = z;'),
    'cases': ('switch (x) { case 1: f(); break; case 2: g(); break; }', 'switch (x) { case 2: g(); break; case 1: f(); break; }'),
}


def flat(text):
    """Without layout, declarations, brackets, commas and the side on which ++ stands"""
    text = re.sub(r'(?m)^\s*(?:short|long|int|unsigned|char)\b[^;=()]*;', '', text.replace('; long', ';\nlong'))
    text = re.sub(r'(\w+)(\+\+|--)(?=[;,)])', r'\2\1', text)
    return re.sub(r'\s+|[{}()]', '', text).replace(',', ';')


def reach(body, want, full=False):
    """Is the wanted text one choice or one moved statement away from the body? Every pair of alternatives is not needed here."""
    T = Template(auto.template(body, full=full))
    zero = T.first()
    todo = [zero]+[{**zero, k: i} for k, n in T.size.items() for i in range(1, n)]
    for block in T.express(dict(zero))[2]:
        order = sorted(block, key=zero.get)
        for i in range(len(order)):
            for j in range(len(order)):
                q = order[:]
                q.insert(j, q.pop(i))
                todo.append({**zero, **{k: n for n, k in enumerate(q)}})
    return any(flat(T.express(dict(g))[0]) == flat(want) for g in todo)


class Auto(unittest.TestCase):
    def test_the_first_version_is_the_body(self):
        T = Template(auto.template(BODY))
        self.assertEqual(flat(T.express(T.first())[0]).replace('break;', ''), flat(BODY).replace('break;', ''))

    def test_each_form_reaches_the_other(self):
        for name, pair in FORMS.items():
            for a, b in (pair, pair[::-1]):
                with self.subTest(name, start=b):
                    self.assertTrue(reach('{ '+b+' }', '{ '+a+' }'))

    def test_a_form_that_is_not_offered_is_not_in_reach(self):
        self.assertFalse(reach('{ x = y + 1; }', '{ x = y + 2; }'))
        self.assertFalse(reach('{ if (!x) f(); }', '{ if (x == 0) f(); }'))

    def test_locals(self):
        T = Template(auto.template('{ short a; int b; a = x * 7 + y; b = a; if (z) { int c; c = g(); h(c, c); } f(b, a, x); }'))
        kinds = {re.match('[a-z]+', k)[0] for k in T.size}
        self.assertLessEqual({'type', 'scope', 'inline', 'value'}, kinds)
        texts = {re.sub(r'\s+', ' ', T.express({**T.first(), 'scope_c': i})[0]) for i in (0, 1)}
        self.assertTrue(any(re.search(r'\{ int c; c = g', t) for t in texts) and any(not re.search(r'\{ int c; c = g', t) for t in texts), texts)

    def test_types_of_a_project(self):
        text = auto.template('{ s16 a; byte b; a = f(); b = a; g(a, b); g(b, a); g(a, b); g(a, b); }', {'s16': 's16', 's32': 's32', 'byte': 'u8'})
        self.assertIn('s16~~s32', text)
        self.assertIn('byte~~s16', text)
        self.assertNotIn('short', text)

    def test_values_that_mention_each_other_end(self):
        auto.template('{ int a, b; a = b + x; b = a + y; f(a); }')

    def test_every_version_is_a_body(self):
        """Random versions parse, and every local they use is declared"""
        T, rng = Template(auto.template(BODY, full=True)), random.Random(3)
        for _ in range(300):
            text = T.express({k: rng.randrange(n) for k, n in T.size.items()}, rng)[0]
            tree = Parser(text).block()
            declared = {it.op[0] for n in tree.walk() if n.k == 'decl' for it in n.c}
            used = {n.op for n in tree.walk() if n.k == 'id'}
            self.assertFalse({u for u in used if re.fullmatch(r'value\d+|i_\d|i|n|total|p|a', u)}-declared, text)

    def test_refused(self):
        for bad in ('{\n#if A\n x = 1;\n#endif\n}', '{ x = a[[1]]; }', '{ f("a||b"); }'):
            with self.subTest(bad), self.assertRaises(ValueError):
                auto.template(bad)
        auto.template('{ if (f("a") || g("b")) h(\'[\'); }')


class Blocks(unittest.TestCase):
    def test_pieces_in_any_order_with_blocks_inside(self):
        T = Template('{\n<<:\nA\n<<;\n    a = 1;\n    b = 2;\n>>\n--\nB\n--\nC\n>>\n}')
        rng, seen = random.Random(1), set()
        for _ in range(200):
            seen.add(re.sub(r'\s+', '', T.express({}, rng)[0]))
        self.assertEqual(len(seen), 12)
        self.assertEqual(T.express(T.first())[0], '{\nA\n    a = 1;\n    b = 2;\nB\nC\n}')

    def test_stores_keep_their_order_when_they_have_to(self):
        rows = statements('    a[i] = 1;\n    p->x = a[i];\n    i = 2;\n    a = b = 0;\n    c = b;\n    if_le = a <= 3;\n')
        self.assertEqual([after for *_, after in rows], [set(), {0}, {0, 1}, {0, 1}, {3}, {3}])

    def test_far_and_static_declarations_keep_their_names(self):
        T = Template('{\n<<\n    void __far *a;\n    void __far *b;\n    static int c;\n    static int d;\n>>\n}')
        _, _, blocks = T.express(T.first())
        self.assertEqual([name for _, name in blocks[0]], ['a', 'b', 'c', 'd'])


class Coverage(unittest.TestCase):
    """tools/probes/coverage.py: what is written back and what is not"""
    def test_back(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('coverage_probe', ROOT/'tools'/'probes'/'coverage.py')
        probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(probe)
        body = '{ int i; x = y = 0; if (y > 5) { f(); g(); } else { g(); } if (!z) h(); for (i = 0; i < n; i++) { p[i] = 0; q[i] = 1; } }'
        found = probe.rewrites(body)
        self.assertIsNone(probe.identity(('f', body, {})))
        got = {k: probe.back((k, body, v[0], {}, False))[1] for k, v in found.items()}
        self.assertTrue(all(got[k] for k in ('x > 5 or x >= 6', 'which branch of if/else comes first', 'for loop', 'a = b = 0 in one statement')), got)
        self.assertFalse(got['!x'])


class Near(Problem):
    """Distance to one genome, so a hint and a start can be measured without a compiler"""
    def evaluate(self, texts):
        return {t: Result(sum(x != y for x, y in zip(t, 'b'*9+'a'*60)), t) for t in texts}

    def confirm(self, text):
        return None


class Hints(unittest.TestCase):
    TEXT = ' '.join(f'[[{"loop" if i < 9 else "order"}{i}=a~~b]]' for i in range(69)).replace(' ', '')

    def test_start(self):
        S = population.Search(Template(self.TEXT), 1, Template(self.TEXT).first())
        texts = [t for *_, t in S.ask(40)]
        self.assertEqual(texts[0], 'a'*69)
        self.assertLess(max(t.count('b') for t in texts), 45)
        self.assertGreater(len({t.count('b') for t in texts}), 3)

    def test_a_right_hint_needs_fewer_versions_than_a_wrong_one(self):
        def versions(likely):
            return sum(driver.run(Near, (), self.TEXT, jobs=1, seed=s, first=True, start=True, settings={'likely': likely, 'sweep': False}).versions for s in range(1, 5))
        none, right, wrong = versions(None), versions({'loop': 8}), versions({'order': 8})
        self.assertLess(right, none)
        self.assertLess(none, wrong)

    def test_zero_keeps_the_first_alternative(self):
        S = population.Search(Template(self.TEXT), 1, likely={'order': 0})
        for _ in range(5):
            rows = S.ask(30)
            self.assertTrue(all(t.endswith('a'*60) for *_, t in rows))
            S.tell([(i, g, 1.) for i, g, _ in rows])


if __name__ == '__main__':
    unittest.main()
