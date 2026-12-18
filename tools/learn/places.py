"""The wrong places of a draft, as a small model sees them and as the permuter uses its guesses. Experimental, see docs/research.md.

  python tools/learn/places.py make  CASES/cases.json OUT.jsonl [--each 22] [--without NAMES.txt] [--real NAMES.txt]
      training examples from the functions of the exported tree: each is broken by one to four edits, and every place where its code then
      differs becomes an example. --without: functions to leave out, such as those of a benchmark. --real: cases whose draft may be used too
  python tools/learn/places.py ask   CASES/cases.json RESULT.json OUT.json
      the wrong places of the best text and of the draft, for every case that RESULT (of history.py run) did not solve
  python tools/learn/places.py take  CASES/cases.json RESULT.json ANSWERS.json OUT.json [--seconds 40]
      compile the guesses, climb from the best four, and count. ANSWERS: {"rows": the rows of ask with "out": [text]}; without rows it is
      the control, the same time for the search alone

CASES is what tools/probes/history.py make writes. A place is the smallest run of statements that holds the source lines of a stretch of
differing instructions, found with the line numbers of -d1. Its example is

    header, the body with <<<the statements>>>, ###, our instructions (-) and the original's (+) with some around them, ###   ->   the right statements

Watcom only. train.py and guess.py need a GPU; this file does not.
"""
import argparse
import collections
import difflib
import json
import multiprocessing
import random
import re
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'probes'))
import history                                                         # noqa: E402
from matchkit.compile import watcom                                    # noqa: E402
from matchkit.compile.repairs_watcom import TABLE                      # noqa: E402
from matchkit.compile.source import functions                          # noqa: E402
from matchkit.search import auto, driver, wild                         # noqa: E402
from matchkit.search.csyntax import Parser, strip_comments             # noqa: E402
from matchkit.search.sweep import Sweep                                # noqa: E402
from matchkit.search.template import Template                          # noqa: E402
from matchkit.x86 import score                                         # noqa: E402
from matchkit.x86.code import filler_after, same_reference             # noqa: E402

SHORT = (('dword ptr ', 'd'), ('word ptr ', 'w'), ('byte ptr ', 'b'), (' + ', '+'), (' - ', '-'), (', ', ','))


def listing(code, frame):
    """One line for each instruction: name, operands with stack homes as L<distance>, and what it refers to"""
    refs, out, at = dict(code.refs), [], 0
    for i in score.decode(code.data, frame):
        ref = next((refs[k] for k in range(at, at+i.size) if k in refs), None)
        text = i.operands.replace('slot', 'L'+'_'.join(f'{h:x}' for h in i.homes)) if i.homes else i.operands
        for old, new in SHORT:
            text = text.replace(old, new)
        more = '' if ref is None else f' {ref[1]}'+(f'+{ref[2]}' if len(ref) > 2 and isinstance(ref[2], int) and 0 < ref[2] < 1 << 20 else '')
        out.append(f'{i.name} {text}{more}'.strip())
        at += i.size
    return out


def compiled(p, name, body):
    """(Code, [(offset, line of the body from 0)]) of this body in its file. The copies of a batch have no line numbers on 10.6 and 11.0."""
    first, (_, b, e) = 30000, p.places[name]
    data, _ = replace(p.compile, flags=(*p.compile.flags, '-d1'))(f'{p.source[:b]}\n#line {first}\n{body}\n#line 1\n{p.source[e:]}')
    obj = watcom.Object(data) if data else None
    if not obj or not obj.find(name):
        return None, None
    seg, start = obj.find(name)
    code, want = p.code(obj, name), p.target[name]
    n = len(want.data) if code.data[:len(want.data)] == want.data else len(code.data)
    n -= filler_after(code.data[:n])
    rows = sorted((off-start, line-first) for s, off, line in obj.mod.lines if s == seg and off >= start)
    return watcom.Code(code.data[:n], tuple(r for r in code.refs if r[0] < n), code.unknown), rows


def stretches(want, got, frame):
    """([[l, r, u, v]], instructions of both): l:r of the original stand where u:v of ours do. Other instructions and references; if there are
    none, other registers."""
    a, b, hard, soft = score.decode(want.data, frame), score.decode(got.data, frame), [], []
    at = [[0], [0]]
    for rows, offsets in ((a, at[0]), (b, at[1])):
        for i in rows:
            offsets.append(offsets[-1]+i.size)
    refs = dict(want.refs), dict(got.refs)
    for op, l, r, u, v in difflib.SequenceMatcher(None, score.shapes(want.data, frame), score.shapes(got.data, frame), autojunk=False).get_opcodes():
        if op != 'equal':
            hard.append([l, r, u, v])
            continue
        for k in range(r-l):
            x, y = ([refs[s][q] for q in range(at[s][i+k], at[s][i+k+1]) if q in refs[s]] for s, i in ((0, l), (1, u)))
            if len(x) != len(y) or not all(same_reference(m, n) for m, n in zip(x, y)):
                hard.append([l+k, l+k+1, u+k, u+k+1])
            elif a[l+k].operands != b[u+k].operands:
                soft.append([l+k, l+k+1, u+k, u+k+1])
    out = []
    for c in sorted(hard) or soft:
        if out and c[0]-out[-1][1] < 3 and c[2]-out[-1][3] < 3:
            out[-1][1], out[-1][3] = c[1], c[3]
        else:
            out.append(list(c))
    return out, at[1]


