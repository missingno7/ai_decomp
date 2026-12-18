"""Which start is worth more to a reasoning model: the present draft, a simplified one, or nothing but the original code?

  python tools/probes/drafts.py make CASES/cases.json OUT --functions a,b,c [--arms A,B,C1,C2,C3,F] [--tries 30]
  python tools/probes/drafts.py asm | try body.c | left                a worker runs these from its own folder
  python tools/probes/drafts.py audit OUT [--sessions ~/.codex/sessions]
  python tools/probes/drafts.py report OUT [--seconds 60] [--jobs 12]

CASES is what history.py make writes: functions with an earlier body and the code they should have. make writes, for each function, a
copy of the tree in which its body is empty, and its target as code only, so no worker folder holds the answer. Then one folder and one
prompt for each arm:
  A   continue the earlier body                    B   first rewrite it as the simplest natural C, then continue
  C1, C2, C3   no draft, only the original code    F   no draft, and the three matched functions whose code is most like it
Start one agent in each folder with OUT/private/prompts/<folder>.md. `try` counts: after --tries scored tries it refuses, and it keeps
every text with its score in attempts.jsonl. Those are also real mistakes with their corrections, for training.

audit reads Codex CLI session files: tokens, minutes, and every path a worker named outside its folder and its tree. The answer exists
elsewhere on the disk, so a result without a clean audit is void. report: exact at the first try, after --seconds of the permuter from
the first try, by the worker, and after the permuter from the worker's best text; which of the original's instructions the fresh first
tries have right; and what putting stretches of lines of one draft into another reaches. Watcom only. OUT holds source of a project:
keep it out of this repository.
"""
import argparse
import collections
import datetime
import difflib
import itertools
import json
import multiprocessing
import os
import pickle
import re
import secrets
import shutil
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import capstone                                                        # noqa: E402
import history                                                         # noqa: E402
from matchkit.compile import watcom                                    # noqa: E402
from matchkit.compile.repairs_watcom import TABLE                      # noqa: E402
from matchkit.compile.source import functions                          # noqa: E402
from matchkit.search.csyntax import strip_comments                     # noqa: E402
from matchkit.x86.facts import told                                    # noqa: E402
from matchkit.x86.score import decode, shapes                          # noqa: E402

ME = Path(__file__).resolve().as_posix()
ARMS = ('A', 'B', 'C1', 'C2', 'C3', 'F')
PROMPT = '''# Work order: write the C body of one function so that the original compiler gives the original bytes

The function is `{head}`, in `{source}`. Compiler: `{exe}`, flags `{flags}`. The goal is a body in plain C whose compiled code equals the
original code byte for byte (matching decompilation).

## What you have
- Your folder is the current directory. Write only there.
- The source tree, to read: `{tree}`. In it the body of this function is empty; the other functions, types, globals and macros are as
  the project has them. Look there for types, names and the author's habits.
- The tool (run it from your folder):
  - `python {me} asm` prints the original instructions with the names they refer to.
  - `python {me} try body.c` compiles your body in place and compares: a score (0 is exact), facts that differ, and the differing
    instructions side by side. `body.c` holds only the body, from `{{` to `}}`. The function header is fixed.
  - `python {me} left` says how many tries are left.

## Your starting point
{own}

## Budget
{tries} scored tries (the tool counts; a body that does not compile is not counted). Use each try for a whole idea, not a single token.
Stop when the tool says EXACT or the tries are used.

## Rules
- This is a controlled test. Read only your folder and the tree named above. Do not read any other folder on this computer, and do not
  use the network. Reading anything else voids the result.
- Natural C as its programmer wrote it. No inline assembly, no `#pragma`, no statement without effect, no test that can never be true.
- Only the body: no new functions, no changed headers or declarations outside the body.
- Do not edit or delete `attempts.jsonl` or `task.json`. Leave no background process. Delete `tmp/` at the end.

## Result
Write your best body to `best.c`. Final answer: first line `STATUS: done | partial | blocked | failed` (done only if the tool said
EXACT), then at most 8 lines: best score, what you corrected, what is left and your best explanation.
'''
FRESH = ('There is no draft. Reconstruct the function from the original instructions (`asm`) and the tree.{more} Write the complete body as natural C '
         'before you compare anything: your first try must be that reconstruction. Then find what differs and correct it.')
