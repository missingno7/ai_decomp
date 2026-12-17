"""Try every single edit of the best text once, put the ones that help together, then try pairs. The population comes after that.

A population changes two or three things at a time. Near the answer most edits do harm, so a good one is usually hidden by a bad one
in the same version, and a template of 300 choices needs thousands of versions before each has been seen alone once. Here

  singles   every other alternative of every choice in use and moves in the blocks. First those that change a line whose code differs
            (Problem.blame), and the likely kinds (setting `likely`). Nothing is left out, so a wrong guess costs time only
  joined    what helped alone, all of it, the better half, then one by one on top of the new best text
  pairs     two or three edits that did little harm alone. The second one stands close to the first, or is harmless itself
  then      the population of Search, from the start again: the way of the best single edits can be a dead end

Edits are tried again when the best text has changed since they were, the least harmful first.
"""
import difflib
import math

from .population import Search


def changed(old, new):
    """The places of the lines of old that differ in new"""
    lo, hi, most = 0, 0, min(len(old), len(new))
    while lo < most and old[lo] == new[lo]:
        lo += 1
    while hi < most-lo and old[-1-hi] == new[-1-hi]:
        hi += 1
    rows = difflib.SequenceMatcher(None, old[lo:len(old)-hi], new[lo:len(new)-hi], autojunk=False).get_opcodes()
    return sorted({lo+i for op, a, b, *_ in rows if op != 'equal' for i in range(a, max(b, a+1)) if lo+i < len(old)})


