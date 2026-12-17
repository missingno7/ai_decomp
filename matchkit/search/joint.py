"""One version holds several functions: a helper and the callers that expand it.

The score of a caller depends on its own text and on the helpers in it, on nothing else. So with the helpers fixed every caller
is a problem of its own, and the best known text of each can be put together without compiling it again. A version changes one
function, usually. A changed helper keeps the callers as they are and shows at once what it does to all of them.

links: {function: the functions whose text decides its code}, see Problem.links. Settings: helper, how often the change is in a helper;
both, how often in two functions; gather, how often the other callers take their best known text for these helpers.
"""
import re

from .population import Search

SECTION = re.compile(r'(?m)^@@ (\S+)[ \t]*\n')


def sections(text):
    parts = SECTION.split(text)
    return dict(zip(parts[1::2], parts[2::2]))


class Joint(Search):
    def __init__(self, template, seed=1, start=None, links=None, **p):
        super().__init__(template, seed, start, **p)
        self.links = {f: tuple(d for d in deps if d != f) for f, deps in links.items()}
        self.known = {f: {} for f in links}                            # {function: {texts of its helpers: (score, its genes)}}
        self.names = sorted({f for s in template.part.values() for f in s if f})
        self.helpers = [f for f in self.names if any(f in d for d in self.links.values())]
        self.scores = {}                                               # {cell: {function: score}}

    def mine(self, k, f):
        """Is this choice or sort key in function f and in no other?"""
        return self.T.part.get(k[0] if isinstance(k, tuple) else k) == {f}

    def inside(self, f, texts):
        return tuple(texts.get(d, '') for d in self.links[f])

    def focus(self, i):
        """The functions to change. A caller that is exact with these helpers has nothing to gain."""
        rng, at = self.rng, self.scores.get(i, {})
        open_ = [f for f in self.names if f not in self.helpers and at.get(f, 1)]
        two = open_ and self.helpers and rng.random() < self.p['both']
        if two:
            return [rng.choice(self.helpers), rng.choice(open_)]
        if self.helpers and (not open_ or rng.random() < self.p['helper']):
            return [rng.choice(self.helpers)]
        return [rng.choice(open_)] if open_ else [rng.choice(self.names)]

    def change(self, g, f, least=1):
        _, used, blocks = self.T.express(g, self.rng)
        self.mutate(g, {k for k in used if f in self.T.part.get(k, ())}, [b for b in blocks if b and f in self.T.part.get(b[0][0], ())], least)

    def child(self, i):
        rng, hood = self.rng, [j for j in self.hood[i] if self.cells[j]]
        if not hood:
            if not self.start:
                return super().child(i)
            g = dict(self.start)
            for _ in range(rng.randint(1, 3) if self.seen else 0):
                for f in self.focus(i):
                    self.change(g, f)
            return g, self.T.express(g, rng)[0]
        j = min(rng.choices(hood, k=2), key=lambda j: self.cells[j][0])
        g, touched = dict(self.cells[j][1]), []
        if rng.random() < self.p['cross'] and len(hood) > 1:           # whole functions from a neighbour
            b = self.cells[rng.choice([x for x in hood if x != j])][1]
            if len(self.names) > 1 and rng.random() < .5:
                take = {f for f in self.names if rng.random() < .5}
                g.update({k: v for k, v in b.items() if self.T.part.get(k[0] if isinstance(k, tuple) else k, set()) <= take})
            else:                                                      # or choices of one function
                f = self.focus(j)[0]
                mixed = self.cross(g, b)
                g.update({k: v for k, v in mixed.items() if f in self.T.part.get(k[0] if isinstance(k, tuple) else k, ())})
                touched = [f]
            least = 0
        else:
            least = 1
        for f in self.focus(j):
            touched.append(f)
            self.change(g, f, least)
        if rng.random() < self.p['gather']:
            self.collect(g, touched)
        return g, self.T.express(g, rng)[0]

    def collect(self, g, touched=()):
        """The other callers get the best text that is known with these helpers."""
        texts = sections(self.T.express(g, self.rng)[0])
        for f in self.links:
            if f not in touched and f not in self.helpers and (got := self.known[f].get(self.inside(f, texts))):
                g.update(got[1])

    def tell(self, rows):
        for i, g, s, parts, text in rows:
            texts = sections(text)
            for f, score in parts:
                if f in self.known:
                    key, old = self.inside(f, texts), None
                    old = self.known[f].get(key)
                    if old is None or score <= old[0]:
                        self.known[f][key] = score, {k: v for k, v in g.items() if self.mine(k, f)}
            if not self.cells[i] or s <= self.cells[i][0]:
                self.cells[i], self.scores[i] = (s, g), dict(parts)