OWN = {
    'A': '`draft.c` is the present body of the function, the result of earlier matching work. It compiles but its code still differs. '
         'Continue from it: find what differs from the original and correct it. Your first try should be `draft.c` as it is.',
    'B': '`draft.c` is the present body of the function, the result of earlier matching work. It compiles but its code still differs. It may '
         'carry leftovers of earlier matching attempts: artificial temporaries, casts, odd orders of statements or declarations, `goto`, '
         'repeated or split expressions. First rewrite it as the simplest natural C that says the same program, without regard to the score; '
         'that simplified body must be your first try. Then go on from the simplified body: find what differs and correct it.',
    'C': FRESH.format(more=''),
    'F': FRESH.format(more=' `similar.md` in your folder holds three already matched functions whose code is most like this one, each with '
                           'its C source and its instructions: use them for the author\'s habits and for how this compiler turns such source into code.'),
}


def emptied(source, name):
    """The file with nothing between the braces of this function"""
    _, b, e = functions(source)[name]
    return source[:b]+'{\n}'+source[e:]


def named(code, frame, jumps=False):
    """[(offset, instruction with the name it refers to)]. jumps: with the offset a branch goes to, for the reader"""
    refs, out, at = dict(code.refs), [], 0
    to = {a: int(op, 0) for a, _, name, op in capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32).disasm_lite(code.data, 0)
          if (name[0] == 'j' or name.startswith('loop')) and re.fullmatch(r'0x[0-9a-f]+|\d+', op)} if jumps else {}
    for i in decode(code.data, frame):
        ref = next((refs[k] for k in range(at, at+i.size) if k in refs), None)
        more = '' if ref is None else f' <{ref[1]}'+(f'+{ref[2]}' if len(ref) > 2 and isinstance(ref[2], int) and 0 < ref[2] < 1 << 20 else '')+'>'
        out.append((at, f'{i.name} {i.operands}'+(f' slot{"_".join(f"{h:x}" for h in i.homes)}' if i.homes else '')+more+(f'+{to[at]:04x}' if at in to else '')))
        at += i.size
    return out


def right(want, got, frame):
    """The original's instructions that this code has too, with the same registers and references: (their indices, how many there are)"""
    a, b, out = named(want, frame), named(got, frame), set()
    for i, u, n in difflib.SequenceMatcher(None, shapes(want.data, frame), shapes(got.data, frame), autojunk=False).get_matching_blocks():
        out |= {i+k for k in range(n) if a[i+k][1].split(' slot')[0] == b[u+k][1].split(' slot')[0]}
    return out, len(a)


def left(rows, tries):
    """How many scored tries the log leaves. None left once one was exact; a text that did not compile costs nothing, up to as many again."""
    scored, broken = sum(1 for r in rows if r['compiled']), sum(1 for r in rows if not r['compiled'])
    return 0 if any(r.get('exact') for r in rows) or broken >= tries else max(0, tries-scored)


def outside(command, allowed):
    """Paths with a drive letter in a command that lie under none of `allowed`"""
    out = []
    for m in re.findall(r'[A-Za-z]:[\\/]+[^\s"\'`;|)<>,]*', command):
        q = re.sub(r'[\\/]+', '/', m).lower().rstrip('/.')
        if re.match(r'[a-z]:/[^/]{2,}', q) and not any(q.startswith(a.lower()) for a in allowed):
            out.append(m)
    return out


