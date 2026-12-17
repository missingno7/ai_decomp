"""Sweep, several functions in one version, and the order that the problem suggests. No compiler."""
import random
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from matchkit.compile import inline, repairs                           # noqa: E402
from matchkit.problem import Problem, Result                           # noqa: E402
from matchkit.search import auto, driver                               # noqa: E402
from matchkit.search.joint import Joint, sections                      # noqa: E402
from matchkit.search.sweep import Sweep                                # noqa: E402
from matchkit.search.template import Template                          # noqa: E402

MANY = '\n'.join(f'[[{"loop" if i % 2 else "order"}{i}=a~~b~~c~~d]]' for i in range(60))


class Letters(Problem):
    """Line i has to be want[i]. pairs: two lines that help only together. The rest is noise that always hurts."""
    step = 20
    want, pairs, told, guess = {7: 'b', 41: 'd'}, (), False, {}

    def evaluate(self, texts):
        out = {}
        for t in texts:
            rows = t.split('\n')
            bad = sum(5 for i, x in enumerate(rows) if x != self.want.get(i, 'a'))
            for i, j in self.pairs:
                bad += 4*(rows[i] == self.want[i])+4*(rows[j] == self.want[j])-8*(rows[i] == self.want[i] and rows[j] == self.want[j])
            out[t] = Result(bad, t)
        return out

    def confirm(self, text):
        return None

    def blame(self, text):
        return {i: 1. for i in self.want} if self.told else {}

    def expect(self, text):
        return {None: {'line': 4., **self.guess}} if self.guess else {}


class Coupled(Letters):
    want, pairs = {10: 'b', 12: 'c'}, ((10, 12),)

    def evaluate(self, texts):                                         # alone each of the two does more harm than it helps
        return {t: Result(r.score+(1.5 if (t.split('\n')[10] == 'b') != (t.split('\n')[12] == 'c') else 0), t) for t, r in super().evaluate(texts).items()}


class Told(Letters):
    told = True


class Expected(Letters):
    guess = {'loop': 3., 'order': 0.}


def run(problem, sweep=True, **k):
    return [driver.run(problem, (), MANY, jobs=1, seed=s, first=True, start=True, versions=6000, settings={'sweep': sweep, **k}).versions for s in range(4)]


class Singles(unittest.TestCase):
    def test_every_single_edit_is_tried_once(self):
        S = Sweep(Template('[[a1=x~~y~~z]]\n[[b1=x~~y]]\n<<\n    int a;\n    int b;\n    int c;\n>>'))
        texts = []
        while not S.stuck:
            rows = S.ask(1)
            texts += [t for *_, t in rows]
            S.tell([(i, g, 1+(t != texts[0]), (), t) for i, g, t in rows])
        texts.pop()                                                    # the first pair
        self.assertEqual(len(texts), len(set(texts)))
        self.assertGreaterEqual(len(texts), 1+2+1+4)
        self.assertEqual(sum(t.split('\n')[0] != 'x' and t.split('\n')[1] != 'x' for t in texts), 0)

    def test_it_needs_fewer_versions_than_the_population(self):
        self.assertLess(max(run(Letters)), min(run(Letters, False)))
        self.assertLessEqual(max(run(Letters)), 181+20)

    def test_a_pair_that_hurts_alone_is_found(self):
        self.assertLess(max(run(Coupled)), 5000)

    def test_blamed_lines_and_expected_kinds_come_first(self):
        plain, told, expected = (sum(run(p)) for p in (Letters, Told, Expected))
        self.assertLess(told, plain/1.5)
        self.assertLess(expected, plain)
        self.assertGreater(sum(run(Told, blamed=False)), told)

    def test_a_wrong_expectation_costs_time_and_hides_nothing(self):
        class Wrong(Letters):
            guess = {'loop': -9., 'order': 9.}
        self.assertLessEqual(max(run(Wrong)), 181+20)

    def test_what_helps_is_joined(self):
        class Five(Letters):
            want = {i: 'c' for i in (3, 14, 25, 36, 47)}
        self.assertLessEqual(max(run(Five)), 181+60)

    def test_the_template_is_written_again_from_the_best_text(self):
        """x needs y first: the second choice exists only in the template of the better text"""
        class Two(Letters):
            def evaluate(self, texts):
                return {t: Result({'a': 2, 'b': 1, 'c': 0}[t], t) for t in texts}

        def again(text):
            return {'a': '[[x1=a~~b]]', 'b': '[[y1=b~~c]]'}[text]
        for how, found in ((None, False), (again, True)):
            r = driver.run(Two, (), again('a'), jobs=1, first=True, start=True, versions=50, settings={'sweep': True}, again=how)
            self.assertEqual(bool(r.exact), found)
            str(r)


SHARED = '@@ helper\n[[h1=a~~b~~c~~d]]\n@@ one\n'+MANY.replace('=', '_1=')+'\n@@ two\n'+MANY.replace('=', '_2=')


