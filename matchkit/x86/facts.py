"""Is it the same program at all? What code calls, mentions and compares, which no spelling of the source changes.

    differs(want, got)      {'call': [('f_', 2, 1)], 'number': [(300, 1, 0)]}: the original calls f_ twice and ours once, only it has 300

Measured on 551 past fixes of one project: of the 117 that a search of a minute closed 4% differed, of the others 31%. So where this says
something, read the original first: 1 of 28 closed without that, against 1 of 4 where it says nothing. It sees neither order nor
conditions, so silence does not mean that the program is right. One edit in nine that only changes the spelling also shows here, mostly a
constant that the compiler folded.
"""
import collections
import re

from .score import decode

NUMBER = re.compile(r'(?<![\w*])-?(?:0x[0-9a-f]+|\d+)\b')
WRITES = 'mov', 'inc', 'dec', 'add', 'sub', 'or', 'and', 'xor'
PLAIN = {0, 1, -1, 0xff, 0xffff, 0xffffffff}                           # appear and vanish with widths and tests


def facts(code, frame='ebp', seen=()):
    """{'call', 'global', 'store', 'field', 'number', 'text': Counter}. Stack homes, branches and lea are left out.

    seen: the references of the other side. The original says ('any', (address, text)) where it cannot know which it is."""
    def plain(ref):
        return ref if ref[0] != 'any' else next((r for r in ref[1] if r in seen), ref[1][-1])
    out, at, refs = collections.defaultdict(collections.Counter), 0, {k: plain(v) for k, v in code.refs}

    def name(ref):
        return ref[1:] if ref[0] == 'symbol' else ref[1]
    for i in decode(code.data, frame):
        here = [refs[k] for k in range(at, at+i.size) if k in refs]
        at += i.size
        if i.name == 'call':
            out['call'].update([str(here[0][1]) if here else 'through a pointer'])
            continue
        for ref in here:
            out['text' if ref[0] == 'constant' else 'global'].update([ref[1]] if ref[0] in ('constant', 'symbol', 'at') else [])
        if i.name[0] == 'j' or i.name in ('push', 'ret', 'lea'):
            continue
        shape = re.sub(r'\b(?:slot|arg\d*)\b', '', i.shape)
        rest = re.sub(r'\[[^\]]*\]', 'M', shape)
        for m in re.findall(r'\[([^\]]*)\]', shape):
            number = NUMBER.findall(re.sub(r'R\*\d', 'R', m))
            field = int(number[-1], 0) if number else 0
            if 'R' in m and not here and 0 < field < 4096:
                out['field'][field] += 1
            if re.match(r'(?:\w+ ptr )?M', rest) and i.name in WRITES and (here or 'R' in m and field):
                out['store'][name(here[0]) if here else field] += 1
        if i.name in ('cmp', 'mov', 'and', 'or', 'imul', 'test'):
            out['number'].update(c for c in (int(x, 0) for x in NUMBER.findall(rest)) if c not in PLAIN)
    return out


def differs(want, got, frame='ebp'):
    """{kind: [(what, times in the original, times in ours)]} of what one side has and the other never, and of calls in another number."""
    a, b, out = facts(want, frame, {v for _, v in got.refs}), facts(got, frame), {}
    for kind in ('call', 'global', 'text', 'field', 'store', 'number'):
        x, y = a[kind], b[kind]
        rows = [(k, x[k], y[k]) for k in x.keys() | y.keys() if (x[k] != y[k] if kind == 'call' else not x[k] or not y[k])]
        if kind == 'number':                                           # x > 5 is x >= 6
            rows = [(k, p, q) for k, p, q in rows if not any(abs(k-o) <= 1 for o in (y if p else x))]
        if rows:
            out[kind] = sorted(rows, key=str)
    return out


def told(want, got, frame='ebp', names=None):
    """The same as a line for the reader, or ''. names: {address: name}"""
    def said(kind, what):
        if kind in ('call', 'global', 'store') and str(what).isdigit() and int(what) > 4096:
            return (names or {}).get(int(what), hex(int(what)))
        return what
    return '; '.join(f'{kind} {", ".join(f"{said(kind, k)} {p}:{q}" for k, p, q in rows[:6])}' for kind, rows in differs(want, got, frame).items())