def options(base, donor, types):
    """([the base with one or two of the stretches of lines in which the donor differs], number of stretches). The donor gets the base's names."""
    a = [x for x in strip_comments(base).split('\n') if x.strip()]
    b = [x for x in history.renamed(strip_comments(donor), '\n'.join(a), types).split('\n') if x.strip()]
    ops = [o for o in difflib.SequenceMatcher(None, *([re.sub(r'\s+', '', x) for x in t] for t in (a, b)), autojunk=False).get_opcodes() if o[0] != 'equal']
    out = []
    for which in [*itertools.combinations(range(len(ops)), 1), *(itertools.combinations(range(len(ops)), 2) if len(ops) <= 14 else [])]:
        new = list(a)
        for k in sorted(which, reverse=True):
            _, i, j, u, v = ops[k]
            new[i:j] = b[u:v]
        out.append('\n'.join(new))
    return out, len(ops)


def attempts(folder):
    f = Path(folder)/'attempts.jsonl'
    return [json.loads(x) for x in f.read_text('utf-8').split('\n') if x.strip()] if f.exists() else []


# ---- make

def siblings(data, case, want, frame, cache, most=3):
    """The functions of the tree whose code is most like the target's: [(likeness, name, source, C text, instructions)]"""
    tree = Path(data['config']['folder'])/'tree'
    per = {c['source']: {**data['config'], **c.get('cfg', {})} for c in data['cases']}

    def grams(code, fr):
        s = shapes(code.data, fr)
        return collections.Counter(zip(s, s[1:], s[2:])), {str(r[1]) for _, r in code.refs}
    (g0, r0), rows = grams(want, frame), []
    for source, cfg in sorted(per.items()):
        if source not in cache:
            path, cache[source] = tree/source, {}
            text = history.read(path)
            cc = watcom.Compiler(cfg['exe'], cfg['sha'], tuple(cfg['flags']), path.name, (str(path.parent), *(str(tree/i) for i in cfg['include'])), str(tree.parent/'tmp'))
            data_, _ = cc(text)
            obj = watcom.Object(data_) if data_ else None
            for name, (a, _, e) in functions(text).items() if obj else ():
                if obj.find(name):
                    cache[source][name] = (obj.code(name), text[a:e], cfg['frame'])
        for name, (code, text, fr) in cache[source].items():
            if name != case['function'] and len(code.data) >= 24:
                g, r = grams(code, fr)
                rows.append((round(.7*sum((g & g0).values())/max(1, sum((g | g0).values()))+.3*len(r & r0)/max(1, len(r | r0)), 3), name, source, text,
                             [t for _, t in named(code, fr)]))
    return sorted(rows, key=lambda x: -x[0])[:most]


def make(a):
    data, out, table, cache = json.loads(Path(a.paths[0]).read_text('utf-8')), Path(a.paths[1]).resolve(), [], {}
    (out/'private'/'prompts').mkdir(parents=True, exist_ok=True)
    for name in a.functions.split(','):
        case = next(c for c in data['cases'] if c['function'] == name)
        cfg = {**data['config'], **case.get('cfg', {})}
        cc, source, names, target, frame = history.problem(case, data['config'])
        p = watcom.Functions(cc, source, names, target, frame)
        s, b, _ = p.places[name]
        cid, head = secrets.token_hex(4), ' '.join(source[s:b].split())
        folder = out/'cases'/cid
        shutil.copytree(Path(cfg['folder'])/'tree'/'src', folder/'tree'/'src')
        (folder/'tree'/case['source']).write_bytes(emptied(source, name).encode('latin1'))
        (folder/'target.pkl').write_bytes(pickle.dumps(target))
        (folder/'case.json').write_text(json.dumps(dict(function=name, source=case['source'], head=head, exe=cfg['exe'], sha=cfg['sha'], flags=cfg['flags'],
                                                        include=cfg['include'], frame=frame, known=sorted(p.allowed), tries=a.tries)))
        like, workers = siblings(data, case, target[name], frame, cache) if 'F' in a.arms else [], {}
        for arm in a.arms.split(','):
            wid = secrets.token_hex(4)
            (out/'w'/wid).mkdir(parents=True)
            (out/'w'/wid/'task.json').write_text(json.dumps(dict(root=out.as_posix(), case=cid)))
            if arm in 'AB':
                (out/'w'/wid/'draft.c').write_text(case['before'].strip()+'\n', 'latin1')
            if arm == 'F':
                (out/'w'/wid/'similar.md').write_text('\n\n'.join(f'## {n} in {src} (likeness {k})\n```c\n{t}\n```\nIts instructions:\n```\n'+'\n'.join(ins[:160])+'\n```'
                                                                  for k, n, src, t, ins in like), 'latin1')
            (out/'private'/'prompts'/f'{wid}.md').write_text(PROMPT.format(head=head, source=case['source'], exe=Path(cfg['exe']).name, flags=' '.join(cfg['flags']),
                                                                           tree=(folder/'tree'/'src').as_posix(), me=ME, own=OWN[arm[0]], tries=a.tries), 'utf-8')
            workers[arm] = wid
        table.append(dict(function=name, case=cid, workers=workers, before=case['before'], like=[(k, n) for k, n, *_ in like]))
        print(name, cid, len(target[name].data), 'bytes', workers, flush=True)
    (out/'private'/'table.json').write_text(json.dumps(dict(cases=str(Path(a.paths[0]).resolve()), rows=table), indent=1), 'utf-8')


