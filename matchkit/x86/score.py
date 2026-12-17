"""Distance between two pieces of 32-bit x86 code, for guiding a search. 0 is the only value that means equal.

Instructions are aligned without registers and stack homes, so shifted homes neither hide nor imitate progress. Then
- a missing, extra or different instruction costs 3 to 8
- a register exchanged over a stretch of code is one cause: 2 for each change of the pairing, .25 for each further use
- the same register in another width costs 1: cmp ax, 5 for cmp eax, 5
- names out of order in the stack frame are counted, not every use of a moved home
- one home of ours that stands for two of the original costs extra: the bytes get closer and the program is wrong

frame='ebp': homes are [ebp - N]. frame='esp': homes are [esp + N], turned into distances below the entry value of ESP by
following pushes and stack adjustments, so a longer argument list or a larger frame does not move them all.

The ebp part is from mdk_recon@f365f89:tools/forms.py and bsearch.py and gives the same numbers, except that the register of
an indirect jump and the width of a register count here.
"""
import bisect
import collections
import difflib
import re
from functools import lru_cache

import capstone

WIDTH = re.compile(r'[a-z]+ ptr')                                     # float and double constants differ only here
ANY_REGISTER = re.compile(r'\b(?:e?[abcd]x|[abcd][hl]|e?[sd]i|e?bp)\b')
REGISTER = re.compile(r'\b(e?[abcd]x|[abcd][lh]|e?[sd]i|e?bp)\b')
EBP_HOME = re.compile(r'\bebp - (0x[0-9a-f]+|\d+)')
ESP_HOME = re.compile(r'\besp(?: \+ (0x[0-9a-f]+|\d+))?(?=\])')
NUMBER = re.compile(r'\b(?:0x[0-9a-f]+|\d+)\b')
MERGED = 3.                                                           # price of one home that stands for two of the original

Instruction = collections.namedtuple('Instruction', 'raw name shape homes operands size')
#   shape: operands without registers and homes. homes: distances. operands: with registers, without homes.
#   raw: the bytes, or only the name for a branch


@lru_cache(maxsize=8192)
def decode(data, frame='ebp'):
    """[Instruction]. Branch distances are dropped, so a size change elsewhere does not count twice."""
    if frame not in ('ebp', 'esp'):
        raise ValueError(frame)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.skipdata = True
    out, depth, body, at, fresh = [], 0, 0, {}, False                  # at: stack depth where a forward branch lands
    for a, n, name, op in md.disasm_lite(data, 0):
        raw, homes = data[a:a+n], []
        jump = name[0] == 'j' or name == 'call' and raw[:1] == b'\xe8' or name.startswith('loop')
        if frame == 'esp':
            if a in at:
                depth = at[a]
            elif fresh:                                                # after a return or jump, reached from nowhere we saw
                depth = body
            fresh = False
        if jump:
            if frame == 'esp' and name != 'call':
                if re.fullmatch(r'0x[0-9a-f]+|\d+', op) and int(op, 0) > a:
                    at.setdefault(int(op, 0), depth)
                fresh = name == 'jmp'
            if name == 'jmp' and not re.fullmatch(r'0x[0-9a-f]+|\d+', op):
                real = op                                              # through a table: the operand is code
            else:
                raw, real = name, ''
        else:
            real = op
        if frame == 'ebp':
            homes = [int(x, 0) for x in EBP_HOME.findall(real)]
            real = EBP_HOME.sub('slot', real)
        else:
            def place(m):
                below = depth-int(m[1] or '0', 0)                      # distance below ESP at entry
                if below <= 0:
                    return f'arg{-below}'
                homes.append(below)
                return 'slot'
            if '[esp' in real and name != 'lea' or name == 'lea' and '[esp' in real and not real.startswith('esp'):
                real = ESP_HOME.sub(place, real)
            depth = _depth(name, op, depth)
            if not out or _prologue(out[-1].name, name, op):
                body = max(body, depth)
            fresh = fresh or name in ('ret', 'retf', 'iretd')
        out.append(Instruction(raw, name, ANY_REGISTER.sub('R', real), tuple(homes), real, n))
    return out


_NUMBERS = {}                                                          # {(name, shape): number}, because numbers compare faster


@lru_cache(maxsize=8192)
def shapes(data, frame='ebp'):
    return [_NUMBERS.setdefault((i.name, i.shape), len(_NUMBERS)) for i in decode(data, frame)]


def _prologue(before, name, op):
    return name == 'push' and before in ('push', 'sub') or name == 'sub' and op.startswith('esp, ')


