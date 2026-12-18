"""Single edits that a template of auto.py does not hold: another name, argument, constant, operator or cast, or a statement that is
elsewhere, missing or under another condition.

    for kind, parts in edits(body, types, known):
        text = put(body, parts)

Many of them change what the program does. That is wanted: of the past fixes that a search of a template misses, 3 of 4 have a place that no
such template reaches, and most of these drafts were simply another program. Only the compiled code decides.

parts: ((start, end, new text), ...), so edits of different places go together, see apart(). known: what the original mentions and this body
does not, and what else the file offers, see clues().
"""
import re
from dataclasses import dataclass

from .csyntax import NEG, Parser, strip_comments

OTHER = {'==': '!= >= <=', '!=': '== > <', '<': '<= > !=', '<=': '< >= ==', '>': '>= < !=', '>=': '> <= ==', '&&': '||', '||': '&&',
         '+': '-', '-': '+', '&': '% |', '%': '&', '|': '^ +', '^': '|', '/': '>>', '>>': '/', '<<': '*', '*': '<<'}
SAME = {('&', '%'), ('%', '&'), ('/', '>>'), ('>>', '/'), ('<<', '*'), ('*', '<<')}   # with another number: x & 7 and x % 8
VALUE = 'id', 'bin', 'call', 'index', 'field', 'paren', 'un', 'post', 'cond'
STEPS = '++', '--'
# how soon each kind is tried. From the kinds that helped in 275 past fixes, and how many versions each of them costs
FIRST = {'else': 3, 'arguments': 3, 'model': 3, 'delete': 1.5, 'operator': 1.5, 'truth': 2, 'embed': 2, 'nest': 2, 'braces': 2, 'step': 2, 'move': 1,
         'into': 1, 'out': 1, 'callee': -1, 'number': -1, 'name': -1.5, 'field': -2.5}
CALL = re.compile(r'(?<![\w.>])([A-Za-z_]\w*)\s*\(')
KEYWORDS = {'if', 'while', 'for', 'switch', 'return', 'sizeof', 'defined'}


@dataclass
class Known:
    numbers: tuple = ()                                                # constants that only the original has
    names: tuple = ()                                                  # globals that only the original mentions
    calls: dict = None                                                 # {function of the file: number of arguments, None if not known}
    models: tuple = ()                                                 # (function or global, 'call' or 'statement', how other places write it)
    head: str = ''                                                     # the header, whose parameters count as locals


def put(body, parts):
    for a, b, new in sorted(parts, reverse=True):
        body = body[:a]+new+body[b:]
    return body


def apart(one, two):
    """Can both be put into the same body?"""
    return all(b <= x or y <= a for a, b, _ in one for x, y, _ in two) and not {p[:2] for p in one} & {p[:2] for p in two}


def order(found, known, rng):
    """What the original mentions first, then by kind. Nothing is left out."""
    said = {str(x) for x in (*known.numbers, *known.names)} | {f for f, n in (known.calls or {}).items() if n is None}
    return sorted(found, key=lambda e: rng.random()*3-FIRST.get(e[0], 0)-4*any(new in said for *_, new in e[1]))


def edits(body, types=None, known=None):
    """[(kind, parts)], each text once"""
    W, out, seen = Writer(body, types or (), known or Known()), [], set()
    for kind, parts in W.all():
        if any(a < y and x < b for i, (a, b, _) in enumerate(parts) for x, y, _ in parts[i+1:]):
            continue
        text = put(W.t, parts)
        if text != W.t and text not in seen:
            seen.add(text)
            out.append((kind, parts))
    return out