def statements(body, tree, lines, wide=0):
    """(start, end) of the fewest statements of one block that hold these lines, with `wide` neighbours on each side"""
    at = [0, *(m.end() for m in re.finditer('\n', body))]
    lo, hi = (max(0, min(x, len(at)-1)) for x in (min(lines), max(lines)))
    x, y, best = at[lo], at[hi+1] if hi+1 < len(at) else len(body), None
    for b in tree.walk():
        ss = [s for s in b.c if s.k != 'decl'] if b.k == 'block' else []
        k = [i for i, s in enumerate(ss) if s.a < y and s.b > x]
        if k and b.a <= x:
            c = ss[max(0, k[0]-wide)].a, ss[min(len(ss)-1, k[-1]+wide)].b
            if best is None or c[1]-c[0] < best[1]-best[0]:
                best = c
    return best


def places(p, name, body, types, most=8, wide=0):
    """[{a, b, asm}] of this body, the largest difference first. None: it does not compile."""
    got, rows = compiled(p, name, body)
    if not got:
        return None
    try:
        tree = Parser(body, types).block()
    except (ValueError, IndexError):
        return None
    found, at = stretches(p.target[name], got, p.frame)
    ours, theirs, out = listing(got, p.frame), listing(p.target[name], p.frame), []

    def line(k):
        offset = at[min(k, len(at)-2)] if len(at) > 1 else 0
        return next((n for q, n in reversed(rows) if q <= offset), 0)
    for l, r, u, v in found[:40]:
        s = statements(body, tree, {line(k) for k in (range(u, v) if v > u else (max(0, u-1), u))}, wide)
        if not s or s[1]-s[0] > 900:
            continue
        asm = [' '+x for x in ours[max(0, u-5):u]]+['-'+x for x in ours[u:v][:40]]+['+'+x for x in theirs[l:r][:60]]+[' '+x for x in ours[v:v+4]]
        inside = next((h for h in out if h['a'] <= s[0] and h['b'] >= s[1]), None)
        if inside:
            inside['asm'] += ['...', *asm] if len(inside['asm']) < 90 else []
        else:
            out.append(dict(a=s[0], b=s[1], asm=asm, size=r-l+v-u))
    return sorted(out, key=lambda h: -h['size'])[:most]


def prompt(head, body, place):
    before, after = body[:place['a']].split('\n'), body[place['b']:].split('\n')[:12]
    before = before if len(before) <= 34 else [*before[:8], '...', *before[-24:]]
    return '{}\n{}<<<{}>>>{}\n###\n{}\n###\n'.format(head.strip(), '\n'.join(before), body[place['a']:place['b']], '\n'.join(after), '\n'.join(place['asm'][:110]))


# -------------------------------------------------------------------- one case
def setup(case, cfg):
    cfg = {**cfg, **case.get('cfg', {})}
    watcom.Functions.table = TABLE
    args = history.problem(case, cfg)
    p, name = watcom.Functions(*args), case['function']
    a, b, e = p.places[name]
    return cfg, args, p, name, p.source[a:b], strip_comments(p.source[b:e])


def writer(cfg):
    return lambda text, full=True: auto.template(text, cfg['types'], full, cfg['alike'])


def plain(text, write):
    """The layout that the template writer gives every text, so the same statement has the same characters"""
    T = Template(write(text))
    return T.express(T.first(), random.Random(1))[0]


def renamed(draft, right, types):
    """The draft with the names that the same locals have in the right text"""
    def words(t):
        return re.findall(r'[A-Za-z_]\w*|\S', t)

    def local(t):
        return {it.op[0] for n in Parser(t, types).block().walk() if n.k == 'decl' for it in n.c}
    try:
        la, lb = local(draft), local(right)
    except (ValueError, IndexError):
        return draft
    a, b, votes = words(draft), words(right), collections.Counter()
    m = difflib.SequenceMatcher(None, ['L' if x in la else x for x in a], ['L' if x in lb else x for x in b], autojunk=False)
    for i, j, n in m.get_matching_blocks():
        votes.update((a[i+k], b[j+k]) for k in range(n) if a[i+k] in la and b[j+k] in lb)
    to, used = {}, set()
    for (x, y), _ in votes.most_common():
        if x not in to and y not in used:
            to[x] = y
            used.add(y)
    to.update({x: x+'_o' for x in la-to.keys() if x in used})
    if not to:
        return draft
    return re.sub(r'(?<![\w.>])(?:'+'|'.join(sorted(map(re.escape, to), key=len, reverse=True))+r')\b', lambda m: to[m[0]], draft)


