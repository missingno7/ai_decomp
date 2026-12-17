"""Does the batched Watcom compile of matchkit agree with normal builds? Run this before a search is trusted on a new compiler or flags.

  python tools/probes/watcom.py layout   EXE SOURCE.C --flags "-4r -s" --include DIR
      every function: do copies in a batch equal the function in place, and in which layout
  python tools/probes/watcom.py variants EXE SOURCE.C ...
      harmless edits of every function: does each batched version equal its own separate build of the whole file
  python tools/probes/watcom.py refind   EXE SOURCE.C ... --versions 6000
      can the search recover known code? The declarations of a function lose their order and up to 10 places get other texts
      that compile to other code. Then the same without the true text at one place: nothing may be confirmed
  python tools/probes/watcom.py speed    EXE SOURCE.C ... --only FUNCTION
      versions per second with --jobs processes

Work on an exported copy of the source. Nothing is written next to it.
"""
import argparse
import concurrent.futures as cf
import hashlib
import random
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from matchkit.compile import watcom as W                               # noqa: E402
from matchkit.search import driver, template                           # noqa: E402

LOCALS = re.compile(r'(?m)^([ \t]*(?:unsigned |signed )?(?:short|long|int|char) )([\w \t,\n]+);')
SUM = re.compile(r'(?<![\w\])*/%+-] )(?<![\w.>*/%+-])\b([a-z]\w*) \+ ([a-z]\w*)\b(?![\w(\[.*/%-]| [*/%-])')


def mutate(body, rng):
    """One change that keeps the meaning: another order of declarators, or a+b as b+a."""
    lists = [(m, [x.strip() for x in m[2].split(',')]) for m in LOCALS.finditer(body)]
    lists = [(m, names) for m, names in lists if len(names) > 1 and all(re.fullmatch(r'\w+', n) for n in names)]
    sums = [m for m in SUM.finditer(body) if m[1] != m[2]]
    if lists and (not sums or rng.random() < .6):
        m, names = rng.choice(lists)
        new = names[:]
        while new == names:
            rng.shuffle(new)
        return body[:m.start()]+m[1]+', '.join(new)+';'+body[m.end():]
    if sums:
        m = rng.choice(sums)
        return body[:m.start()]+f'{m[2]} + {m[1]}'+body[m.end():]
    return None


def compiler(a):
    return W.Compiler(a.exe, hashlib.sha256(Path(a.exe).read_bytes()).hexdigest(), tuple(a.flags.split()), Path(a.source).name,
                      tuple(a.include), a.scratch)


def problem(a, text, name):
    cc = compiler(a)
    return W.Functions(cc, text, [name], W.compiled_target(cc, text, [name]), a.frame)


def layout(a, text, name):
    try:
        return name, problem(a, text, name).layout
    except ValueError as error:
        return name, 'refused: '+str(error)[:300]


def variants(a, text, name):
    """(name, equal, compared, changed the code, reasons)"""
    try:
        p = problem(a, text, name)
    except ValueError:
        return name, 0, 0, 0, ['refused']
    _, b, e = p.places[name]
    rng, seen = random.Random(name), set()
    for _ in range(60):
        v = mutate(p.source[b:e], rng)
        if v and v != p.source[b:e]:
            seen.add(v)
        if len(seen) >= a.count:
            break
    seen, equal, n, changed, why = sorted(seen), 0, 0, 0, []
    for i, got in p.batch(seen).items():
        obj = p._object(p.full(seen[i]))
        if obj is None:
            why.append('compiles only in the batch')
            continue
        p.real, kept = obj, p.real
        same = p.agrees(got[name], name)
        p.real = kept
        n, equal, changed = n+1, equal+same, changed+(obj.code(name) != kept.code(name))
        if not same:
            why.append('differs')
    return name, equal, n, changed, why


DECLARATION = re.compile(r'[ \t]+(?:(?:unsigned|signed|struct)\s+)*[A-Za-z_]\w*[ \t*]+[\w \t*,\[\]]+;[ \t]*')
ASSIGN = re.compile(r'([ \t]+)([A-Za-z_][\w.>\[\]-]*) ([-+*&|]?)= ([^;{}="?]+);[ \t]*')
SIMPLE = r'[A-Za-z_][\w.]*(?:\[\w+\])?(?:\.\w+)?'


def sites(line, following):
    """[(number of lines, replacement)] for one line. Some change the meaning: a search has to tell them apart by the code."""
    out = []
    for m in re.finditer(rf'(?<![\w\]).>*/%+&|-] )(?<![\w.>])({SIMPLE}) ([<>]=?|\+|==) ({SIMPLE})(?![\w(\[.]| ?[-*/%>.])', line):
        other = {'<': '>', '>': '<', '<=': '>=', '>=': '<='}.get(m[2], m[2])
        out.append((1, line[:m.start()]+f'{m[3]} {other} {m[1]}'+line[m.end():]))
        if m[2] in ('<', '>'):
            out.append((1, line[:m.start()]+f'{m[1]} {m[2]}= {m[3]}'+line[m.end():]))
    m = ASSIGN.fullmatch(line)
    if m:
        if m[3]:
            out.append((1, f'{m[1]}{m[2]} = {m[2]} {m[3]} ({m[4]});'))
        else:
            q = re.fullmatch(r'(.+) ([-+]) (\w+)', m[4])
            if q and re.fullmatch(r'\w+', m[2]) and q[1].count('(') == q[1].count(')') and not re.search(rf'\b{m[2]}\b', q[3]):
                out.append((1, f'{m[1]}{m[2]} = {q[1]};\n{m[1]}{m[2]} {q[2]}= {q[3]};'))
        n = ASSIGN.fullmatch(following)
        if n and n[1] == m[1]:
            out.append((2, following+'\n'+line))
    return out


