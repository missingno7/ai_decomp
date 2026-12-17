"""Run a template against a compiler with several workers, and report what was learned.

A project writes a matchkit.problem.Problem. Everything else is shared. The factory and its arguments must be picklable, because every
worker process builds its own Problem.

    report = run(MyProblem, args, Path('f.txt').read_text(), minutes=5, jobs=8)
    print(report)
"""
import collections
import multiprocessing
import sys
import time
from dataclasses import dataclass, field

from .population import DEFAULT, Search
from .template import Template


@dataclass
class Report:
    versions: int = 0
    seconds: float = 0.
    failed: int = 0                                                    # did not compile or refused
    objects: int = 0                                                   # distinct compiled results
    finished: str = ''                                                 # why the run ended
    best: list = field(default_factory=list)                           # [(Result, genome, text)]
    exact: list = field(default_factory=list)                          # confirmed [(text, genome)]
    rejected: list = field(default_factory=list)                       # exact for the search, refused by confirm: [(text, reason)]
    starts: list = field(default_factory=list)                         # best score of each population
    curve: list = field(default_factory=list)                          # [(versions, best score)]
    refused: list = field(default_factory=list)                        # no version with it compiled: [(choice, text, reason)]
    stall: str = ''                                                    # without a confirmed version: what none of them reached
    choices: dict = field(default_factory=dict)                        # {choice: [(text, best score or None, uses in exact versions)]}

    def __str__(self):
        low = self.best[0][0].score if self.best else None
        out = [f'{self.versions} versions in {self.seconds:.0f} s, {self.objects} distinct results, {self.failed} not compiled or refused. '
               f'Best score {low}. {len(self.exact)} confirmed, {len(self.rejected)} rejected. Ended: {self.finished}',
               'progress '+' '.join(f'{n}:{s:.4g}' for n, s in self.curve[-12:])]
        if len(self.starts) > 1:
            out.append('best score of each start '+' '.join(f'{s:.4g}' for s in self.starts if s is not None))
        for why, n in collections.Counter(r for _, r in self.rejected).most_common(3):
            out.append(f'rejected {n} times: {why}')
        for name, rows in self.choices.items():
            if self.exact:
                out.append(f'{name}: '+' | '.join(f'{n}x {t or "(empty)"}' for t, _, n in sorted(rows, key=lambda r: -r[2]) if n))
            else:
                known = sorted((r for r in rows if r[1] is not None), key=lambda r: r[1])
                out.append(f'{name}: '+' | '.join(f'{s:.4g} {t or "(empty)"}' for t, s, _ in known))
        for why in dict.fromkeys(w for *_, w in self.refused):
            out.append('not one version compiled with '+' | '.join(f'{c}: {t or "(empty)"}' for c, t, w in self.refused if w == why)+f'. {why}')
        return '\n'.join(out+([self.stall] if self.stall else []))


_PROBLEM = None


def _start(factory, args):
    global _PROBLEM
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)   # below normal
    _PROBLEM = factory(*args)


def _evaluate(texts):
    return _PROBLEM.evaluate(texts)


class _Here:
    """One worker in this process. Same interface as a pool, and repeatable."""
    def __init__(self, problem):
        self.problem = problem

    def submit(self, texts):
        got = self.problem.evaluate(texts)
        return lambda: got


class _Pool:
    def __init__(self, jobs, factory, args):
        self.pool = multiprocessing.get_context('spawn').Pool(jobs, _start, (factory, args))

    def submit(self, texts):
        r = self.pool.apply_async(_evaluate, (texts,))
        return lambda: r.get() if r.ready() else None

    def close(self):
        try:
            self.pool.terminate()                                      # can collide with its own result thread
        except (ValueError, OSError):
            pass