class Writer:
    def __init__(self, body, types, known):
        P = Parser(body, types)
        self.tree, self.t, self.known = P.block(), P.t, known
        self.types = sorted(n for n in types if not isinstance(types, dict) or types[n]) or ['char', 'unsigned char', 'short', 'unsigned short', 'int', 'unsigned']
        self.nodes, self.up = list(self.tree.walk()), {}
        for n in self.nodes:
            for c in n.c:
                self.up[id(c)] = n
        self.local = {it.op[0] for n in self.nodes if n.k == 'decl' for it in n.c}
        self.called = {id(n.c[0]) for n in self.nodes if n.k == 'call'}
        self.uses = [n for n in self.nodes if n.k == 'id' and id(n) not in self.called and self.S(n) == n.op]
        self.blocks = [(b, [s for s in b.c if s.k != 'decl']) for b in self.nodes if b.k == 'block']

    def S(self, n):
        return self.t[n.a:n.b]

    def par(self, n):
        return self.S(n) if n.k in ('num', 'id', 'paren', 'index', 'call', 'field', 'post', 'str') else f'({self.S(n)})'

    def all(self):
        for part in (self.names, self.numbers, self.operators, self.models, self.values, self.own, self.casts, self.statements, self.branches):
            yield from part()

    # ---------------------------------------------------------------- inside an expression
    def names(self):
        names = list(dict.fromkeys(n.op for n in self.uses))
        small = [x for x in names if x in self.local or re.search(rf'\b{re.escape(x)}\b', self.known.head)]
        self.small = small
        for n in self.uses:
            for x in (*map(str, self.known.numbers), *self.known.names, *(small if n.op in small or len(names) > 30 else names)):
                yield 'name', ((n.a, n.b, x),)
        for i, x in enumerate(small):                                  # one for another everywhere, or both exchanged
            for y in small[i+1:]:
                for old, new in ((x, y), (y, x)):
                    yield 'join', tuple((n.a, n.b, new) for n in self.uses if n.op == old)
                yield 'exchange', tuple((n.a, n.b, y if n.op == x else x) for n in self.uses if n.op in (x, y))
        fields = list(dict.fromkeys(n.op for n in self.nodes if n.k == 'field'))
        for n in self.nodes:
            if n.k == 'field':
                at = self.t.rfind(n.op, n.a, n.b)
                yield from (('field', ((at, at+len(n.op), x),)) for x in fields)
            if n.k == 'call':
                for x, many in (self.known.calls or {}).items() if n.c[0].k == 'id' else ():
                    if many in (None, len(n.c)-1):
                        yield 'callee', ((n.c[0].a, n.c[0].b, x),)
                for i, p in enumerate(n.c[1:]):
                    for q in n.c[i+2:]:
                        yield 'arguments', ((p.a, p.b, self.S(q)), (q.a, q.b, self.S(p)))

    def numbers(self):
        here = list(dict.fromkeys(self.S(n) for n in self.nodes if n.k == 'num'))
        for n in self.nodes:
            if n.k == 'num':
                s = self.S(n)
                near = (str(int(s, 0)-1), str(int(s, 0)+1)) if re.fullmatch(r'0[xX][0-9a-fA-F]+|[1-9]\d*|0', s) else ()
                for x in (*map(str, self.known.numbers), *self.known.names, *near, *here, '0', '1'):
                    yield 'number', ((n.a, n.b, x),)

    def operators(self):
        for n in self.nodes:
            if n.k == 'un' and n.op == '!':
                yield from (('truth', ((n.a, n.b, f'({self.par(n.c[0])} {x})'),)) for x in ('^ 1', '== 0'))
            if n.k != 'bin' or len(n.c) != 2:
                continue
            l, r = n.c
            gap = self.t[l.b:r.a]
            at = l.b+gap.find(n.op)
            for x in OTHER.get(n.op, '').split() if gap.count(n.op) == 1 else ():
                if (n.op, x) not in SAME:
                    yield 'operator', ((at, at+len(n.op), x),)
                elif (v := self.scaled(n.op, x, self.S(r))) is not None:
                    yield 'operator', ((n.a, n.a, '('), (at, at+len(n.op), x), (r.a, r.b, v), (n.b, n.b, ')'))
            if n.op in NEG and self.up[id(n)].k not in ('if', 'while', 'do', 'for'):
                yield 'truth', ((n.a, n.b, f'(({self.S(n)}) ? 1 : 0)'),)
            if n.op in ('!=', '==') and self.S(r) == '0':
                yield 'truth', ((n.a, n.b, self.S(l) if n.op == '!=' else f'!{self.par(l)}'),)
            if n.op == '^' and self.S(r) == '1':
                yield 'truth', ((n.a, n.b, f'!{self.par(l)}'),)

    @staticmethod
    def scaled(op, new, number):
        """The number that goes with the other operator, or None"""
        try:
            v = int(number, 0)
        except ValueError:
            return None
        if new in '%&':
            return str(v+(1 if new == '%' else -1))
        if op in '/*':
            return str(v.bit_length()-1) if v > 0 and not v & v-1 else None
        return str(1 << v) if 0 <= v < 31 else '0'

    def casts(self):
        for n in self.nodes:
            p = self.up.get(id(n))
            if n.k == 'cast':
                yield 'cast', ((n.a, n.b, self.S(n.c[0])),)
            if n.k not in VALUE or id(n) in self.called or p is None or n.k == 'un' and n.op in ('&', *STEPS) or n.k == 'bin' and n.op == ',' \
                    or p.k in ('expr', 'post', 'decl', 'paren', 'cast') or p.k == 'un' and p.op in ('&', '*', 'sizeof', *STEPS) \
                    or p.k in ('assign', 'field', 'index') and p.c[0] is n:
                continue
            yield from (('cast', ((n.a, n.b, f'({x}){self.par(n)}'),)) for x in self.types)

    def values(self):
        for n in self.nodes:
            p = self.up.get(id(n))
            if n.k == 'assign' and p.k == 'expr':
                l, r = n.c
                at = l.b+self.t[l.b:r.a].find(n.op)
                end = at+len(n.op)
                if n.op != '=':
                    yield 'value', ((at, end, '='),)
                    if n.op in ('+=', '-='):
                        yield 'value', ((at, end, '-=' if n.op == '+=' else '+='),)
                    continue
                if r.k == 'bin' and len(r.c) == 2 and r.op in '+-*/%&|^' and self.S(r.c[0]) == self.S(l):
                    yield 'value', ((at, end, r.op+'='), (r.a, r.b, self.S(r.c[1])))
                yield from (('value', ((at, end, o+'='),)) for o in '+|&-')
            if n.k == 'un' and n.op == '-' and n.c[0].k != 'num':
                yield 'value', ((n.a, n.b, self.par(n.c[0])),)
            if n.k == 'bin' and n.op in ('&&', '||', '+', '-', '|', '&') and len(n.c) == 2:
                yield from (('value', ((n.a, n.b, self.S(x)),)) for x in n.c)      # one half of it
            if n.k in ('post', 'un') and n.op in STEPS and p.k not in ('expr', 'for'):
                yield 'step', ((n.a, n.b, n.op+self.S(n.c[0]) if n.k == 'post' else self.S(n.c[0])+n.op),)

    # ---------------------------------------------------------------- a value and its name
    def own(self):
        """A value that gets a name before its statement, and one name of a value for another"""
        plain, name = [x for x in self.types if re.fullmatch(r's16|s32|u8|int16_t|int32_t|uint8_t|short|int', x)], f'zz{len(self.t) % 97}'
        uses = {x: sum(n.op == x for n in self.uses) for x in self.small}

        def set_(n):
            p = self.up[id(n)]
            return p.k == 'assign' and p.c[0] is n
        for b, ss in self.blocks:
            for i, s in enumerate(ss):
                if s.k == 'expr' and s.c[0].k == 'assign' and s.c[0].op == '=':
                    l, r = s.c[0].c
                    for m in (m for q in ss[i+1:i+4] for m in q.walk()):
                        if m.k == l.k and r.k in ('id', 'num') and self.S(m) == self.S(l) and not set_(m):
                            yield 'copy', ((m.a, m.b, self.S(r)),)     # x = y; f(x) as f(y)
                        if m.k == r.k != 'num' and self.S(m) == self.S(r) and (l.k in ('field', 'index', 'un') or l.k == 'id' and l.op not in self.local):
                            yield 'copy', ((m.a, m.b, self.S(l)),)     # p->x = y; f(y) as f(p->x)
                if s.k not in ('expr', 'if', 'return', 'switch') or not s.c:
                    continue
                for m in s.c[0].walk():
                    p = self.up[id(m)]
                    if m.k not in ('bin', 'field', 'index', 'call', 'cast', 'num') or p.k in ('expr', 'decl', 'post') or set_(m) or p.k == 'un' and p.op in ('&', *STEPS):
                        continue
                    if m.k != 'num':
                        yield from (('keep', ((s.a, s.a, f'{x} = {self.S(m)}; '), (m.a, m.b, x))) for x in self.small if x in self.local and uses[x] <= 3)
                    same = [q for q in s.walk() if q.k == m.k and self.S(q) == self.S(m)]
                    if same[0] is m and (m.k != 'num' or m.b-m.a > 2):
                        for ty in plain:
                            yield 'own', ((b.a+1, b.a+1, f' {ty} {name}; '), (s.a, s.a, f'{name} = {self.S(m)}; '), *((q.a, q.b, name) for q in same))

    def models(self):
        for what, kind, text in self.known.models:
            if kind == 'call':
                yield from (('model', ((n.a, n.b, text),)) for n in self.nodes if n.k == 'call' and n.c[0].k == 'id' and n.c[0].op != what)
                continue
            for _, ss in self.blocks:
                for s in ss:
                    yield 'model', ((s.a, s.a, text+' '),)
                    if s.k == 'expr':
                        yield 'model', ((s.a, s.b, text),)
                if ss:
                    yield 'model', ((ss[-1].b, ss[-1].b, ' '+text),)

    # ---------------------------------------------------------------- statements
    def statements(self):
        for b, ss in self.blocks:
            for i, s in enumerate(ss):
                text = self.S(s)
                if s.k not in ('continue', 'goto', 'label'):
                    yield 'delete', ((s.a, s.b, '' if s.k == 'expr' else ';'),)
                yield from self.embedded(s, ss[i+1] if i+1 < len(ss) else None)
                for j in range(max(0, i-4), min(len(ss), i+5)) if s.k != 'label' else ():
                    if j not in (i, i-1) and ss[j].k != 'label':
                        at = ss[j].a if j < i else ss[j].b
                        yield 'move', ((s.a, s.b, ''), (at, at, f'{text} ' if j < i else f' {text}'))
                for j, start in ((i+1, True), (i-1, False)):           # into the branches of the neighbour
                    for x in self.inside(ss[j]) if 0 <= j < len(ss) and s.k == 'expr' else ():
                        old = self.S(x)[1:-1] if x.k == 'block' else f' {self.S(x)} '
                        yield 'into', ((s.a, s.b, ''), (x.a, x.b, f'{{ {text} {old}}}' if start else f'{{{old} {text} }}'))
                for x in self.inside(s):                               # and out of them
                    if x.k == 'block' and len(x.c) > 1:
                        if x.c[-1].k == 'expr':
                            yield 'out', ((x.c[-1].a, x.c[-1].b, ''), (s.b, s.b, ' '+self.S(x.c[-1])))
                        if x.c[0].k == 'expr':
                            yield 'out', ((s.a, s.a, self.S(x.c[0])+' '), (x.c[0].a, x.c[0].b, ''))
            if b is not self.tree and len(ss) == len(b.c) > 0 and self.up[id(b)].k == 'block':
                yield 'braces', ((b.a, b.a+1, ''), (b.b-1, b.b, ''))

    @staticmethod
    def inside(s):
        return s.c[1:] if s.k == 'if' else s.c[-1:] if s.k in ('while', 'do', 'for') else []

    def embedded(self, s, after):
        """x = a; f(x); as f(x = a), and n++; f(n); as f(++n)"""
        e = s.c[0] if s.k == 'expr' and after is not None else None
        if e is None:
            return
        step = e.k in ('post', 'un') and e.op in STEPS and e.c[0].k == 'id'
        if step or e.k == 'assign' and e.op == '=' and e.c[0].k == 'id':
            first = next((n for n in after.walk() if n.k == 'id' and n.op == e.c[0].op), None)
            p = self.up[id(first)] if first else None
            if p and (step or not (p.k in ('assign', 'post') and p.c[0] is first or p.k == 'un' and p.op in ('&', *STEPS))):
                yield 'embed', ((s.a, s.b, ''), (first.a, first.b, f'({e.op}{e.c[0].op})' if step else f'({self.S(e)})'))

    def branches(self):
        for b, ss in self.blocks:
            for i, s in enumerate(ss):
                if s.k != 'if':
                    continue
                test, then, *other = s.c
                last = s
                while len(last.c) > 2 and last.c[2].k == 'if':
                    last = last.c[2]
                yield 'delete', ((s.a, then.a, ''), *([(then.b, s.b, '')] if other else []))           # always
                if other:
                    cut = self.t.rfind('else', then.b, other[0].a)
                    yield 'else', ((cut, cut+4, ''),)
                    yield 'delete', ((cut, s.b, ''),)
                    yield 'delete', ((s.a, s.b, self.S(other[0])),)
                if i+1 < len(ss) and ss[i+1].k in ('if', 'expr', 'block', 'return') and len(last.c) == 2:
                    yield 'else', ((ss[i+1].a, ss[i+1].a, 'else '),)
                    yield 'else', ((ss[i+1].a, ss[i+1].a, 'else { '), (ss[-1].b, ss[-1].b, ' }'))
                if other:
                    continue
                inner = then.c[0] if then.k == 'block' and len(then.c) == 1 else then
                if inner.k == 'if' and len(inner.c) == 2:
                    yield 'nest', ((test.a, test.b, f'{self.par(test)} && {self.par(inner.c[0])}'), (then.a, then.b, self.S(inner.c[1])))
                if test.k == 'bin' and test.op == '&&':
                    yield 'nest', ((test.a, test.b, self.S(test.c[0])), (then.a, then.b, f'{{ if ({self.S(test.c[1])}) {self.S(then)} }}'))
                if b is self.tree and i+1 == len(ss):
                    yield 'nest', ((s.a, s.b, f'if (!({self.S(test)})) return; {self.S(then)}'),)