class Expands(Problem):
    """The callers match only with the right helper, and each has one wrong line of its own."""
    step = 20
    compiled = 0

    def links(self):
        return {'helper': ('helper',), 'one': ('helper', 'one'), 'two': ('helper', 'two')}

    def evaluate(self, texts):
        out = {}
        for t in texts:
            s = {k: v.strip() for k, v in sections(t).items()}
            rest = {n: sum(5 for i, x in enumerate(s[n].split('\n')) if x != ('c' if i == k else 'a')) for n, k in (('one', 9), ('two', 30))}
            parts = (('helper', 0),)+tuple((n, v+40*(s['helper'] != 'c')) for n, v in rest.items())
            out[t] = Result(sum(v for _, v in parts), t, 0, parts)
        return out

    def confirm(self, text):
        return None


class Together(unittest.TestCase):
    def versions(self, **k):
        return [driver.run(Expands, (), SHARED, jobs=1, seed=s, first=True, start=True, versions=9000, settings=k).versions for s in range(3)]

    def test_the_sweep_needs_the_fewest(self):
        self.assertLess(max(self.versions(sweep=True)), min(self.versions(sweep=False)))

    def test_joint_needs_fewer_than_one_flat_genome(self):
        self.assertLess(sum(self.versions(sweep=False)), sum(self.versions(sweep=False, joint=False)))

    def test_the_best_known_callers_are_put_together(self):
        T = Template(SHARED)
        S = Joint(T, 1, T.first(), Expands().links())
        zero = T.first()
        for f, k in (('one', 'order9_1'), ('two', 'order30_2')):
            g = {**zero, k.replace('order9', 'loop9'): 2}
            t = T.express(dict(g))[0]
            S.tell([(0, g, 1, Expands().evaluate([t])[t].parts, t)])
        g = dict(zero)
        S.collect(g)
        s = sections(T.express(g)[0])
        self.assertEqual([s['one'].strip().split('\n')[9], s['two'].strip().split('\n')[30]], ['c', 'c'])

    def test_choices_belong_to_functions(self):
        t = auto.templates({'f': '{ int a, b; a = x + 1; b = a; g(a, b); }', 'h': '{ int a; a = 2; g(a, a); }'})
        T = Template(t)
        self.assertEqual({p for s in T.part.values() for p in s}, {'f', 'h'})
        self.assertTrue(all(k.endswith('__'+next(iter(T.part[k]))) for k in T.size))
        self.assertIn('names', {T.kind[k] for k in T.part})


class Inline(unittest.TestCase):
    SOURCE = 'int f(int a)\n{\n    return a;\n}\nint g(void) { return f(1) + f(2); }\n'

    def test_probes_stand_in_front(self):
        t = inline.probed(self.SOURCE)
        self.assertEqual(len(re.findall(r'\{ zvprobe_\w+\(\); \{', t)), 2)
        self.assertEqual(t.count('{'), t.count('}'))

    def test_copies_are_counted(self):
        called = {'f': ['_zvprobe_f'], 'g': ['zvprobe_g_', 'zvprobe_f_', 'zvprobe_f_', 'other_'], 'h': ['zvprobe_h_', 'f_']}
        inside = inline.expanded(called)
        self.assertEqual(inside, {'g': {'f': 2}})
        self.assertEqual(inline.related(inside, ['g']), ({'f'}, {'g'}))
        self.assertEqual(inline.related(inside, ['h']), (set(), set()))


class Learned(unittest.TestCase):
    def test_expect_adds_up(self):
        table = {'line': 3., 'kinds': {'loop': 1., 'type': -1.}, 'signs': {'-lea': {'type': 4.}, 'small': {'loop': .5}}}
        self.assertEqual(repairs.expect(table, {'-lea', 'unknown'}), {'loop': 1., 'type': 3., 'line': 3.})

    def test_the_shipped_table(self):
        from matchkit.compile.repairs_watcom import TABLE
        self.assertGreater(TABLE['line'], 0)
        T = Template(auto.template('{ int a, b; for (a = 0; a < 5; a++) { if (a > b + 1) f(a); else g(b); } }'))
        self.assertLessEqual({T.kind[k] for k in T.part}, set(TABLE['kinds']) | {'alike'})

    def test_the_learner_finds_a_planted_rule(self):
        """signs say which kind it is, and the blamed line which of them. Without signs it has to do worse"""
        import importlib.util
        spec = importlib.util.spec_from_file_location('repairs_probe', ROOT/'tools'/'probes'/'repairs.py')
        probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(probe)
        rng, data = random.Random(4), []
        for n in range(300):
            kind = rng.choice('xyz')
            edits = [[k, round(rng.random()*.6, 2), 0] for k in 'xyz' for _ in range(6)]
            for k in 'xyz':                                            # one blamed line for each kind
                rng.choice([e for e in edits if e[0] == k])[1] = .9
            next(e for e in edits if e[0] == kind and e[1] == .9)[2] = 1
            data.append(dict(file=str(n % 7), function=str(n), signs=['sign '+kind, rng.choice(('p', 'q'))], edits=edits))
        ranks = []
        for k in ({}, dict(signs=False), dict(lines=False)):
            W = probe.learn(data[:200], rounds=8, **k)
            ranks.append(sum(probe.rank(c, probe.score(c, W, **k)) for c in data[200:])/100)
        self.assertLess(ranks[0], 1.3)
        self.assertGreater(min(ranks[1:]), 1.5)


if __name__ == '__main__':
    unittest.main()
