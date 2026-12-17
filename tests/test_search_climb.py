"""Climbing from a text, and the edits that no template holds. No compiler."""
import random
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from matchkit.problem import Problem, Result                           # noqa: E402
from matchkit.search import auto, driver, wild                         # noqa: E402

SOURCE = '''void fill(char *to, int n);
void other(void) { fill(buffer, 64000); last = 3; }
'''
RIGHT = '''{
    int i;
    if (a > 2) { one(a, b); }
    if (b) { two(b); }
    for (i = 0; i < 5; i++) put(i, (short)a);
    fill(buffer, 64000);
    last = 300;
}'''


def flat(text):
    return re.sub(r'\s+', '', text)


class Text(Problem):
    """The compiled code is the text without layout; the score counts its differing words."""
    step, right, missing = 20, RIGHT, {'call': ['fill'], 'global': ['last'], 'number': [300]}

    def evaluate(self, texts):
        out = {}
        for t in texts:
            a, b = (re.findall(r'\w+|[^\w\s]', auto_first(x)) for x in (self.right, t))
            out[t] = Result(distance(a, b), flat(auto_first(t)))
        return out

    def clues(self, text):
        return [(0, len(text), self.missing, '(int a, int b)', SOURCE)]

    def confirm(self, text):
        return None


def auto_first(text):
    from matchkit.search.template import Template
    T = Template(auto.template(text))
    return T.express(T.first(), random.Random(1))[0]


def distance(a, b):
    row = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j]+1, row[j-1]+1, last+(x != y))
    return row[-1]


def kinds(body, want, known=None, types=None):
    """The kinds of edit that turn the one text into the other"""
    return {k for k, parts in wild.edits(body, types, known) if flat(wild.put(body, parts)) == flat(want)}


class Edits(unittest.TestCase):
    def test_each_kind(self):
        for kind, old, new in (
                ('arguments', '{ f(a, b); }', '{ f(b, a); }'), ('name', '{ x = a; y = b; }', '{ x = a; y = a; }'), ('number', '{ f(2); g(9); }', '{ f(9); g(9); }'),
                ('operator', '{ x = a & 7; }', '{ x = (a % 8); }'), ('operator', '{ if (a == b) f(); }', '{ if (a != b) f(); }'), ('cast', '{ x = a + b; }', '{ x = (short)(a + b); }'),
                ('cast', '{ x = (int)a; }', '{ x = a; }'), ('else', '{ if (a) f(); else if (b) g(); }', '{ if (a) f(); if (b) g(); }'), ('else', '{ if (a) f(); if (b) g(); }', '{ if (a) f(); else if (b) g(); }'),
                ('move', '{ f(); x = 1; }', '{ x = 1; f(); }'), ('into', '{ x = 1; if (a) f(); }', '{ if (a) { x = 1; f(); } }'), ('out', '{ if (a) { f(); x = 1; } }', '{ if (a) { f(); } x = 1; }'),
                ('delete', '{ f(); g(); }', '{ f(); }'), ('delete', '{ if (a) f(); }', '{ f(); }'), ('nest', '{ if (a) if (b) f(); }', '{ if (a && b) f(); }'),
                ('embed', '{ x = a; f(x); }', '{ f((x = a)); }'), ('embed', '{ n++; f(n); }', '{ f((++n)); }'), ('step', '{ f(n++); }', '{ f(++n); }'), ('truth', '{ x = a == b; }', '{ x = ((a == b) ? 1 : 0); }'),
                ('value', '{ x = x + a; }', '{ x += a; }'), ('copy', '{ a->x = 5; f(a->x); }', '{ a->x = 5; f(5); }'), ('keep', '{ int k; k = 1; f(a->b); }', '{ int k; k = 1; k = a->b; f(k); }'),
                ('field', '{ f(a->b); g(a->c); }', '{ f(a->c); g(a->c); }'), ('exchange', '{ int a, b; f(a, b, a); }', '{ int a, b; f(b, a, b); }')):
            with self.subTest(kind=kind, old=old):
                self.assertIn(kind, kinds(old, new))

    def test_a_value_gets_a_name(self):
        texts = [flat(wild.put('{ f(a->b, 1); }', p)) for k, p in wild.edits('{ f(a->b, 1); }', {'s32': 's32'}) if k == 'own']
        self.assertIn('{s32zz15;zz15=a->b;f(zz15,1);}', texts)

    def test_what_the_original_mentions(self):
        known = wild.clues(SOURCE, {'call': ['fill', 'gone'], 'global': ['last'], 'number': [300]}, '(int a)')
        self.assertEqual(known.calls['other'], 0)
        self.assertIn('model', kinds('{ f(a); }', '{ f(a); fill(buffer, 64000); }', known))       # as another function of the file calls it
        self.assertIn('model', kinds('{ f(a); }', '{ gone(); f(a); }', known))                    # nobody calls it: without arguments
        self.assertIn('number', kinds('{ f(7); }', '{ f(300); }', known))
        self.assertIn('name', kinds('{ f(a); }', '{ f(last); }', known))
        found = wild.order(wild.edits('{ f(7); g(a, b); x = y; }', None, known), known, random.Random(1))
        self.assertTrue(any(new == '300' for *_, new in found[0][1]) or 'last' in str(found[0]) or 'fill' in str(found[0]) or 'gone' in str(found[0]))

    def test_parts_of_one_edit_do_not_overlap_and_no_text_comes_twice(self):
        found = wild.edits(RIGHT)
        texts = [wild.put(RIGHT, p) for _, p in found]
        self.assertEqual(len(texts), len(set(texts)))
        self.assertNotIn(RIGHT, texts)
        self.assertFalse(wild.apart(((0, 5, ''),), ((4, 6, ''),)))
        self.assertTrue(wild.apart(((0, 5, ''),), ((5, 6, ''),)))