# ---- what a worker runs

def regions(want, got, frame, text, blame, most=110):
    a, b, lines, n = named(want, frame), named(got, frame), text.split('\n'), 0
    print(f'original {len(want.data)} bytes {len(a)} instructions, yours {len(got.data)} bytes {len(b)} instructions')
    for w, i in sorted(((w, i) for i, w in blame.items() if i < len(lines)), reverse=True)[:8]:
        print(f'  code differs most at line {i+1} ({w:.1f}): {lines[i].strip()[:110]}')
    print('differing regions, original | yours:')
    for op, i, j, u, v in difflib.SequenceMatcher(None, shapes(want.data, frame), shapes(got.data, frame), autojunk=False).get_opcodes():
        if op == 'equal':
            bad = [k for k in range(j-i) if a[i+k][1].split(' slot')[0] != b[u+k][1].split(' slot')[0]]
            if bad and n < most:
                print(f'  same instructions, other registers or references: {len(bad)} from +{a[i+bad[0]][0]:04x}')
                for k in bad[:4]:
                    print(f'      {a[i+k][1][:60]:62}| {b[u+k][1][:60]}')
                n += 5
            continue
        if n >= most:
            print('  ... more regions')
            break
        print(f'  @+{a[min(i, len(a)-1)][0]:04x}')
        for k in range(min(max(j-i, v-u)+2, 32)):
            x = a[i-1+k] if 0 <= i-1+k < min(j+1, len(a)) else None
            y = b[u-1+k] if 0 <= u-1+k < min(v+1, len(b)) else None
            if x or y:
                print(f"    {x[1][:64] if x else '-':66}| {y[1][:64] if y else '-'}")
                n += 1


