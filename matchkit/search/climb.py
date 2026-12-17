"""Climb from a text: every single edit of it, what helps goes together, again from the better text. Then the population, see driver.relay.

  template   the edits of a template that is written from the text of this round. They keep the meaning
  wild       when none of these helps: the edits of wild.py, with what only the original mentions first
  even       when nothing helps: from a text that is as good and compiles to other code
  simpler    of a confirmed version, every change that the code does not need is taken back

On 281 past fixes of Rayman that nobody had looked at, 60 s on one core each, this and the population solved 76, the template edits
(sweep.py) and the population 55. 22 only the first, 1 only the second. A stack order is what it cannot climb to: that is for the population.
"""
import difflib
import random
import time

from . import wild
from .sweep import Sweep
from .template import Template

EVEN = 8                                                               # a text this much worse still counts as equally good


class Found(Exception):
    pass


class Climb:
    def __init__(self, problem, submit, text, write, seconds, types=(), jobs=1, seed=1, seen=lambda rows: None):
        """submit(texts) -> function that gives {text: Result} or None while it runs. write: template of a text, or ValueError.
        seen(rows): called with [(text, Result or None)] as they come."""
        self.problem, self.submit, self.write, self.told = problem, submit, write, seen
        self.start, self.end, self.types, self.jobs, self.rng = text, time.time()+seconds, types, jobs, random.Random(seed)
        self.known, self.exact, self.rounds, self.stage = {}, None, [], 'start'   # {text: Result or None}, the confirmed text, [(stage, score)]

    def left(self):
        return self.end-time.time()

    def score(self, text):
        r = self.known.get(text)
        return r.score if r else None

    def test(self, texts):
        """Compile what is new. Raises Found at a confirmed version."""
        todo = [t for t in dict.fromkeys(texts) if t is not None and t not in self.known]
        parts, flight = [todo[i:i+self.problem.step] for i in range(0, len(todo), self.problem.step)], []
        while (parts and self.left() > 0) or flight:
            while parts and len(flight) < (1 if self.jobs == 1 else self.jobs+2) and self.left() > 0:
                part = parts.pop(0)
                flight.append((part, self.submit(part)))
            done = [(f, got) for f in flight if (got := f[1]()) is not None]
            if not done:
                time.sleep(.005)
            for f, got in done:
                flight.remove(f)
                rows = [(t, got.get(t)) for t in f[0]]
                self.known.update(rows)
                self.told(rows)
                for t, r in rows:
                    if r and not r.score and self.problem.confirm(t) is None:
                        self.exact = t
                        raise Found

    def gains(self, texts, score, enough=0):
        """[(score, text, edit)] of {edit: text} that are better. enough: stop after so many versions once something is"""
        items, out = list(texts.items()), []
        wave = self.problem.step*max(1, self.jobs)
        for i in range(0, len(items), wave):
            self.test([t for _, t in items[i:i+wave]])
            out += [(s, t, e) for e, t in items[i:i+wave] if t is not None and (s := self.score(t)) is not None and s < score]
            if self.left() <= 0 or out and enough and i+wave >= enough:
                break
        return sorted(out, key=lambda x: x[0])

    def join(self, gains, put):
        """(score, text): all that helped, the better half, the best two and three, then one after the other. put may draw lots for the
        place of a new name, so a text is kept and not written twice."""
        edits = [e for *_, e in gains]
        best, have = gains[0][:2], edits[:1]
        tries = [t for n in (len(edits), (len(edits)+1)//2, 3, 2) if (t := put(edits[:n])) is not None]
        self.test(tries)
        tries = [(s, t) for t in tries if (s := self.score(t)) is not None]
        for e in edits[1:25]:
            if self.left() <= 0:
                break
            t = put([*have, e])
            self.test([t])
            if (s := self.score(t)) is not None and s < best[0]:
                best, have = (s, t), [*have, e]
        return min([best, *tries])

    def template(self, text, score):
        try:
            T = Template(self.write(text))
        except ValueError:                                             # a text that the writer cannot read
            return None
        S = Sweep(T, self.rng.randrange(1 << 30), None, self.problem)
        S.base = T.first()

        def put(edits):
            one = {}
            for e in edits:
                one.setdefault(e[0] if len(e) == 2 else e[:2], e)      # the best edit of each choice
            g = S.apply(tuple(one.values()))
            return T.express(g, S.rng)[0] if g else None
        gains = self.gains({e: put([e]) for e in S.order(S.edits())}, score)
        return self.join(gains, put) if gains and self.left() > 0 else None

    def wild(self, text, score):
        found = []
        for start, end, missing, head, source in self.problem.clues(text):
            known = wild.clues(source, missing, head)
            try:
                rows = wild.order(wild.edits(text[start:end], self.types, known), known, self.rng)
            except (ValueError, IndexError):                           # a text that the parser cannot read
                continue
            found += [(i/len(rows), kind, tuple((a+start, b+start, new) for a, b, new in parts)) for i, (kind, parts) in enumerate(rows)]
        found = [e[1:] for e in sorted(found, key=lambda e: e[0])]     # the bodies take turns

        def put(edits):
            have = []
            for _, parts in edits:
                if all(wild.apart(parts, p) for p in have):
                    have.append(parts)
            return wild.put(text, [x for p in have for x in p])
        gains = self.gains({e: wild.put(text, e[1]) for e in found}, score, enough=300+len(found)//3)
        return self.join(gains, put) if gains and self.left() > 0 else None

    def run(self):
        """The confirmed text or None"""
        try:
            self.test([self.start])
            text, been = self.start, [self.start]
            while self.known.get(text) and self.left() > 0:
                score = self.score(text)
                for stage in (self.template, self.wild):
                    self.stage = stage.__name__
                    if (new := stage(text, score)) and new[0] < score:
                        break
                else:
                    if self.left() <= 0:
                        break
                    same = self.known[text].key
                    even = sorted((r.score, t) for t, r in self.known.items() if r and r.score <= score+EVEN and r.key != same and t not in been)
                    if not even:
                        break
                    self.stage, new = 'even', even[min(len(even)-1, int(self.rng.expovariate(.5)))]
                    been.append(new[1])
                text = new[1]
                self.rounds.append((self.stage, new[0]))
        except Found:
            self.rounds.append((self.stage, 0.))
            return simpler(self.problem, self.plain(), self.exact)
        return None

    def plain(self):
        """The start in the layout of the template, as every text after it has"""
        try:
            T = Template(self.write(self.start))
            return T.express(T.first(), self.rng)[0]
        except ValueError:
            return self.start


def simpler(problem, start, text, most=40):
    """The confirmed text with every change of a line taken back that its code does not need"""
    for _ in range(4):
        a, b = start.split('\n'), text.split('\n')
        ops = []
        for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            _, i, j, u, v = o
            if o[0] != 'equal':                                        # line by line where both have as many
                ops += [('replace', i+k, i+k+1, u+k, u+k+1) for k in range(j-i)] if j-i == v-u else [o]
        ops = ops[:most]

        def back(which):
            rows = list(b)
            for _, i, j, u, v in sorted(which, key=lambda o: -o[3]):
                rows[u:v] = a[i:j]
            return '\n'.join(rows)
        if len(ops) < 2:
            break
        got = problem.evaluate([back([o]) for o in ops])
        free = [o for o in ops if (r := got.get(back([o]))) and not r.score]
        tries = [back(free), *(back([o]) for o in free)] if free else []
        new = next((t for t in tries if (r := problem.evaluate([t]).get(t)) and not r.score and problem.confirm(t) is None), None)
        if new is None:
            break
        text = new
    return text