class Sweep(Search):
    def __init__(self, template, seed=1, start=None, problem=None, **p):
        super().__init__(template, seed, start or template.first(), **p)
        self.blame = problem.blame if problem and self.p['blamed'] else None
        self.expect = problem.expect if problem and self.p['expected'] else None
        self.odds = {}                                                 # {edit: log odds that it is part of the repair}
        self.best, self.base = None, dict(self.start)                  # score and genome of the best text
        self.harm, self.good, self.front, self.todo = {}, {}, [(), ], None   # {edit: how much worse alone}, {edit: gain, not used yet}
        self.flight, self.round, self.paired, self.moved, self.done = {}, 0, 0, False, False
        self.sent = set()
        self.origin, self.late = None, []                              # score of the start, and edits that came back before it
        self.at = {k: i for i, k in enumerate(template.size)}

    # ---- edits: (choice, alternative) or (block, name, place)
    def edits(self):
        g = dict(self.base)
        _, used, blocks = self.T.express(g, self.rng)
        self.base = g
        out = [(k, n) for k in sorted(used) if self.weight[k] for n in range(self.T.size[k]) if n != g[k]]
        for b in blocks:
            moves = [(*k, j) for i, k in enumerate(b) for j in range(len(b)) if j not in (i, i-1) or j < i]
            out += moves if len(moves) <= 4*len(b) else self.rng.sample(moves, 4*len(b))
        return out

    def apply(self, edits):
        """The base with these edits, or None when two of them touch the same choice."""
        g, changed = dict(self.base), set()
        for e in edits:
            if e[0] in changed or e[:2] in changed:
                return None
            if len(e) == 2:
                g[e[0]] = e[1]
                changed.add(e[0])
                continue
            block, name, place = e
            order = sorted((k for k in g if isinstance(k, tuple) and k[0] == block), key=g.get)
            if (block, name) not in order:
                return None
            keys = [g[k] for k in order]
            order.remove((block, name))
            order.insert(place, (block, name))
            g.update(zip(order, sorted(self.rng.random() for _ in order) if len(set(keys)) < len(keys) else keys))
            changed.add(e[:2])
        return g

    def near(self, edits):
        """{edit: how much the lines that it changes are to blame, 0 to 1}"""
        text = self.T.express(dict(self.base), self.rng)[0]
        blame = self.blame(text) if self.blame else {}
        if not blame:
            return {}
        old, out = text.split('\n'), {}
        heat = [max((w*.5**abs(i-j) for j, w in blame.items() if abs(i-j) < 6), default=0) for i in range(len(old))]
        for e in edits:
            g = self.apply((e,))
            new = self.T.express(g, self.rng)[0].split('\n') if g else old
            out[e] = max((heat[i] for i in changed(old, new)), default=0)
        top = max(out.values(), default=0) or 1
        return {e: w/top for e, w in out.items()}

    def order(self, edits):
        """Drawn one after the other with these odds, so a wrong expectation delays an edit and never hides it. What did not help
        before the text changed comes last."""
        near, part, kind = self.near(edits), self.T.part, self.T.kind
        guess = self.expect(self.T.express(dict(self.base), self.rng)[0]) if self.expect else {}
        usual = {f: sum(v for k, v in g.items() if k != 'line')/max(1, len(g)-1) for f, g in guess.items()}

        def key(e):
            g, f = {}, None
            for f in part.get(e[0], (None,)):
                g = guess.get(f) or (next(iter(guess.values())) if f is None and len(guess) == 1 else {})
            weight = self.weight.get(e[0], 1) if len(e) == 2 else 1
            self.odds[e] = g.get('line', 3)*near.get(e, 0)+g.get(kind.get(e[0]), usual.get(f, 0))+math.log(max(weight, 1e-9))
            return e in self.sent, self.harm.get(e, 99)/50-self.odds[e]+math.log(-math.log(self.rng.random() or .5))
        return sorted(edits, key=key)

    def next(self):
        if self.front:
            return self.front.pop(0)
        if self.todo is None or self.moved:                            # the text has changed, and with it the lines that are wrong
            self.todo, self.moved = self.order(self.edits()), False
            self.round += 1
        if self.todo:
            return (self.todo.pop(0),)
        self.stuck, self.done = self.stuck or not self.done, True      # every single edit has been tried on this text
        if self.paired < self.p['pairs']*max(60, len(self.harm)) and len(self.harm) > 1:
            self.paired += 1
            return self.pair()
        return None

    def place(self, e):
        return self.at.get(e[0], 0) if len(e) == 2 else -int(e[0])

    def pair(self):
        rng = self.rng
        if not hasattr(self, 'ranked') or self.ranked[0] != (len(self.harm), self.best):
            known = [e for e in self.harm if self.harm[e] is not None]
            self.ranked = (len(self.harm), self.best), known, [math.exp(self.odds.get(e, 0)/2)/(1+max(0, self.harm[e])/3)**2 for e in known], sorted(known, key=self.place)
            self.rank = {e: i for i, e in enumerate(self.ranked[3])}
        _, known, weights, near = self.ranked
        out = [rng.choices(known, weights)[0]]
        while len(out) < (3 if rng.random() < .2 else 2):
            i = self.rank[out[0]]
            around = near[max(0, i-8):i+9]
            out.append(rng.choice(around) if rng.random() < .6 else rng.choices(known, weights)[0])
        return tuple(dict.fromkeys(out))

    # ---- the interface of Search
    def ask(self, n):
        out, dull = [], 0
        while len(out) < n and dull < 40*n:
            edits = self.next()
            if edits is None:
                break
            g = self.apply(edits)
            t = self.T.express(g, self.rng)[0] if g else None
            if t is None or hash(t) in self.seen:
                dull += 1
                continue
            self.seen.add(hash(t))
            self.flight[id(g)] = g, edits, self.best
            self.sent |= set(edits) if len(edits) == 1 else set()
            out.append((0, g, t))
        return out or super().ask(n)
        return out

    def tell(self, rows):
        better, late = None, []
        for i, g, s, *_ in rows:
            _, edits, base = self.flight.pop(id(g), (None, None, None))
            if edits is None:                                          # from the population
                super().tell([(i, g, s)])
            elif not edits:
                self.origin = s
            if edits and len(edits) == 1:
                late.append((edits[0], s, base))
            if self.best is None or s < self.best:
                better, self.best, self.base = edits or (), s, g
        self.late += late
        if self.origin is not None:                                    # the first edits are on their way before the start has a score
            for e, s, base in self.late:
                gain = (self.origin if base is None else base)-s
                self.harm[e] = -gain
                if gain > 0:
                    self.good[e] = gain
            self.late = []
        if len(self.flight) > 5000:
            self.flight.clear()
        if better is None and not (late and self.good):
            return
        if better is not None:
            self.moved, self.done = True, False
        for e in better or ():
            self.good.pop(e, None)
        rest = sorted(self.good, key=lambda e: -self.good[e])
        self.good = {}
        if rest:
            one = {}                                                   # the best edit of each choice, so that they go together
            for e in rest:
                one.setdefault(e[0] if len(e) == 2 else e[:2], e)
            all_ = tuple(one.values())
            self.front = [all_, all_[:(len(all_)+1)//2], *((e,) for e in rest), *self.front]