def run(factory, args, template, minutes=5., jobs=8, seed=1, versions=None, first=False, settings=None, keep=30, patience=40000, starts=1, start=False):
    """factory(*args) makes the Problem. jobs=1 runs in this process and gives the same result every time.

    first: stop at the first confirmed version. versions: stop after this many, for comparisons.
    patience: stop after this many versions without a better score, or start again with the next seed. None: never.
    starts: populations to try one after the other. The same best score from each is a stronger sign of a missing alternative.
    start: True begins at the text as it stands, the first alternative everywhere, as a template of auto.py needs. Or a genome."""
    unknown = set(settings or ())-set(DEFAULT)
    if unknown:
        raise ValueError(f'unknown settings {sorted(unknown)}')
    T = template if isinstance(template, Template) else Template(template)
    origin = T.first() if start is True else start or None
    S, here = Search(T, seed, origin, **(settings or {})), factory(*args)
    report, t0, pending, results, hits = Report(), time.time(), [], {}, {}
    lowest = {c: [None]*n for c, n in T.size.items()}
    lost = {}                                                          # {(choice, alternative): a version that was left out}
    fresh = [0, None]                                                  # this population: versions at its last gain, its best score
    workers = _Here(here) if jobs == 1 else _Pool(jobs, factory, args)
    flight, dry = 1 if jobs == 1 else jobs+2, False
    try:
        while not report.finished:
            while len(pending) < flight and not dry:
                batch = S.ask(here.step)
                dry = not batch
                if batch:
                    pending.append((batch, workers.submit([t for *_, t in batch]), S))
            if not pending:
                report.finished = 'every version in reach has been tried'
                break
            done = [(p, got) for p in pending if (got := p[1]()) is not None]
            if not done:
                time.sleep(.01)
            for p, got in done:
                pending.remove(p)
                batch = p[0]
                report.versions += len(batch)
                report.failed += sum(t not in got for *_, t in batch)
                if p[2] is S:
                    S.tell([(i, g, got[t].score) for i, g, t in batch if t in got])
                    low = min((got[t].score for *_, t in batch if t in got), default=None)
                    if low is not None and (fresh[1] is None or low < fresh[1]):
                        fresh = [report.versions, low]
                for _, g, t in batch:
                    r = got.get(t)
                    if r is None:
                        for c in T.express(dict(g), S.rng)[1]:
                            lost.setdefault((c, g[c]), t)
                        continue
                    if r.key not in results or (r.score, len(t)) < (results[r.key][0].score, len(results[r.key][2])):
                        results[r.key] = (r, g, t)
                    for c in T.express(dict(g), S.rng)[1]:
                        old = lowest[c][g[c]]
                        lowest[c][g[c]] = r.score if old is None else min(old, r.score)
                    if not r.score and len(hits) < 3000:
                        hits[t] = g
                        if first and len(report.exact)+len(report.rejected) < keep:
                            _confirm(here, t, g, report)
                low = min((r.score for r, *_ in results.values()), default=None)
                if low is not None and (not report.curve or low < report.curve[-1][1]):
                    report.curve.append((report.versions, low))
                    _settle(here, [min(results.values(), key=lambda r: (r[0].score, len(r[2])))], hits)
            if first and report.exact:
                report.finished = 'first confirmed version'
            elif versions and report.versions >= versions:
                report.finished = 'number of versions'
            elif patience and not report.exact and report.versions-fresh[0] >= patience:
                report.starts.append(fresh[1])
                if len(report.starts) == starts:
                    report.finished = f'no better score in {patience} versions'
                    fresh[1] = None
                else:                                                  # results of the old population still count, but not here
                    S, fresh = Search(T, seed+len(report.starts), origin, **(settings or {})), [report.versions, None]
            elif time.time()-t0 >= minutes*60:
                report.finished = 'time'
    finally:
        if jobs > 1:
            workers.close()
    if fresh[1] is not None:
        report.starts.append(fresh[1])
    _settle(here, sorted(results.values(), key=lambda r: (r[0].score, len(r[2])))[:2*keep], hits)
    known = {t for t, *_ in report.exact} | {t for t, _ in report.rejected}
    for t in sorted(hits, key=lambda t: (t.count('\n'), len(t))):
        if len(known) >= keep:
            break
        if t not in known:
            known.add(t)
            _confirm(here, t, hits[t], report)
    report.objects, report.seconds = len(results), time.time()-t0
    ranked = sorted(results.values(), key=lambda r: (r[0].score, len(r[2])))
    report.best = ranked[:5]
    if ranked and not report.exact:
        report.stall = here.explain([t for *_, t in ranked[:400]])
    used = [(g, T.express(dict(g), S.rng)[1]) for _, g in report.exact]
    report.choices = {c: [(T.text[c][k], lowest[c][k], sum(c in u and g[c] == k for g, u in used)) for k in range(n)]
                      for c, n in T.size.items()}
    never = [(c, k) for c, k in sorted(lost) if lowest[c][k] is None]
    report.refused = [(c, T.text[c][k], here.refusal(lost[c, k])) for c, k in never[:8]]
    return report


def _settle(problem, rows, hits):
    """A fast layout can show a difference that the real file does not have."""
    got = problem.settle([t for r, _, t in rows if r.score])
    hits.update({t: g for _, g, t in rows if t in got and not got[t].score})


def _confirm(problem, text, genome, report):
    why = problem.confirm(text)
    if why is None:
        report.exact.append((text, genome))
    else:
        report.rejected.append((text, why))