def puzzle(p, name, rng, places=10):
    """(template, template without one true text, number of choices, number of names) or None"""
    _, b, e = p.places[name]
    body = p.source[b:e]
    lines, k = body.split('\n'), 1
    if '[[' in body or '~~' in body or lines[0].strip() != '{':
        return None
    while k < len(lines) and DECLARATION.fullmatch(lines[k]):
        k += 1
    found, whole = [], lambda i, n, new: '\n'.join([*lines[:i], new, *lines[i+n:]])
    for i in range(k, len(lines)-1):
        before = lines[i-1].strip()
        if '#' in lines[i] or before.endswith(')') or before == 'else':        # a single controlled statement has to stay one
            continue
        found += [(i, n, new) for n, new in sites(lines[i], lines[i+1])]
    found = rng.sample(found, min(len(found), 150))
    got, other = p.evaluate([body, *dict.fromkeys(whole(*x) for x in found)]), {}
    if body not in got:
        return None
    for x in found:
        version = got.get(whole(*x))
        if version and version.key != got[body].key:
            other.setdefault(x[:2], {}).setdefault(version.key, x[2])
    chosen, used = [], set()
    for at in rng.sample(sorted(other), len(other)):
        span = set(range(at[0], at[0]+at[1]))
        if len(chosen) < places and not span & used:
            chosen.append(at)
            used |= span
    names = [x[2] for x in template.items('\n'.join(lines[1:k])+'\n')] if k > 1 else []
    if len(chosen) < 3:
        return None
    drop = rng.choice(chosen)

    def make(without):
        out, i = [lines[0], '<<', *lines[1:k], '>>'] if names else [lines[0]], k
        if names:
            block = [f'    {kind} {d};' for kind, d, _ in template.items('\n'.join(lines[1:k])+'\n')]
            order.shuffle(block)
            out[2:2+k-1] = block
        while i < len(lines):
            at = next((x for x in chosen if x[0] == i), None)
            if at:
                texts = list(other[at].values())[:3]+([] if without == at else ['\n'.join(lines[i:i+at[1]])])
                order.shuffle(texts)
                out.append('[['+'~~'.join(texts)+']]')
                i += at[1]
            else:
                out.append(lines[i])
                i += 1
        return '\n'.join(out)
    order = random.Random(name)
    return make(None), make(drop), len(chosen), len(names)


def refind(a, text):
    cc, rows = compiler(a), []
    for name in a.only or list(W.functions(text)):
        try:
            p = problem(a, text, name)
        except ValueError:
            continue
        size = len(p.target[name].data)
        made = puzzle(p, name, random.Random(name)) if a.least <= size <= a.most else None
        if not made:
            continue
        good, bad, choices, names = made
        args, limits = (cc, text, [name], p.target, a.frame), dict(jobs=a.jobs, versions=a.versions, minutes=a.minutes, first=True)
        x, y = driver.run(W.Functions, args, good, **limits), driver.run(W.Functions, args, bad, **limits)
        rows.append((bool(x.exact), bool(y.exact), bool(y.best)))
        print(f'{name:22} {size:5} B {choices:2} choices {names:2} names   {"FOUND" if x.exact else "missed"} after {x.versions:5}'
              f' in {x.seconds:4.0f} s, best {x.best[0][0].score if x.best else None!s:7.7}'
              f'   control: {"CONFIRMED" if y.exact else "nothing"}, best {y.best[0][0].score if y.best else None!s:7.7}', flush=True)
    print(f'{sum(x for x, *_ in rows)} of {len(rows)} found, {sum(y for _, y, _ in rows)} of {sum(z for *_, z in rows)} controls confirmed')


def speed(a, text, name):
    p = problem(a, text, name)
    body = p.start()
    n = p.most
    while n > 1 and len(p.batch([body]*n)) == n and p.most < n:        # the compiler's limit
        n = p.most
    t = time.perf_counter()
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        done = sum(x is not None for x in ex.map(lambda _: p.compile(p.unit([(i, W.sections(body, [name])) for i in range(n)]))[0],
                                                 range(3*a.jobs)))
    return name, n, done*n/(time.perf_counter()-t)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', choices=('layout', 'variants', 'refind', 'speed'))
    ap.add_argument('exe')
    ap.add_argument('source')
    ap.add_argument('--flags', default='', help='write --flags="-4r -s"')
    ap.add_argument('--include', action='append', default=[])
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--count', type=int, default=6, help='variants for each function')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--frame', default='ebp', choices=('ebp', 'esp'))
    ap.add_argument('--versions', type=int, default=6000)
    ap.add_argument('--minutes', type=float, default=2)
    ap.add_argument('--least', type=int, default=150, help='size in bytes')
    ap.add_argument('--most', type=int, default=6000)
    ap.add_argument('--scratch', default='')
    a = ap.parse_args()
    text = Path(a.source).read_bytes().decode('latin1').replace('\r\n', '\n')
    names = a.only or list(W.functions(text))
    if a.mode == 'refind':
        refind(a, text)
        sys.exit()
    if a.mode == 'speed':
        for n in names:
            print('%s: %d copies in one file, %.0f versions/s' % speed(a, text, n))
        sys.exit()
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(lambda n: globals()[a.mode](a, text, n), names))
    if a.mode == 'layout':
        for kind in ('beside', 'instead'):
            print(kind, sum(k == kind for _, k in rows), 'of', len(rows))
        for n, k in rows:
            if k.startswith('refused'):
                print(' ', n, k)
    else:
        print(sum(r[1] for r in rows), 'of', sum(r[2] for r in rows), 'equal,', sum(r[3] for r in rows), 'of them changed the code')
        for n, _, _, _, why in rows:
            if why:
                print(' ', n, why)