# -------------------------------------------------------------------- what the original says and what the file offers
def arguments(text, at):
    """Number of arguments of the call whose ( is here, None if it does not end soon"""
    depth, n = 0, 1
    for i, ch in enumerate(text[at:at+2000], at):
        depth += (ch in '([')-(ch in ')]')
        if not depth:
            return 0 if text[at+1:i].strip() in ('', 'void') else n
        n += ch == ',' and depth == 1
    return None


def clues(source, missing, head=''):
    """Known for a body. source: its file. missing: {'number', 'global', 'call': what only the original has}, names as in C"""
    t, calls, models, need = strip_comments(source), {}, {}, (*missing.get('call', ()), *missing.get('global', ()))
    for m in CALL.finditer(t):
        if m[1] not in KEYWORDS:
            calls.setdefault(m[1], arguments(t, m.end()-1))
    for what in need:
        found = False
        for m in list(re.finditer(rf'(?<![\w.>]){re.escape(what)}\b', t))[:40]:
            a, b = max(t.rfind(c, 0, m.start()) for c in ';{}')+1, t.find(';', m.end())
            text = re.sub(r'\s+', ' ', t[a:b+1]).strip()
            text = re.sub(r'^(?:else|if \([^()]*\)) ', '', text)
            if not 0 < b-a < 220 or re.match(r'(?:extern|static|return|case|if|while|for|else|do|switch|typedef|#)\b|[A-Za-z_]\w*\s+[*A-Za-z_]', text):
                continue
            if text.count('(') == text.count(')'):
                models[what, 'statement', text] = found = True
            if t[m.end():].lstrip().startswith('('):
                a, depth = t.index('(', m.end()), 0
                for b in range(a, min(len(t), a+400)):
                    depth += (t[b] == '(')-(t[b] == ')')
                    if not depth:
                        models[what, 'call', what+re.sub(r'\s+', ' ', t[a:b+1])] = True
                        break
        if not found and what in missing.get('call', ()):
            models[what, 'statement', what+'();'] = models[what, 'call', what+'()'] = True
    return Known(tuple(missing.get('number', ())), tuple(missing.get('global', ())), {**calls, **dict.fromkeys(missing.get('call', ()))}, tuple(models), head)