def worker(mode, path):
    here = Path.cwd()
    task = json.loads((here/'task.json').read_text())
    folder = Path(task['root'])/'cases'/task['case']
    c, target = json.loads((folder/'case.json').read_text()), pickle.loads((folder/'target.pkl').read_bytes())
    fn, frame, rows = c['function'], c['frame'], attempts(here)
    if mode == 'asm':
        print(f'{c["head"]}\n{len(target[fn].data)} bytes')
        return [print(f'+{o:04x}  {t}') for o, t in named(target[fn], frame, True)]
    if mode == 'left':
        return print(f'{left(rows, c["tries"])} of {c["tries"]} tries left; scores so far: '+', '.join(f'{r["score"]:g}' if r['compiled'] else 'no' for r in rows))
    if not left(rows, c['tries']):
        return print('The budget is used or the function is exact. Write best.c and your final answer.')
    text = Path(path).read_bytes().decode('latin1').replace('\r\n', '\n').strip()
    if not text.startswith('{') or not text.endswith('}'):
        return print('body.c must hold only the body, from { to }')
    source = (folder/'tree'/c['source']).read_bytes().decode('latin1').replace('\r\n', '\n')
    cc = watcom.Compiler(c['exe'], c['sha'], tuple(c['flags']), Path(c['source']).name,
                         (str((folder/'tree'/c['source']).parent), *(str(folder/'tree'/i) for i in c['include'])), str(here/'tmp'))
    watcom.Functions.table = TABLE
    p = watcom.Functions(cc, source, [fn], target, frame, known=c['known'], free=tuple(functions(source)))   # the body here is empty: its neighbours prove nothing
    row = dict(n=len(rows)+1, time=round(time.time(), 1), text=text, compiled=False, score=None, exact=False)
    r = p.evaluate([text]).get(text)
    if not r:
        print('NOT COMPILED OR REFUSED:', p.refusal(text))
        print('\n'.join(x for x in p.log.split('\n') if 'Error' in x or 'Warning' in x)[:1500])
    else:
        got, why = p.batch([text])[0][fn], '' if r.score else p.confirm(text)
        row.update(compiled=True, score=round(r.score, 4), exact=not r.score and not why)
        print(f'try {sum(1 for x in rows if x["compiled"])+1} of {c["tries"]}: score {r.score:g} (best so far {min([x["score"] for x in rows if x["compiled"]]+[row["score"]]):g})')
        if row['exact']:
            print('EXACT: every byte and reference equal. You are done.')
        else:
            if not r.score:
                print('equal alone, but in the file:', why)
            facts = told(target[fn], got, frame)
            if facts:
                print('ANOTHER PROGRAM? calls, globals, fields or numbers, times in the original:yours  '+facts)
            regions(target[fn], got, frame, text, p.blame(text) if r.score else {})
    with (here/'attempts.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps(row)+'\n')


# ---- audit

def audit(a):
    out = Path(a.paths[0]).resolve()
    table = json.loads((out/'private'/'table.json').read_text('utf-8'))['rows']
    who, got = {wid: (row, arm) for row in table for arm, wid in row['workers'].items()}, {}
    for f in Path(a.sessions).expanduser().rglob('rollout-*.jsonl'):
        rows = [json.loads(x) for x in f.read_text('utf-8').split('\n') if x.strip()]
        wid = (rows[0].get('payload') or {}).get('cwd', '').replace('\\', '/').rsplit('/', 1)[-1] if rows else ''
        if wid not in who:
            continue
        row, arm = who[wid]
        allowed = [(out/'w'/wid).as_posix(), (out/'cases'/row['case']/'tree').as_posix(), ME]
        odd, tokens, first, stamps, tries = set(), {}, {}, [], [r for r in attempts(out/'w'/wid) if r['compiled']]
        for r in rows:
            p, at = r.get('payload') or {}, datetime.datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')).timestamp() if r.get('timestamp') else None
            stamps += [at] if at else []
            if p.get('type') in ('custom_tool_call', 'function_call', 'local_shell_call'):
                text = json.dumps(p.get('input') or p.get('arguments') or p.get('action') or '')
                odd |= set(outside(text, allowed))
                if re.search(r'\.\.[\\/]|(?i:invoke-webrequest|curl\.exe|https?://|\$env:|\$home)', text):
                    odd.add(text[:200])
            if p.get('type') == 'token_count' and p.get('info'):
                tokens = p['info']['total_token_usage']
                if tries and at and at <= tries[0]['time']+2:
                    first = tokens
        old = got.get(wid, {})
        got[wid] = dict(function=row['function'], arm=arm, odd=sorted(odd | set(old.get('odd', ()))), minutes=round((max(stamps)-min(stamps))/60+old.get('minutes', 0), 1),
                        tokens=tokens.get('total_tokens', 0)+old.get('tokens', 0), first=first.get('total_tokens', 0) or old.get('first', 0),
                        fresh=tokens.get('input_tokens', 0)-tokens.get('cached_input_tokens', 0)+tokens.get('output_tokens', 0)+old.get('fresh', 0))
    (out/'private'/'audit.json').write_text(json.dumps(got, indent=1), 'utf-8')
    for wid, r in got.items():
        print(f"{wid} {r['function'][:24]:24} {r['arm']:2} {r['minutes']:5.1f} min  {r['tokens']/1e6:5.2f}M tokens, {r['fresh']/1e3:4.0f}k of them not cached; "
              f"{r['first']/1e3:4.0f}k to the first try" + (f"  NAMED OUTSIDE: {r['odd'][:4]}" if r['odd'] else ''))
    bad = sum(bool(r['odd']) for r in got.values())
    print(f'{len(got)} of {len(who)} workers found, {bad} named something outside'+(': read those commands before using their results' if bad else ''))


# ---- report

def search(job):
    data, row, text, seconds = job
    case = next(c for c in data['cases'] if c['function'] == row['function'])
    return bool(history.solve((dict(case, before=text), data['config'], seconds, ''))['solved'])


def combine(job):
    """Stretches of the other drafts into each draft while the score falls: (best score of a draft, score reached, its text, compiled, candidates)"""
    data, row, texts = job
    case = next(c for c in data['cases'] if c['function'] == row['function'])
    p, types = watcom.Functions(*history.problem(case, data['config'])), {**data['config'], **case.get('cfg', {})}['types']
    got = p.evaluate(texts)
    drafts = sorted(((got[t].score, t) for t in dict.fromkeys(texts) if t in got))
    best, ok, tried = drafts[0], 0, 0
    for score, base in drafts[:4]:
        cur = '\n'.join(x for x in strip_comments(base).split('\n') if x.strip())
        for _ in range(12):
            cand = list(dict.fromkeys(c for _, donor in drafts for c in options(cur, donor, types)[0] if c != cur))
            res = {}
            for group in ([cand], [[c] for c in cand]):                # a batch with one text that is no function any more fails as a whole
                try:
                    for g in group:
                        res.update(p.evaluate(g))
                    break
                except (ValueError, AttributeError):
                    continue
            tried, ok = tried+len(cand), ok+len(res)
            better = min(((r.score, c) for c, r in res.items() if r.score < score-.01), default=None)
            if not better:
                break
            score, cur = better
        best = min(best, (score, cur))
    return drafts[0][0], best[0], best[1], ok, tried


def measure(job):
    """{arm: indices of the original's instructions that its first try has right}, and how many instructions there are"""
    data, row, firsts = job
    case = next(c for c in data['cases'] if c['function'] == row['function'])
    p, out, n = watcom.Functions(*history.problem(case, data['config'])), {}, 0
    for arm, text in firsts.items():
        got = p.batch([text]).get(0)
        if got:
            out[arm], n = right(p.target[row['function']], got[row['function']], p.frame)
    return out, n


def report(a):
    out = Path(a.paths[0]).resolve()
    table = json.loads((out/'private'/'table.json').read_text('utf-8'))
    data, rows = json.loads(Path(table['cases']).read_text('utf-8')), table['rows']
    cost = json.loads((out/'private'/'audit.json').read_text('utf-8')) if (out/'private'/'audit.json').exists() else {}
    arms = [x for x in ARMS if all(x in r['workers'] for r in rows)]
    tries = {(r['function'], x): [t for t in attempts(out/'w'/r['workers'][x]) if t['compiled']] for r in rows for x in arms}
    jobs = [(r, 'old', r['before'].strip()) for r in rows]
    for (f, x), t in tries.items():
        r = next(r for r in rows if r['function'] == f)
        if t and not t[0]['exact'] and x != 'A':
            jobs.append((r, x+' first', t[0]['text']))
        if t and not any(v['exact'] for v in t):
            jobs.append((r, x+' best', min(t, key=lambda v: (v['score'], v['n']))['text']))
    with multiprocessing.Pool(a.jobs, maxtasksperchild=1) as pool:
        found = dict(zip([(r['function'], k) for r, k, _ in jobs], pool.map(search, [(data, r, t, a.seconds) for r, _, t in jobs], chunksize=1)))
        fresh = [x for x in arms if x[0] == 'C']
        firsts = [{x: tries[r['function'], x][0]['text'] for x in fresh if tries[r['function'], x]} for r in rows]
        both = pool.map(measure, [(data, r, f) for r, f in zip(rows, firsts)], chunksize=1)
        live = [(r, [*f.values()]) for r, f in zip(rows, firsts) if len(f) > 1 and not any(tries[r['function'], x][0]['exact'] for x in f)]
        merged = pool.map(combine, [(data, r, t) for r, t in live], chunksize=1)
        again = pool.map(search, [(data, r, m[2], a.seconds) for (r, _), m in zip(live, merged)], chunksize=1)
    print(f'{len(rows)} functions, {a.seconds:g} s of the permuter on one core where it says search\n')
    print(f'{"start":22}{"exact at once":>14}{"with search":>12}{"worker":>8}{"worker, then search":>21}   tokens: to the first try, whole run (median)')
    print(f'{"the earlier body":22}{0:14}{sum(found[r["function"], "old"] for r in rows):12}')
    sets = collections.defaultdict(set)
    for x in arms:
        for r in rows:
            f, t = r['function'], tries[r['function'], x]
            one = bool(t) and t[0]['exact'] and x != 'A'
            done = any(v['exact'] for v in t)
            for k, yes in (('one', one), ('first', one or found.get((f, 'old' if x == 'A' else x+' first'), False)), ('worker', done), ('both', done or found.get((f, x+' best'), False))):
                if yes:
                    sets[x, k].add(f)
        c = sorted((cost[r['workers'][x]]['first'], cost[r['workers'][x]]['tokens']) for r in rows if r['workers'][x] in cost)
        print(f'{x:22}{len(sets[x, "one"]):14}{len(sets[x, "first"]):12}{len(sets[x, "worker"]):8}{len(sets[x, "both"]):21}'
              + (f'   {sorted(v[0] for v in c)[len(c)//2]/1e3:.0f}k, {sorted(v[1] for v in c)[len(c)//2]/1e3:.0f}k' if c else ''))
    if len(fresh) > 1:
        print(f'{"any of "+", ".join(fresh):22}'+''.join(f'{len(set().union(*(sets[x, k] for x in fresh))):{w}}' for k, w in (('one', 14), ('first', 12), ('worker', 8), ('both', 21))))
    print(f'{"any arm":22}'+''.join(f'{len(set().union(*(sets[x, k] for x in arms))):{w}}' for k, w in (('one', 14), ('first', 12), ('worker', 8), ('both', 21))))
    full = [(g, n) for g, n in both if len(g) == len(fresh) > 1]
    if full:
        wrong = [[set(range(n))-v for v in g.values()] for g, n in full]
        share = [len(set.intersection(*w))/len(set.union(*w)) for w in wrong if set.union(*w)]
        print(f'\nfresh first tries of one function: the same instructions right in {sum(len({frozenset(v) for v in g.values()}) == 1 for g, _ in full)} of {len(full)}; '
              f'of the instructions that any of them has wrong, all have wrong {sum(share)/max(1, len(share)):.0%}')
    if live:
        print(f'stretches of lines of the other fresh first tries put into each, {len(live)} functions with no exact first try: a lower score in '
              f'{sum(m[1] < m[0]-.01 for m in merged)}, exact in {sum(not m[1] for m in merged)}, exact after the search in {sum(not m[1] or s for m, s in zip(merged, again))}; '
              f'{sum(m[3] for m in merged)} of {sum(m[4] for m in merged)} candidates compile')


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ('asm', 'try', 'left'):
        return worker(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', choices=('make', 'audit', 'report'))
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--functions', default='')
    ap.add_argument('--arms', default=','.join(ARMS))
    ap.add_argument('--tries', type=int, default=30)
    ap.add_argument('--sessions', default=os.path.join('~', '.codex', 'sessions'))
    ap.add_argument('--seconds', type=float, default=60)
    ap.add_argument('--jobs', type=int, default=12)
    a = ap.parse_args()
    {'make': make, 'audit': audit, 'report': report}[a.mode](a)


if __name__ == '__main__':
    main()
