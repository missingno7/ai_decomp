"""The template search, each part alone. Ported from mdk_recon@f365f89:tools/test_forms.py.

A search still finds things when a part of it is broken, so a found solution proves little. test_planted_bugs breaks the
code in known ways and requires that some test here notices each one.
"""
import collections
import random
import re
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from matchkit.problem import Problem, Result                           # noqa: E402
from matchkit.search import driver, population, template              # noqa: E402
from matchkit.x86.score import out_of_order                            # noqa: E402

TEXT = '''{
<<
    int a, b, c;
    float x, y = 1.0f;
[[S=    Point3D p;
~~]]    char *s, t[4];
>>
    [[one~~two~~three]];
    [[K=a = q[r[0]];~~a = q[r[1]];[[ up~~ down]]]];
    if (a || b) [[S?in~~out]];
    [[S?{
<<
        int a, z;
>>
    }~~{
<<
        int z, a;
        double d;
>>
    }]]
}'''


def genome(T, rng):
    g = {k: rng.randrange(n) for k, n in T.size.items()}
    T.express(g, rng)
    return g


class Parsing(unittest.TestCase):
    def test_index_brackets_do_not_end_a_choice(self):
        T = template.Template('[[a = q[r[0]];||b]]')
        self.assertEqual([T.express({'c1': i}, random)[0] for i in (0, 1)], ['a = q[r[0]];', 'b'])

    def test_or_operator(self):
        self.assertEqual(template.Template('[[a || b||c]]').size, {'c1': 2})

    def test_refused_templates(self):
        for text in ('[[A=a||b]] [[A?x||y||z]]', '[[A?x||y]]', '[[A=a||b]][[A=a||b||c]]', '[[a||b',
                     '{\n[[a=~~]]<<\n    int x;\n>>\n}', '{\n[[a=~~<<\n    int x;\n>>\n]]}'):
            with self.subTest(text), self.assertRaises(ValueError):
                template.Template(text)

    def test_an_open_choice_is_named(self):
        with self.assertRaisesRegex(ValueError, 'line 2: b = '):
            template.Template('a;\nb = [[1~~2;\n')
        with self.assertRaisesRegex(ValueError, r'with a space.*b = t'):
            template.Template('a;\nb = t[[[1~~2]]];\n')

    def test_statements(self):
        rows = template.statements('    a = p.x;\n    b = a +\n        c;\n    c = 1;\n    a += 2;\n    d <<= 3;\n')
        self.assertEqual([(name, after) for _, name, after in rows], [('a', set()), ('b', {0}), ('c', {1}), ('a=', {0, 1}), ('d', set())])
        for bad in ('    f(a);\n', '    if (a == 1) b = 2;\n', '    a == 1;\n', '    a <= 1;\n', '    a = 1\n'):
            with self.subTest(bad), self.assertRaises(ValueError):
                template.statements(bad)

    def test_every_legal_order_of_statements_and_no_other(self):
        S = population.Search(template.Template('{\n<<;\n    a = p;\n    b = a;\n    c = q;\n    a += 2;\n>>\n}'), 1)
        found = set()
        for _ in range(60):
            rows = S.ask(20)
            found |= {''.join(re.findall(r'(\w) \+?=', t)) for *_, t in rows}
            S.tell([(i, g, 1.) for i, g, _ in rows])
        self.assertEqual(found, {'caba', 'acba', 'abca', 'abac'})

    def test_declarations(self):
        names = template.items('    struct { int u, v; } w;\n    int (*f)(int, int), n[2];\n    float m[2] = { 1, 2 };\n')
        self.assertEqual([x[2] for x in names], ['w', 'f', 'n', 'm'])
        kinds = template.items('    unsigned y, *z;\n    unsigned char c;\n    const byte *p;\n')
        self.assertEqual([x[:2] for x in kinds],
                         [('unsigned', 'y'), ('unsigned', '*z'), ('unsigned char', 'c'), ('const byte', '*p')])