def broken(body, cfg, rng, known):
    """The body after one to four edits of the template or of wild.py"""
    text = body
    for _ in range(rng.choice((1, 1, 2, 2, 3, 4))):
        try:
            if rng.random() < .45:
                T = Template(writer(cfg)(text))
                S = Sweep(T, rng.randrange(1 << 30))
                S.base, kinds = T.first(), collections.defaultdict(list)
                for e in S.edits():
                    kinds[T.kind[e[0]]].append(e)
                g = S.apply((rng.choice(kinds[rng.choice(sorted(kinds, key=str))]),)) if kinds else None
                text = T.express(g, S.rng)[0] if g else text
            else:
                kinds = collections.defaultdict(list)
                for kind, parts in wild.edits(text, cfg['types'], known):
                    kinds[kind].append(parts)
                for kind in ('callee', 'field', 'name'):               # there are too many of these
                    if kind in kinds and rng.random() < .5:
                        del kinds[kind]
                text = wild.put(text, rng.choice(kinds[rng.choice(sorted(kinds))])) if kinds else text
        except (ValueError, IndexError):
            continue
    return text


def examples(job):
    """([{function, source, kind, prompt, answer}], why others were left out)"""
    cfg, case, each = job
    out, why, rng = [], collections.Counter(), random.Random(f"{case['function']}{each}")
    try:
        cfg, args, p, name, head, body = setup(case, cfg)
        write, known = writer(cfg), wild.clues(p.source, {}, head)
        right = plain(body, write)
        drafts = [('real', renamed(strip_comments(case['before']), body, cfg['types']))] if case.get('before') else []
        drafts += [('made', broken(body, cfg, rng, known)) for _ in range(2*each)]
    except (ValueError, KeyError, IndexError, OSError) as error:
        return [], collections.Counter({f'{type(error).__name__}: {error}'[:60]: 1})
    for kind, text in drafts:
        if len(out) >= each+8:
            break
        try:
            text = plain(text[text.index('{'):], write)
        except (ValueError, IndexError):
            why['not readable'] += 1
            continue
        found = places(p, name, text, cfg['types']) if text != right else []
        if not found:
            why['does not compile' if found is None else 'no place'] += 1
            continue
        for place in found:
            new = answer(text, right, place)
            if new is None or new.strip() == text[place['a']:place['b']].strip() or len(new) > 1000:
                why['the change is elsewhere'] += 1
                continue
            out.append(dict(function=name, source=case['source'], kind=kind, prompt=prompt(head, text, place), answer=new))
    return out, why


def answer(text, right, place):
    """What stands in the right text where the place is in this one, or None when a difference of the texts reaches out of it"""
    a, b = text.split('\n'), right.split('\n')
    first, last = text.count('\n', 0, place['a']), text.count('\n', 0, place['b'])
    start = [0]
    for line in a:
        start.append(start[-1]+len(line)+1)
    x = y = None
    hit = False
    for op, i, j, u, v in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            x = u+first-i if i <= first < j else x
            y = v-(j-last) if i <= last < j else y
        else:
            x = u if first == i else x
            y = v-1 if last == j-1 and i <= last else y
            hit |= i <= last and max(j, i+1) > first
    if x is None or y is None or y < x or not hit or text[start[first]:place['a']].strip():
        return None
    at = [0]
    for line in b:
        at.append(at[-1]+len(line)+1)
    new, tail = right[at[x]+place['a']-start[first]:at[y+1]-1], text[place['b']:start[last+1]-1]
    return new[:-len(tail)] if tail and new.endswith(tail) else new


# -------------------------------------------------------------------- with the permuter
def ask(job):
    row, case, cfg = job
    out, seen = [], set()
    try:
        cfg, args, p, name, head, _ = setup(case, cfg)
        for text in dict.fromkeys(t for t in (row.get('text'), case['before']) if t):
            text = strip_comments(text)
            cut = text.index('{')
            body = plain(text[cut:], writer(cfg))
            for wide in (0, 1):
                for place in places(p, name, body, cfg['types'], 5, wide) or ():
                    q = prompt(text[:cut].strip() or head, body, place)
                    if q not in seen:
                        seen.add(q)
                        out.append(dict(function=name, head=text[:cut], before=body[:place['a']], body=body[place['a']:place['b']], after=body[place['b']:], prompt=q))
    except (ValueError, KeyError, IndexError, OSError):
        pass
    return out[:18]