def climb(start, problem=Text, **k):
    return driver.climb(problem, (), start, lambda t: auto.template(t, None, True), jobs=1, **k)


class Climbing(unittest.TestCase):
    def test_a_wrong_program_is_repaired(self):
        """Arguments exchanged, an else too many, a call and a constant missing"""
        start = RIGHT.replace('one(a, b)', 'one(b, a)').replace('    if (b)', '    else if (b)').replace('    fill(buffer, 64000);\n', '').replace('300', '3')
        r = climb(start, minutes=2)
        self.assertEqual(flat(auto_first(r.exact[0][0])), flat(auto_first(RIGHT)))
        self.assertIn('wild', dict(r.rounds))

    def test_without_clues_only_the_template(self):
        class Silent(Text):
            def clues(self, text):
                return []
        self.assertFalse(climb(RIGHT.replace('one(a, b)', 'one(b, a)'), Silent, minutes=1).exact)

    def test_what_the_code_does_not_need_is_taken_back(self):
        from matchkit.search.climb import simpler

        class Loose(Text):                                             # names do not change this code
            def evaluate(self, texts):
                return {t: Result(0 if 'f(1);' in t else 5, t) for t in texts}
        self.assertEqual(simpler(Loose(), '{\nint a;\na = 2;\nf(0);\ng();\n}', '{\nshort a;\na = 2;\nf(1);\nh();\n}'), '{\nint a;\na = 2;\nf(1);\ng();\n}')

    def test_a_text_that_is_written_differently_each_time(self):
        """As when a template puts a new name at a drawn place"""
        from matchkit.search.climb import Climb
        problem, drawn = Text(), iter(range(1000))
        C = Climb(problem, lambda texts: lambda: problem.evaluate(texts), RIGHT, None, 60)
        start = RIGHT.replace('300', '3')
        C.test([start])
        gains = C.gains({'a': start.replace('3;', '300; n0;')}, 99)
        score, text = C.join([*gains, (gains[0][0], gains[0][1], 'b')], lambda edits: start.replace('3;', f'300; n{next(drawn)};'))
        self.assertEqual(score, C.score(text))

    def test_it_ends_in_time(self):
        class Never(Text):
            def confirm(self, text):
                return 'no'
        r = climb(RIGHT.replace('300', '3'), Never, minutes=.05)
        self.assertFalse(r.exact)
        self.assertLess(r.seconds, 10)


if __name__ == '__main__':
    unittest.main()
