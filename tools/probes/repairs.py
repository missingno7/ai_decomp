"""Learn which source change repairs which difference in the code, from functions that are already exact.

  python tools/probes/repairs.py make OUT.json WCC386.EXE FILE.C ... --flags="-4r -s" --include DIR [--types s16=s16] [--only NAMES.txt]
  python tools/probes/repairs.py learn OUT.py DATA.json ...          writes the table and tests it on files it has not seen
  python tools/probes/repairs.py test TABLE.py DATA.json ...         tests a table on other data, such as another project or compiler

make: one random edit of the automatic template spoils an accepted function. Then every single edit of a template of the spoiled text is
compiled. Each edit that brings the accepted code back is a repair, so equal spellings all count. An edit is written down by its kind and
by how much the lines that it changes are to blame, never by names or text. So the table holds what the compiler does and not what a project
or its agents like. How often each kind occurs comes from the even choice of edits here, not from real mistakes.

learn: a conditional logit, the log odds of each edit against the others of the same case. The folds hold out whole files. A table is worth
using when `all learned` beats `any order` there and on another project.
"""
import argparse
import collections
import hashlib
import json
import math
import multiprocessing
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from matchkit.compile import repairs, watcom                           # noqa: E402
from matchkit.compile.source import functions                          # noqa: E402
from matchkit.search import auto                                       # noqa: E402
from matchkit.search.csyntax import strip_comments                     # noqa: E402
from matchkit.search.sweep import Sweep                                # noqa: E402
from matchkit.search.template import Template                          # noqa: E402
from matchkit.x86.score import signature                               # noqa: E402


def cases(job):
    """[{file, function, signs, edits: [[kind, blame, is it a repair]]}]"""
    path, name, a, types = job
    rng, text, out = random.Random(f'{path.name}{name}'), path.read_bytes().decode('latin1').replace('\r\n', '\n'), []
    cc = watcom.Compiler(a.exe, a.sha, tuple(a.flags.split()), path.name, tuple(a.include), a.scratch)
    try:
        want = watcom.compiled_target(cc, text, [name])
        p = watcom.Functions(cc, text, [name], want, a.frame)
        _, b, e = functions(text)[name]
        right = Template(auto.template(strip_comments(text[b:e]), types, True))
    except ValueError:                                                 # cannot be batched or read
        return []
    p.table = None
    S, kinds = Sweep(right), collections.defaultdict(list)
    for edit in S.edits():
        kinds[right.kind[edit[0]]].append(edit)
    spoiled = [right.express(S.apply((rng.choice(v),)), S.rng)[0] for v in kinds.values() for _ in range(3)]
    spoiled = list(dict.fromkeys(spoiled))
    got = p.batch(spoiled)
    spoiled = [t for i, t in enumerate(spoiled) if i in got and got[i][name] != want[name]]
    for text in rng.sample(spoiled, min(len(spoiled), a.each)):
        try:
            T = Template(auto.template(text, types, True))
        except ValueError:
            continue
        S = Sweep(T, 1, None, p)
        S.base = T.first()
        now = T.express(dict(S.base))[0]
        edits = S.edits()
        near, texts = S.near(edits), {}
        for edit in edits:
            t = T.express(S.apply((edit,)), S.rng)[0]
            if t != now:
                texts[edit] = t
        scores, code = p.evaluate(list(texts.values())), p.batch([now]).get(0)
        if code:
            rows = [[T.kind[x[0]], round(near.get(x, 0), 3), int(t in scores and not scores[t].score)] for x, t in texts.items()]
            if any(r[2] for r in rows):
                out.append(dict(file=path.name, function=name, signs=sorted(signature(want[name].data, code[name].data, a.frame)), edits=rows))
    return out


def vectors(case, signs=True, lines=True):
    """[{feature: value}] of the edits"""
    return [{('kinds', k): 1., **({('line',): near} if lines else {}), **({(s, k): 1. for s in case['signs']} if signs else {})}
            for k, near, _ in case['edits']]


def learn(data, signs=True, lines=True, rounds=25, keep=1.):
    """{feature: log odds}, by stochastic ascent with a penalty on every weight."""
    W, seen, rng = collections.defaultdict(float), collections.defaultdict(float), random.Random(1)
    rows = [(vectors(c, signs, lines), [r[2] for r in c['edits']]) for c in data]
    for _ in range(rounds):
        rng.shuffle(rows)
        for V, right in rows:
            s = [sum(W[f]*x for f, x in v.items()) for v in V]
            top = max(s)
            p = [math.exp(x-top) for x in s]
            good = sum(x for x, y in zip(p, right) if y)
            total, change = sum(p), collections.defaultdict(float)
            for v, x, y in zip(V, p, right):
                step = x*y/good-x/total
                for f, z in v.items():
                    change[f] += step*z
            for f, g in change.items():
                g -= keep*W[f]/len(rows)
                seen[f] += g*g
                W[f] += .3*g/math.sqrt(seen[f]+1e-6)
    return W