def take(job):
    row, answers, case, cfg, seconds = job
    out = dict(function=row['function'], solved=False, guesses=sum(len(q.get('out', ())) for q in answers))
    try:
        cfg, args, p, name, _, _ = setup(case, cfg)
        texts = list(dict.fromkeys(q['head']+q['before']+o.split('###')[0].rstrip()+q['after'] for q in answers for o in q.get('out', ())
                                   if o.split('###')[0].strip() != q['body'].strip()))
        got = p.evaluate(texts) if texts else {}
        rows = sorted((got[t].score, t) for t in texts if t in got)
        out.update(distinct=len(texts), compiled=len(got), best=rows[0][0] if rows else None)
        exact = next((t for s, t in rows if not s and p.confirm(t) is None), None)
        starts, keys = [], set()
        for s, t in rows:                                              # the best four with different code
            if got[t].key not in keys and len(starts) < 4:
                keys.add(got[t].key)
                starts.append(t)
        starts = starts or [case['before'], row.get('text') or case['before']]      # the control
        for t in () if exact else starts:
            r = driver.climb(watcom.Functions, args, t, writer(cfg), seconds/len(starts)/60, cfg['types'], jobs=1, seed=7)
            if r.exact:
                exact = r.exact[0][0]
                break
        out.update(solved=bool(exact), text=exact or '', by='' if not exact else 'guess' if exact in got else 'guess and climb' if texts else 'climb')
    except (ValueError, KeyError, IndexError, OSError) as error:
        out['error'] = f'{type(error).__name__}: {error}'[:120]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', choices=('make', 'ask', 'take'))
    ap.add_argument('cases')
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--each', type=int, default=22, help='examples of each function')
    ap.add_argument('--without', type=Path, help='names of functions to leave out')
    ap.add_argument('--real', type=Path, help='names of cases whose draft is an example too')
    ap.add_argument('--seconds', type=float, default=40)
    ap.add_argument('--jobs', type=int, default=8)
    a = ap.parse_args()
    data = json.loads(Path(a.cases).read_text('utf-8'))
    cfg, by = data['config'], {c['function']: c for c in data['cases']}
    with multiprocessing.Pool(a.jobs, maxtasksperchild=20) as pool:
        if a.mode == 'make':
            names = [set(f.read_text('utf-8').split()) if f else set() for f in (a.without, a.real)]
            tree, tools, jobs = Path(cfg['folder'])/'tree', {c['source']: c.get('cfg', {}) for c in data['cases']}, []
            for path in sorted((tree/'src').rglob('*.[cC]')):
                source = path.relative_to(tree).as_posix()
                try:
                    found = functions(history.read(path))
                except ValueError:
                    continue
                jobs += [(cfg, dict(function=f, source=source, cfg=tools.get(source, {}), before=by[f]['before'] if f in names[1] and f in by else None), a.each)
                         for f in found if f not in names[0]]
            random.Random(1).shuffle(jobs)
            why, n = collections.Counter(), 0
            with open(a.paths[0], 'w', encoding='utf-8') as out:
                for rows, w in pool.imap_unordered(examples, jobs, chunksize=1):
                    why += w
                    n += len(rows)
                    out.writelines(json.dumps(r)+'\n' for r in rows)
            return print(f'{n} examples of {len(jobs)} functions. Left out: {dict(why.most_common(6))}')
        best = {}
        for r in json.loads(Path(a.paths[0]).read_text('utf-8')):
            if r['function'] not in best or r['solved'] > best[r['function']]['solved']:
                best[r['function']] = r
        todo = [r for r in best.values() if not r['solved'] and r['function'] in by]
        if a.mode == 'ask':
            rows = [q for x in pool.imap_unordered(ask, [(r, by[r['function']], cfg) for r in todo], chunksize=1) for q in x]
            Path(a.paths[1]).write_text(json.dumps(rows), 'utf-8')
            return print(f"{len(rows)} places of {len({q['function'] for q in rows})} of {len(todo)} functions")
        answers = collections.defaultdict(list)
        for q in json.loads(Path(a.paths[1]).read_text('utf-8'))['rows']:
            answers[q['function']].append(q)
        rows = pool.map(take, [(r, answers[r['function']], by[r['function']], cfg, a.seconds) for r in todo], chunksize=1)
    Path(a.paths[2]).write_text(json.dumps(rows), 'utf-8')
    won, n = [r for r in rows if r['solved']], sum(r['guesses'] for r in rows)
    print(f"{len(rows)} open functions: {len(won)} solved, {sum(r['by'] == 'guess' for r in won)} of them by a guess alone. {n} guesses, "
          f"{sum(r.get('compiled', 0) for r in rows)} compiled, errors {sum('error' in r for r in rows)}")


if __name__ == '__main__':
    main()