def _depth(name, op, depth):
    if name in ('push', 'pushfd'):
        return depth+4
    if name in ('pop', 'popfd'):
        return depth-4
    if name in ('pushal', 'popal'):
        return depth+(32 if name == 'pushal' else -32)
    m = re.fullmatch(r'esp, (-?(?:0x[0-9a-f]+|\d+))', op)
    if m and name in ('sub', 'add'):
        return depth+int(m[1], 0)*(1 if name == 'sub' else -1)
    m = re.fullmatch(r'esp, \[esp ([+-]) (0x[0-9a-f]+|\d+)\]', op)
    if m and name == 'lea':
        return depth+int(m[2], 0)*(1 if m[1] == '-' else -1)
    return depth


def shared(pairs):
    """How often one home of ours stands for a further home of the original. pairs: (home there, home here)."""
    of = collections.defaultdict(set)
    for p, q in pairs:
        if p and q:
            of[q].add(p)
    return sum(len(v)-1 for v in of.values())


def out_of_order(pairs):
    """pairs: {(home there, home here): uses}. The names that have to move: all names less the longest run that is in order.

    One early name shifts every later home. Counting homes counts it many times."""
    to = collections.defaultdict(collections.Counter)
    for (p, q), n in pairs.items():
        to[p][q] += n
    tails = []
    for _, c in sorted(to.items()):
        x = c.most_common(1)[0][0]
        i = bisect.bisect_left(tails, x)
        tails[i:i+1] = [x]
    return len(to)-len(tails)+sum(len(c)-1 for c in to.values())


def family(register):
    return register if register[-1] in 'ip' else register[-2]


def _home(i):
    return i.homes[0] if i.homes else 0


def displaced(want, got, frame='ebp'):
    """Names out of order when every instruction is right and only stack homes differ, or None."""
    a, b = decode(want, frame), decode(got, frame)
    if len(a) != len(b) or any((p.name, p.operands) != (q.name, q.operands) for p, q in zip(a, b)):
        return None
    return out_of_order(collections.Counter((_home(p), _home(q)) for p, q in zip(a, b) if p.homes or q.homes))


def grade(want, got, frame='ebp'):
    """(instruction cost, names out of order)."""
    a, b = decode(want, frame), decode(got, frame)
    x, y = shapes(want, frame), shapes(got, frame)
    lo, m = 0, min(len(x), len(y))
    while lo < m and x[lo] == y[lo]:
        lo += 1
    hi = 0
    while hi < m-lo and x[-1-hi] == y[-1-hi]:
        hi += 1
    same, cost, last = [(i, i) for i in range(lo)], 0., {}
    if lo+hi < max(len(x), len(y)):
        matcher = difflib.SequenceMatcher(None, x[lo:len(x)-hi], y[lo:len(y)-hi], autojunk=False)
        for op, l, r, u, v in matcher.get_opcodes():
            if op == 'equal':
                same += [(lo+l+k, lo+u+k) for k in range(r-l)]
                continue
            cost += abs((r-l)-(v-u))*6
            for p, q in zip(a[lo+l:lo+r], b[lo+u:lo+v]):
                cost += 6 if p.name != q.name else 3 if WIDTH.findall(p.shape) == WIDTH.findall(q.shape) else 8
    same += [(len(x)-hi+i, len(y)-hi+i) for i in range(hi)]
    homes = collections.Counter()
    for i, j in same:
        p, q = a[i], b[j]
        if p.homes or q.homes:
            homes[_home(p), _home(q)] += 1
        if p.operands != q.operands:
            pairs = {(family(s), family(t)) for s, t in zip(REGISTER.findall(p.operands), REGISTER.findall(q.operands))}
            for s, t in pairs:
                if s != t:
                    cost += .25 if last.get(s) == t else 2
                last[s] = t
            if all(s == t for s, t in pairs):                          # ax for eax: the width of a variable
                cost += 1
        elif not p.homes and p.raw != q.raw:                           # another encoding
            cost += 1
    return cost+MERGED*shared(homes), out_of_order(homes)


def differences(want, got, frame='ebp'):
    """{offset in got: weight} of the instructions that are not as wanted. What is missing counts for both instructions around it, and
    an instruction that only has another register or stack home counts little: the cause is often elsewhere."""
    a, b = decode(want, frame), decode(got, frame)
    at, out = [0], collections.Counter()
    for i in b:
        at.append(at[-1]+i.size)
    matcher = difflib.SequenceMatcher(None, shapes(want, frame), shapes(got, frame), autojunk=False)
    for op, l, r, u, v in matcher.get_opcodes():
        if op == 'equal':
            for p, q, o in zip(a[l:r], b[u:v], at[u:]):
                if p.operands != q.operands or not p.homes and p.raw != q.raw:
                    out[o] += .2
                elif p.homes != q.homes:
                    out[o] += .05
        elif u == v:
            for k in {max(u-1, 0), min(u, len(b)-1)}:
                out[at[k]] += (r-l)/2
        else:
            for k in range(u, v):
                out[at[k]] += max(1, (r-l)/(v-u))
    return dict(out)


