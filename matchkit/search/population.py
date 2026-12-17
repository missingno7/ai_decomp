"""The population. ask() for texts, tell() their scores. Nothing here compiles, so every part can be tested alone.

Versions live on a small torus. A cell mates and competes only with its neighbours, so one good version does not take
over at once. Lower scores are better and 0 is exact.

Use the 4x4 grid. With 16 batches in flight it solved 38 of 44 held-out runs in MDK, a 12x8 grid 25
(mdk_recon@f365f89:research/search_bench).

From mdk_recon@f365f89:tools/forms.py, same behaviour for the same random numbers.
"""
import random

DEFAULT = dict(grid='4x4', hood='cross', tries=1, cross=.6, order='one', choices=1., moves=1.5, fresh=0., likely=None,
               joint=True, helper=.35, gather=.7, both=.15,                 # only for several functions, see joint.py
               sweep=None, pairs=3., blamed=True, expected=True)          # see sweep.py. pairs: for each single edit


class Search:
    stuck = False                                                      # nothing that is close to the best text helps

    def __init__(self, template, seed=1, start=None, **p):
        """start: a genome. The population begins with it and near it, not at random.

        likely: {first letters of names of choices: how often such a choice changes, where 1 is usual}. 0: never, it keeps its first
        alternative. This is where the author of a template says which constructions to expect."""
        self.T, self.rng, self.p = template, random.Random(seed), {**DEFAULT, **p}
        self.w, self.h = (int(x) for x in self.p['grid'].split('x'))
        self.start, self.weight = start, {k: self.likely(k) for k in template.size}
        self.cells, self.queue, self.seen, self.repeats = [None]*(self.w*self.h), [], set(), 0
        self.hood = [self.around(i) for i in range(self.w*self.h)]

    def likely(self, name):
        known = [k for k in self.p['likely'] or () if name.startswith(k)]
        return self.p['likely'][max(known, key=len)] if known else 1

    def around(self, i):
        x, y, w, h = i % self.w, i//self.w, self.w, self.h
        if self.p['hood'] == 'all':
            return list(range(w*h))
        if self.p['hood'] == 'none':                                   # every cell climbs alone
            return [i]
        d = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]
        if self.p['hood'] == 'square':
            d += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
        return list(dict.fromkeys((y+b) % h*w+(x+a) % w for a, b in d))

    def parent(self, i):
        hood = [self.cells[j] for j in self.hood[i] if self.cells[j]]
        return min(self.rng.choices(hood, k=2), key=lambda r: r[0])[1] if hood else None

    def random(self):
        return {k: self.rng.randrange(n) if self.weight[k] else 0 for k, n in self.T.size.items()}

    def cross(self, a, b):
        """Every choice from one of the parents. The order: 'one' takes each block from one parent, 'keys' every name on its own."""
        rng, side, g = self.rng, {}, {}
        for k in {**a, **b}:
            if isinstance(k, tuple) and self.p['order'] == 'one':
                s = side.setdefault(k[0], rng.random() < .5)
            else:
                s = rng.random() < .5
            g[k] = (a if k in a and (s or k not in b) else b)[k]
        return g

    def count(self, mean):
        """A number of changes with this mean: 0 is possible, large ones are rare."""
        n, r = 0, mean/(1+mean)
        while self.rng.random() < r:
            n += 1
        return n

    def mutate(self, g, used, blocks, least=1):
        """Change choices that are in use and move names. At least `least` changes: a copy of the parent teaches nothing."""
        rng, live, many = self.rng, [k for k in used if self.T.size[k] > 1 and self.weight[k]], [b for b in blocks if len(b) > 1]
        c, m = self.count(self.p['choices']) if live else 0, self.count(self.p['moves']) if many else 0
        if c+m < least:
            if live and (not many or rng.random() < self.p['choices']/(self.p['choices']+self.p['moves'])):
                c = least
            else:
                m = least if many else 0
        for k in self.some(sorted(live), min(c, len(live))):
            g[k] = (g[k]+rng.randrange(1, self.T.size[k])) % self.T.size[k]
        for _ in range(m):
            b = rng.choices(many, weights=[len(b) for b in many])[0]
            o = sorted(b, key=lambda k: g[k])
            keys, n = [g[k] for k in o], len(o)
            i, r = rng.randrange(n), rng.random()
            if r < .55:                                                # one name elsewhere
                x = o.pop(i)
                j = rng.randrange(n-1)
                o.insert(j+(j >= i), x)
            elif r < .8:                                               # two names exchanged
                j = (i+rng.randrange(1, n)) % n
                o[i], o[j] = o[j], o[i]
            else:                                                      # a run elsewhere
                w = rng.randint(1, max(1, n//2))
                run = o[i:i+w]
                del o[i:i+w]
                j = rng.randint(0, len(o))
                o[j:j] = run
            if len(set(keys)) < n:
                keys = sorted(rng.random() for _ in o)
            g.update(zip(o, keys))
        return g

    def some(self, names, n):
        if not self.p['likely']:
            return self.rng.sample(names, n)
        return sorted(names, key=lambda k: self.rng.random()**(1/self.weight[k]))[len(names)-n:]

    def child(self, i):
        a = None if self.rng.random() < self.p['fresh'] else self.parent(i)
        if a is None and self.start:
            g = dict(self.start)
            for _ in range(self.rng.randint(1, 8) if self.seen else 0):    # the first one is the start itself
                _, used, blocks = self.T.express(g, self.rng)
                self.mutate(g, used, blocks)
            return g, self.T.express(g, self.rng)[0]
        if a is None:
            g = self.random()
            return g, self.T.express(g, self.rng)[0]
        b = self.parent(i) if self.rng.random() < self.p['cross'] else None
        mixed = b is not None and b is not a
        g = self.cross(a, b) if mixed else dict(a)
        _, used, blocks = self.T.express(g, self.rng)
        self.mutate(g, used, blocks, 0 if mixed else 1)
        return g, self.T.express(g, self.rng)[0]

    def ask(self, n):
        """[(cell, genome, text)] with texts that were never asked before. Empty: everything in reach has been tried."""
        out, dull = [], 0
        while len(out) < n and dull < 40*n:
            if not self.queue:
                self.queue = self.rng.sample(range(len(self.cells)), len(self.cells))
            i = self.queue.pop()
            for _ in range(self.p['tries']):
                for _ in range(6):
                    g, t = self.child(i)
                    h = hash(t)
                    if h not in self.seen:
                        self.seen.add(h)
                        out.append((i, g, t))
                        break
                    self.repeats += 1
                    dull += 1
        return out

    def tell(self, rows):
        """rows: (cell, genome, score, scores of the functions, text). An equal score replaces too: drifting over equal versions is how a plateau is crossed."""
        for i, g, s, *_ in rows:
            if not self.cells[i] or s <= self.cells[i][0]:
                self.cells[i] = (s, g)