class Genomes(unittest.TestCase):
    def setUp(self):
        self.T, self.rng = template.Template(TEXT), random.Random(5)

    def order(self, text):
        out = []
        for line in text.split('\n'):
            if re.match(r'    +(int|float|Point3D|char|double) ', line):
                out += [x[2] for x in template.items(line+'\n')]
        return out

    def test_same_genome_same_text(self):
        for _ in range(200):
            g = genome(self.T, self.rng)
            self.assertEqual(self.T.express(g, self.rng)[0], self.T.express(dict(g), random.Random(9))[0])

    def test_structure_change_keeps_order_and_comes_back(self):
        def top(text):
            return [n for n in self.order(re.split('one|two|three', text)[0]) if n != 'p']
        for _ in range(200):
            g = genome(self.T, self.rng)
            t = self.T.express(g, self.rng)[0]
            h = {**g, 'S': 1-g['S']}
            self.assertEqual(top(t), top(self.T.express(h, self.rng)[0]))
            self.assertEqual(self.T.express({**h, 'S': g['S']}, self.rng)[0], t)

    def test_every_name_once(self):
        for _ in range(100):
            g = genome(self.T, self.rng)
            want = ['a', 'a', 'b', 'c', *(['p'] if not g['S'] else ['d']), 's', 't', 'x', 'y', 'z']
            self.assertEqual(sorted(self.order(self.T.express(g, self.rng)[0])), sorted(want))

    def test_crossover_only_mixes(self):
        for kind in ('one', 'keys'):
            S = population.Search(self.T, 1, order=kind)
            a, b = genome(self.T, self.rng), genome(self.T, self.rng)
            self.assertEqual(S.cross(a, a), a)
            took = collections.Counter()
            for _ in range(400):
                g = S.cross(a, b)
                self.assertTrue(all(g[k] in (a.get(k), b.get(k)) for k in g))
                self.assertEqual(set(g), set(a) | set(b))
                took.update((k, g[k] == a.get(k)) for k in g if a.get(k) != b.get(k))
            for k in {k for k, _ in took if k in a and k in b}:
                self.assertTrue(.35 < took[k, True]/400 < .65, (kind, k))

    def test_order_of_one_parent(self):
        S = population.Search(self.T, 1, order='one')
        a, b = genome(self.T, self.rng), genome(self.T, self.rng)
        keys = [k for k in a if isinstance(k, tuple) and k[0] == '1' and k in b]
        for _ in range(50):
            g = S.cross(a, b)
            self.assertTrue(all(g[k] == a[k] for k in keys) or all(g[k] == b[k] for k in keys))