def signature(want, got, frame='ebp'):
    """What the difference looks like, as a set of words: -mov (missing) +lea (too much) jle>jl (one for one) moved, register, home,
    width, immediate, form (the same instruction with another operand), longer, shorter, small. For compile/repairs.py"""
    a, b, out = decode(want, frame), decode(got, frame), set()

    def width(shape):
        return next((w for w in ('byte', 'dword', 'word', 'qword') if w in shape), 'R')
    matcher = difflib.SequenceMatcher(None, shapes(want, frame), shapes(got, frame), autojunk=False)
    wrong = 0
    for op, l, r, u, v in matcher.get_opcodes():
        if op == 'equal':
            for p, q in zip(a[l:r], b[u:v]):
                out |= {'register'} if p.operands != q.operands else {'home'} if p.homes != q.homes else set()
            continue
        wrong += max(r-l, v-u)
        x, y = [p.name for p in a[l:r]], [q.name for q in b[u:v]]
        out |= {'-'+n for n in x} | {'+'+n for n in y} | ({'moved'} if sorted(x) == sorted(y) else set())
        if len(x) == len(y) == 1 and x != y:
            out.add(f'{x[0]}>{y[0]}')
        for p, q in zip(a[l:r], b[u:v]):
            if p.name == q.name:
                out.add('width' if width(p.shape) != width(q.shape) else
                        'immediate' if NUMBER.sub('N', p.shape) == NUMBER.sub('N', q.shape) else 'form')
    out.add('longer' if len(b) > len(a) else 'shorter' if len(b) < len(a) else 'as long')
    return out | ({'small'} if wrong <= 8 else {'large'} if wrong > 60 else set()) | ({'allocation'} if not wrong else set())


LEVELS = 'never', 'register', 'home', 'seen'                         # how near a version came to an original instruction


def reached(want, got, frame='ebp'):
    """[index in LEVELS] for each instruction of want: no such instruction in its place, then registers, homes and bytes right."""
    a, b = decode(want, frame), decode(got, frame)
    out = [0]*len(a)
    matcher = difflib.SequenceMatcher(None, shapes(want, frame), shapes(got, frame), autojunk=False)
    for i, j, n in matcher.get_matching_blocks():
        for p in range(n):
            x, y = a[i+p], b[j+p]
            out[i+p] = 1 if x.operands != y.operands else 2 if x.homes != y.homes or not x.homes and x.raw != y.raw else 3
    return out


def stall(want, versions, frame='ebp', lines=40):
    """What no version produced. versions: the code of many of them, the best first.

    Verdict `missing-alternative`: an instruction never appeared, so more versions of this template cannot help there.
    `allocation`: every instruction appeared, some only with another register or stack home. `coupled`: each appeared as in the
    original, never all at once. Branches count by name only, and an instruction may have appeared for another reason."""
    code, best = decode(want, frame), [0]*len(decode(want, frame))
    for v in versions:
        best = [max(x, y) for x, y in zip(best, reached(want, v, frame))]
    top = reached(want, versions[0], frame) if versions else best
    count = [best.count(k) for k in range(4)]
    verdict = 'missing-alternative' if count[0] else 'allocation' if count[1] or count[2] else 'coupled'
    out = [f'{verdict}: of {len(code)} instructions {count[0]} never appeared, {count[1]} only with another register, '
           f'{count[2]} only at another stack home. The best version has {top.count(3)} right, {len(versions)} versions compared']
    at, shown = 0, 0
    last = -1
    for k, (i, level) in enumerate(zip(code, best)):
        if level < 3:
            shown += 1
            if shown <= lines:
                if last >= 0 and last != k-1:
                    out.append('   ...')
                homes = ' home '+', '.join(f'{h:#x}' for h in i.homes) if i.homes else ''
                out.append(f'  +{at:04x} {LEVELS[level]:8} {i.name} {i.operands}{homes}')
            last = k
        at += i.size
    if shown > lines:
        out.append(f'   and {shown-lines} more')
    return '\n'.join(out)


def differing_bytes(want, got):
    return sum(x != y for x, y in zip(want, got))+abs(len(want)-len(got))


def score(want, got, wrong=0, frame='ebp', fit='grade'):
    """One number for the search. want and got have zeros in relocated fields. wrong: references to something else.

    fit='slots' is for a function where only stack homes differ."""
    if want == got and not wrong:
        return 0.
    n = differing_bytes(want, got)
    if fit == 'slots':
        k = displaced(want, got, frame)
        return (1000. if k is None else 4*k+1)+2*wrong+n/10000
    if fit != 'grade':
        raise ValueError(fit)
    cost, names = grade(want, got, frame)
    return 4*cost+2*names+(2*wrong if not n else 0)+.5+n/10000