def rank(case, odds):
    """Expected place of the first repair when the edits are tried by falling odds."""
    s = [(x, r[2]) for x, r in zip(odds, case['edits'])]
    best = max(x for x, y in s if y)
    tie = [y for x, y in s if x == best]
    return sum(x > best for x, _ in s)+(len(tie)+1)/(sum(tie)+1)


def show(name, ranks):
    v = sorted(ranks)
    print(f'{name:28} mean {sum(v)/len(v):6.1f}   median {v[len(v)//2]:5.1f}   among the first 10: {sum(x <= 10 for x in v)/len(v):4.0%}')


def score(case, W, **k):
    return [sum(W.get(f, 0)*x for f, x in v.items()) for v in vectors(case, **k)]


def by_table(case, table):
    odds = repairs.expect(table, case['signs'])
    return [odds['line']*near+odds.get(k, 0) for k, near, _ in case['edits']]


def simple(data, table=None):
    print(f'{len(data)} cases of {len({c["function"] for c in data})} functions, {sum(len(c["edits"]) for c in data)/len(data):.0f} edits each')
    show('any order', [rank(c, [0]*len(c['edits'])) for c in data])
    show('blamed lines only', [rank(c, [r[1] for r in c['edits']]) for c in data])
    show('the right kind known', [rank(c, [r[0] in {q[0] for q in c['edits'] if q[2]} for r in c['edits']]) for c in data])
    if table:
        show('the table', [rank(c, by_table(c, table)) for c in data])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', choices=('make', 'learn', 'test'))
    ap.add_argument('out')
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--flags', default='')
    ap.add_argument('--include', action='append', default=[])
    ap.add_argument('--types', default='')
    ap.add_argument('--only', type=Path)
    ap.add_argument('--frame', default='ebp', choices=('ebp', 'esp'))
    ap.add_argument('--each', type=int, default=6, help='spoiled texts of each function')
    ap.add_argument('--most', type=int, default=0, help='functions, drawn at random')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--scratch', default='')
    a = ap.parse_args()
    if a.mode == 'make':
        a.exe, files = a.paths[0], [Path(p) for p in a.paths[1:]]
        a.sha = hashlib.sha256(Path(a.exe).read_bytes()).hexdigest()
        only = set(a.only.read_text('utf-8').split()) if a.only else None
        types = dict(x.split('=') for x in a.types.split(',') if x)
        jobs = [(f, n, a, types) for f in files for n in functions(f.read_bytes().decode('latin1').replace('\r\n', '\n')) if only is None or n in only]
        random.Random(1).shuffle(jobs)
        with multiprocessing.Pool(a.jobs) as pool:
            data = [c for r in pool.imap_unordered(cases, jobs[:a.most or None]) for c in r]
        Path(a.out).write_text(json.dumps(data), 'utf-8')
        return simple(data)
    data = [c for p in a.paths for c in json.loads(Path(p).read_text('utf-8'))]
    if a.mode == 'test':
        space = {}
        exec(Path(a.out).read_text('utf-8'), space)
        return simple(data, space['TABLE'])
    simple(data)
    files = sorted({c['file'] for c in data})
    random.Random(2).shuffle(files)
    for name, k in (('kinds only', dict(signs=False, lines=False)), ('kinds and lines', dict(signs=False)), ('kinds and the difference', dict(lines=False)),
                    ('all learned', {})):
        ranks = []
        for i in range(5):
            held = set(files[i::5])
            W = learn([c for c in data if c['file'] not in held], **k)
            ranks += [rank(c, score(c, W, **k)) for c in data if c['file'] in held]
        show(name+', other files', ranks)
    W = learn(data)
    table = dict(line=round(W['line',], 2), kinds={}, signs={})
    for f, w in sorted(W.items(), key=str):
        if f[0] == 'kinds':
            table['kinds'][f[1]] = round(w, 2)
        elif len(f) == 2 and abs(w) >= .4:                             # small ones change no rank that matters
            table['signs'].setdefault(f[0], {})[f[1]] = round(w, 1)
    note = f'Written by tools/probes/repairs.py from {len(data)} spoiled texts of {len({c["function"] for c in data})} accepted functions. See repairs.py.'
    rows = ''.join(f'    {sign!r}: {odds!r},\n' for sign, odds in table['signs'].items())
    Path(a.out).write_text(f'"""{note}"""\nTABLE = {{\n  \'line\': {table["line"]},\n  \'kinds\': {table["kinds"]!r},\n  \'signs\': {{\n{rows}  }}}}\n', 'utf-8')
    print('written', Path(a.out).stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