class Mutation(unittest.TestCase):
    def setUp(self):
        self.T, self.rng = template.Template(TEXT), random.Random(6)

    def test_child_differs(self):
        S, same = population.Search(self.T, 1), 0
        for _ in range(1000):
            g = genome(self.T, self.rng)
            t, used, blocks = self.T.express(g, self.rng)
            same += self.T.express(S.mutate(dict(g), used, blocks), S.rng)[0] == t
        self.assertLess(same, 60)

    def test_every_alternative_and_every_exchange_is_one_step_away(self):
        S, g = population.Search(self.T, 1), genome(self.T, self.rng)
        g['K'] = 1
        _, used, blocks = self.T.express(g, self.rng)
        seen, pairs = set(), set()
        for _ in range(6000):
            h = S.mutate(dict(g), used, blocks)
            d = [k for k in self.T.size if h[k] != g[k]]
            if len(d) == 1:
                seen.add((d[0], h[d[0]]))
            if not d:
                o, n = (sorted(blocks[0], key=lambda k: x[k]) for x in (g, h))
                q = [i for i in range(len(o)) if o[i] != n[i]]
                if len(q) == 2:
                    pairs.add(tuple(q))
        self.assertEqual(seen, {(k, v) for k in used for v in range(self.T.size[k]) if v != g[k]})
        n = len(blocks[0])
        self.assertEqual(len(pairs), n*(n-1)//2)

    def test_a_name_moves_to_every_place_equally_often(self):
        S, g = population.Search(self.T, 1, choices=0.), genome(self.T, self.rng)
        _, used, blocks = self.T.express(g, self.rng)
        b = blocks[0]
        o = sorted(b, key=lambda k: g[k])
        n, seen = len(o), collections.Counter()
        for _ in range(20000):
            h = S.mutate(dict(g), used, blocks)
            q = sorted(b, key=lambda k: h[k])
            for x in o:
                if q != o and [k for k in q if k != x] == [k for k in o if k != x]:
                    seen[o.index(x), q.index(x)] += 1
        far = [seen[i, j] for i in range(n) for j in range(n) if abs(i-j) > 1]   # a step to the next place has two causes
        self.assertGreater(min(far), max(far)/2)

    def test_only_live_choices_count(self):
        S, g = population.Search(self.T, 1), genome(self.T, self.rng)
        g['K'] = 0
        _, used, blocks = self.T.express(g, self.rng)
        self.assertNotIn('c2', used)
        for _ in range(500):
            self.assertEqual(S.mutate(dict(g), used, blocks)['c2'], g['c2'])

    def test_mean_number_of_changes(self):
        S = population.Search(self.T, 1)
        for m in (.5, 1, 2):
            self.assertAlmostEqual(sum(S.count(m) for _ in range(20000))/20000, m, delta=.1*m)

    def test_random_start_is_even(self):
        S = population.Search(self.T, 1)
        n = collections.Counter(S.random()['c1'] for _ in range(3000))
        self.assertTrue(all(850 < n[i] < 1150 for i in range(3)))


class Population(unittest.TestCase):
    def setUp(self):
        self.T = template.Template(TEXT)

    def test_neighbours(self):
        for grid, hood, want in (('12x8', 'cross', 5), ('96x1', 'cross', 3), ('12x8', 'square', 9), ('4x4', 'all', 16),
                                 ('2x2', 'cross', 3)):
            S = population.Search(self.T, 1, grid=grid, hood=hood)
            for i, h in enumerate(S.hood):
                self.assertTrue(len(h) == want and i in h and all(i in S.hood[j] for j in h), (grid, hood, i))

    def test_parents_are_neighbours_and_the_better_wins(self):
        S = population.Search(self.T, 1, grid='7x5')
        for i in range(35):
            S.cells[i] = (i, {'id': i})
        for i in (0, 17, 34):
            n = collections.Counter(S.parent(i)['id'] for _ in range(4000))
            self.assertEqual(set(n), set(S.hood[i]))
            o = sorted(S.hood[i])
            self.assertGreater(n[o[0]], n[o[-1]]*4)

    def test_replacement(self):
        S = population.Search(self.T, 1)
        for g, score, want in (('a', 5, (5, 'a')), ('b', 6, (5, 'a')), ('c', 5, (5, 'c')), ('d', 4, (4, 'd'))):
            S.tell([(3, g, score)])
            self.assertEqual(S.cells[3], want)
        self.assertEqual(sum(c is not None for c in S.cells), 1)

    def test_nothing_twice_and_every_cell_gets_its_turn(self):
        S, n, seen = population.Search(self.T, 1, grid='12x8'), collections.Counter(), set()
        for _ in range(20):
            for i, g, t in S.ask(96):
                self.assertNotIn(t, seen)
                seen.add(t)
                n[i] += 1
                self.assertEqual(self.T.express(dict(g), S.rng)[0], t)
                S.tell([(i, g, len(t))])
        self.assertTrue(len(n) == 96 and max(n.values())-min(n.values()) <= 2, n)

    def test_small_space_ends(self):
        S, got = population.Search(template.Template('[[a~~b]][[c~~d~~e]]'), 1), []
        while batch := S.ask(10):
            got += [t for *_, t in batch]
            S.tell([(i, g, 1) for i, g, _ in batch])
        self.assertEqual(sorted(got), ['ac', 'ad', 'ae', 'bc', 'bd', 'be'])


PLANTED = '<<\n'+''.join(f'    int n{i};\n' for i in range(10))+'>>\n'+''.join('[[a~~b~~c~~d]]' for _ in range(20))


def planted_score(text):
    """A made-up problem with a known distance: 20 choices of 4 and the order of 10 names."""
    order = [int(x) for x in re.findall(r'n(\d)', text)]
    return 2*sum(ch != 'a' for ch in text.split(';')[-1].strip())+out_of_order({(k, order.index(k)): 1 for k in range(10)})


class Guided(unittest.TestCase):
    def solve(self, guide=True, limit=20000, **p):
        T, out = template.Template(PLANTED), []
        for seed in range(4):
            S, n, rng = population.Search(T, seed, **p), 0, random.Random(seed)
            while n < limit:
                rows = [(i, g, planted_score(t)) for i, g, t in S.ask(48)]
                n += len(rows)
                S.tell(rows if guide else [(i, g, rng.random()) for i, g, _ in rows])
                if any(not s for *_, s in rows):
                    break
            out.append(n)
        return out

    def test_fitness_steers(self):
        self.assertLess(max(self.solve()), 9000)

    def test_without_fitness_nothing_is_found(self):
        self.assertEqual(min(self.solve(False, 4000)), 4032)

    def test_crossover_helps_here(self):
        self.assertLess(sum(self.solve(cross=.6)), sum(self.solve(cross=0.)))


class Planted(Problem):
    """Texts with bbb do not compile. refuse=('all',): the real file accepts nothing."""
    step = 40

    def __init__(self, refuse=()):
        self.refuse = refuse

    def evaluate(self, texts):
        return {t: Result(planted_score(t), t) for t in texts if 'bbb' not in t}

    def confirm(self, text):
        return 'changes neighbour' if 'all' in self.refuse else None


class Driver(unittest.TestCase):
    def test_an_alternative_that_never_compiles_is_named_with_the_reason(self):
        r = driver.run(Reasons, (), '[[a~~bbb~~bbbb]] [[c~~d]]', jobs=1)
        self.assertEqual(r.refused, [('c1', 'bbb', 'E1: bbb'), ('c1', 'bbbb', 'E1: bbb')])
        self.assertIn('not one version compiled with c1: bbb | c1: bbbb. E1: bbb', str(r))

    def test_finds_the_answer_and_reports_it(self):
        r = driver.run(Planted, (), PLANTED, jobs=1, first=True, versions=20000)
        self.assertEqual((r.finished, len(r.exact), r.rejected), ('first confirmed version', 1, []))
        self.assertEqual(r.best[0][0].score, 0)
        self.assertEqual(planted_score(r.exact[0][0]), 0)
        self.assertGreater(r.failed, 0)
        self.assertEqual([n for _, _, n in r.choices['c1']], [1, 0, 0, 0])
        self.assertEqual([s for _, s in r.curve], sorted({s for _, s in r.curve}, reverse=True))
        self.assertIn('1 confirmed', str(r))

    def test_one_process_is_repeatable(self):
        a, b = (driver.run(Planted, (), PLANTED, jobs=1, versions=2000, seed=3) for _ in range(2))
        self.assertEqual((a.curve, a.best, a.failed), (b.curve, b.best, b.failed))

    def test_an_exact_score_is_not_a_match(self):
        r = driver.run(Planted, (('all',),), PLANTED, jobs=1, first=True, versions=8000)
        self.assertEqual(r.exact, [])
        self.assertTrue(r.rejected)
        self.assertIn('changes neighbour', str(r))
        self.assertNotEqual(r.finished, 'first confirmed version')

    def test_small_space_ends(self):
        r = driver.run(Small, (), '[[a~~b]][[c~~d~~e]]', jobs=1)
        self.assertEqual((r.versions, r.finished), (6, 'every version in reach has been tried'))
        self.assertEqual(r.best_facts, [None]*len(r.best))
        self.assertIsNone(r.faithful)

    def test_patience(self):
        r = driver.run(Planted, (), PLANTED.replace('[[', '[[zzz~~', 1), jobs=1, patience=1500, versions=9000)
        if not r.exact:
            self.assertEqual(r.finished, 'no better score in 1500 versions')
            self.assertLess(r.versions-r.curve[-1][0], 1600)
        r = driver.run(Planted, (('all',),), PLANTED, jobs=1, patience=1500, versions=9000)
        self.assertEqual(r.finished, 'no better score in 1500 versions')

    def test_starts(self):
        r = driver.run(Planted, (('all',),), PLANTED, jobs=1, patience=700, starts=3, versions=30000)
        self.assertEqual((len(r.starts), r.finished), (3, 'no better score in 700 versions'))
        self.assertEqual(min(r.starts), r.curve[-1][1])
        self.assertIn('best score of each start', str(r))

    def test_the_best_versions_are_measured_without_shortcuts(self):
        """The fast layout never shows 0, the real file does."""
        class Fast(Planted):
            def evaluate(self, texts):
                return {t: Result(r.score+1, r.key) for t, r in super().evaluate(texts).items()}

            def settle(self, texts):
                return super().evaluate(texts)
        r = driver.run(Fast, (), PLANTED, jobs=1, first=True, versions=20000)
        self.assertEqual(r.best[0][0].score, 1)
        self.assertEqual([planted_score(t) for t, _ in r.exact], [0]*len(r.exact))
        self.assertTrue(r.exact)

    def test_unknown_setting(self):
        with self.assertRaises(ValueError):
            driver.run(Small, (), '[[a~~b]]', jobs=1, settings=dict(gird='4x4'))

    def test_workers(self):
        r = driver.run(Planted, (), PLANTED, jobs=2, first=True, versions=30000)
        self.assertEqual(len(r.exact), 1)


class Reasons(Problem):
    def evaluate(self, texts):
        return {t: Result(1, t) for t in texts if 'bbb' not in t}

    def refusal(self, text):
        return 'E1: bbb'


class Small(Problem):
    def evaluate(self, texts):
        return {t: Result(1, t) for t in texts}


BUGS = [
    ('crossover ignores one parent', population, "                s = rng.random() < .5\n", "                s = True\n"),
    ('a block takes its order from both parents', population, "side.setdefault(k[0], rng.random() < .5)", "rng.random() < .5"),
    ('worst neighbour wins', population, 'min(self.rng.choices(hood, k=2)', 'max(self.rng.choices(hood, k=2)'),
    ('no selection among parents', population, 'min(self.rng.choices(hood, k=2), key=lambda r: r[0])[1]', 'self.rng.choice(hood)[1]'),
    ('worse versions replace better ones', population, 's <= self.cells[i][0]', 'True'),
    ('equal versions do not replace', population, 's <= self.cells[i][0]', 's < self.cells[i][0]'),
    ('neighbours across the whole row', population, '(x+a) % w for a, b in d', '(x+a+i % 2) % w for a, b in d'),
    ('mutation may pick the same alternative', population, '(g[k]+rng.randrange(1, self.T.size[k])) % self.T.size[k]',
     'rng.randrange(self.T.size[k])'),
    ('the last alternative is never reached', population, '(g[k]+rng.randrange(1, self.T.size[k])) % self.T.size[k]',
     '(g[k]+rng.randrange(1, self.T.size[k])) % max(1, self.T.size[k]-1)'),
    ('a moved name never reaches the end', population, 'o.insert(j+(j >= i), x)', 'o.insert(j, x)'),
    ('exchange touches neighbours only', population, 'j = (i+rng.randrange(1, n)) % n', 'j = (i+1) % n'),
    ('mutation is lost', population, 'g.update(zip(o, keys))', 'dict(g).update(zip(o, keys))'),
    ('switched-off choices mutate too', population, 'for k in used if self.T.size[k] > 1', 'for k in self.T.size if self.T.size[k] > 1'),
    ('texts are compiled twice', population, 'if h not in self.seen:', 'if True:'),
    ('some cells never get a turn', population, 'self.rng.sample(range(len(self.cells)), len(self.cells))',
     'self.rng.sample(range(len(self.cells)), len(self.cells)//2)'),
    ('structure change scrambles the order', template, 'if (block, name) not in g:', 'if len(declared) % 2 or g.pop((block, name), None) is None:'),
    ('index brackets end a choice', template, "elif depth and not index and text.startswith(']]', i):", "elif depth and text.startswith(']]', i):"),
    ('statements pass what they depend on', template, 'if not r[2] & left.keys()', 'if True'),
    ('the order of statements is fixed', template, 'key=lambda i: (g[block, left[i][1]], i)', 'key=lambda i: i'),
    ('patience is ignored', driver, 'report.versions-fresh[0] >= patience', 'False'),
    ('a follower may have another count', template, 'if self.size.get(name) != count:', 'if False:'),
    ('a refused version counts as confirmed', driver, 'if why is None:', 'if True:'),
    ('failed versions are not counted', driver, 'sum(t not in got for *_, t in batch)', '0'),
    ('the wrong choice is credited', driver, 'sum(c in u and g[c] == k for g, u in used)', 'sum(c in u and g[c] != k for g, u in used)'),
]


class PlantedBugs(unittest.TestCase):
    """Run the tests above against a copy of a module with one bug in it. Some test must fail."""

    def test_planted_bugs(self):
        for bug in BUGS:
            with self.subTest(bug[0]):
                self.assertFalse(self.passes(*bug[1:]), 'no test noticed')

    def test_the_method_itself_breaks_nothing(self):
        for module, text in ((population, 'class Search:'), (template, 'class Template:'), (driver, 'class Report:')):
            self.assertTrue(self.passes(module, text, text), module.__name__)

    def passes(self, module, old, new):
        suite = [Parsing, Genomes, Mutation, Population, Driver, Guided]
        source = Path(module.__file__).read_text('utf-8')
        self.assertEqual(source.count(old), 1, 'the planted bug no longer fits the source')
        broken = types.ModuleType(module.__name__)
        broken.__dict__.update(__file__=module.__file__, __package__=module.__package__)
        sys.modules[module.__name__], real = broken, module
        short = module.__name__.rsplit('.', 1)[1]
        links = [(m, k) for m in (driver, population, template) for k, v in list(vars(m).items())
                 if m is not module and getattr(v, '__module__', '') == module.__name__]
        try:
            exec(compile(source.replace(old, new), module.__file__, 'exec'), broken.__dict__)
            globals()[short] = broken
            before = [(m, k, getattr(m, k)) for m, k in links]
            for m, k in links:
                setattr(m, k, getattr(broken, k))
            result = unittest.TestResult()
            result.failfast = True
            for case in suite:
                tests = unittest.defaultTestLoader.loadTestsFromTestCase(case)
                unittest.TestSuite(t for t in tests if 'workers' not in t.id()).run(result)
                if not result.wasSuccessful():
                    break
        finally:
            sys.modules[module.__name__] = real
            globals()[short] = real
            for m, k, v in before:
                setattr(m, k, v)
        return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()
