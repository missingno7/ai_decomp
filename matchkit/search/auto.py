"""Write the template from one body: every local, loop, branch and statement gets the other forms a programmer could have written.

    text = template(body, types={'s16': 's16', 'byte': 'u8'})          types: typedefs of the project as s8 u8 s16 u16 s32 u32
                                                                       a name with None is a type that is no integer, such as a class
    run(Problem, args, text, start=True)                               begin at the body itself

The name of a choice begins with its kind, so a caller can say which kinds are likely: settings={'likely': {'loop': 5, 'order': 0}}.

  type, scope, inline, share, counter    of a local: its type, its block, its value in its place, one name with a local that is dead
                                         by then, a name of its own in each loop
  value                                  a new local for an expression that is used twice, is long or is an argument
  loop                                   for, while, do behind a test, do; the first statement before the loop
  side, tail                             which side of a branch comes first, if/else or ?:; the statement behind it inside both
  move, both, step, compound, split      across a call; a = b = 0; p[n++] = x; x += e; a sum in steps
  order, bound, address                  operands, also of && and ||; x > 5 or x >= 6, also x > a - 24; &a[i] or a + i
  cast                                   a sum cast to the type of its local, an argument cast to 16 bits, a cast left out
  choose                                 a switch as a chain of ifs and back
  alike                                  another function of a group that the caller names, such as abs, iabs, abs32_inline
  always                                 order of the declarations, of a run of assignments and of the cases of a switch

Meaning is not checked: only the bytes decide, so the search has to refuse versions that read unset locals. Forms that a compiler
always treats alike are left out, because each one makes the search longer: !x and x == 0, x << 3 and x * 8, a && b and two ifs, an
early return (measured for Watcom 9.5b only). Not written: pointers as indexes, other casts, a helper in place of an expression.

The idea and the choices for locals, loops and sums are from rayman_recon@3c09836:tools/autotpl.py.
"""
import collections
import re

from .csyntax import ASSIGN, FLIP, NEG, N, Parser, strip_comments

CLASSES = {'signed char': 's8', 'char': 'u8', 'unsigned char': 'u8', 'short': 's16', 'short int': 's16', 'signed short': 's16',
           'unsigned short': 'u16', 'unsigned short int': 'u16', 'int': 's32', 'signed int': 's32', 'signed': 's32', 'long': 's32',
           'long int': 's32', 'signed long': 's32', 'unsigned': 'u32', 'unsigned int': 'u32', 'unsigned long': 'u32', 'unsigned long int': 'u32'}
SPELLED = {'s8': 'signed char', 'u8': 'unsigned char', 's16': 'short', 'u16': 'unsigned short', 's32': 'int', 'u32': 'unsigned int'}
OTHER = {'s16': ('s32', 'u16', 'u8'), 's32': ('s16', 'u32', 'u8'), 'u16': ('s16', 'u32', 's32'), 'u32': ('s32', 'u16'), 'u8': ('s8', 's16', 's32'),
         's8': ('u8', 's16', 's32')}
FEW = {'s16': ('s32',), 's32': ('s16',), 'u16': ('s16',), 'u32': ('s32',), 'u8': ('s16',), 's8': ('s16',)}
PLAIN = ('id', 'num', 'str', 'paren', 'index', 'call', 'field', 'post')
STEPS = ('++', '--')
VALUES, MOVES, TEXT = 14, 12, 2500                                     # new locals, statements that may pass another one, longest branch written twice


def template(body, types=None, full=False, alike=()):
    """full: unsigned types too, every local on its own (else x and y share one type) and the order of & | ^.

    alike: groups of functions or macros that mean the same, (('abs', 'iabs'), ('max', 'MAX'))."""
    return Auto(body, types, full, alike).template()


def templates(bodies, types=None, full=False, alike=()):
    """One template for {function: body}, such as a helper and everything that expands it. The choices of function f end with __f."""
    return ''.join(f'@@ {n}\n'+re.sub(r'\[\[(\w+)=', rf'[[\1__{n}=', template(b, types, full, alike)) for n, b in bodies.items())


class Auto:
    def __init__(self, body, types=None, full=False, alike=()):
        self.alike = {n: [n, *(m for m in group if m != n)] for group in alike for n in group}
        self.t, self.full, types = strip_comments(body.replace('\r\n', '\n')).strip(), full, types or {}
        if re.search(r'(?m)^\s*#', self.t):
            raise ValueError('preprocessor lines in the body')
        if re.search(r'~~|\[\[', self.t) or any('||' in s for s in re.findall(r'"(?:\\.|[^"\\\n])*"', self.t)):
            raise ValueError('~~, [[ or a string with || in the body')
        names, types = types, {n: c for n, c in types.items() if c}     # a name without a class is a type for the parser only: a struct, a C++ class
        self.classes = {**CLASSES, **types}
        wide = {} if re.search(r'\bint\b', self.t) or not re.search(r'\blong\b', self.t) else {'s32': 'long', 'u32': 'unsigned long'}
        self.spelled = {**SPELLED, **wide, **{c: n for n, c in reversed(types.items())}}
        self.tree = Parser(self.t, names).block()
        self.count, self.memo, self.merged, self.moves, self.kept = 0, {}, {}, 0, []
        self.place, self.before, self.value = collections.defaultdict(list), collections.defaultdict(list), {}
        self.survey()
        self.introduce()

    def template(self):
        return self.block(self.tree, '').replace('[[[', '[ [[')+'\n'

    # ---- texts and choices
    def name(self, kind):
        self.count += 1
        return f'{kind}{self.count}'

    def gene(self, *alternatives, name=None, kind='order'):
        """A choice. Without a name of its own equal texts count once."""
        if name is None:
            alternatives = list(dict.fromkeys(alternatives))
            if len(alternatives) == 1:
                return alternatives[0]
            name = self.name(kind)
        return f'[[{name}='+'~~'.join(alternatives)+']]'

    def S(self, n):
        return re.sub(r'\s+', ' ', self.t[n.a:n.b])

    def type(self, d):
        return re.sub(r'\s+', ' ', d.op).strip()

    def others(self, text):
        c = self.classes[text]
        return [self.spelled[x] for x in (OTHER if self.full else FEW)[c] if self.spelled[x] != text]

    @staticmethod
    def steps(n):
        """Calls and everything that changes a variable. NAME(x) is a macro, and one in an expression is taken for a value"""
        return any(x.k in ('post', 'assign') or x.k == 'un' and x.op in STEPS or x.k == 'call' and not re.fullmatch('[A-Z][A-Z0-9_]+', x.c[0].op)
                   for x in n.walk())

    @staticmethod
    def changed(n):
        """Nodes that n writes to or takes the address of"""
        return [x.c[0] for x in n.walk() if x.k in ('post', 'assign') or x.k == 'un' and x.op in ('++', '--', '&')]

    @staticmethod
    def names(n):
        return {x.op for x in n.walk() if x.k == 'id'}

    # ---- locals
    def survey(self):
        self.blocks, self.decls, seen = [], {}, collections.Counter()

        def visit(n, chain, inside):
            if n.k == 'block':
                if not inside:
                    chain = [*chain, n]
                self.blocks.append(n)
            for it in n.c if n.k == 'decl' else ():
                seen[it.op[0]] += 1
                self.decls.setdefault(it.op[0], (n, it, chain))
            for x in n.c:
                visit(x, chain, n.k == 'switch')
        visit(self.tree, [], False)
        bodies = {id(n.c[1]) for n in self.tree.walk() if n.k == 'switch'}
        uses = {v: [n for n in self.tree.walk() if n.k == 'id' and n.op == v] for v in self.decls}
        loops = [n for n in self.tree.walk() if n.k in ('for', 'while', 'do')]
        self.fixed, scalar, span, scopes = set(), {}, {}, {}
        for v, (d, it, chain) in self.decls.items():
            ty, (_, stars, array) = self.type(d), it.op
            if seen[v] > 1 or array or re.search(r'\b(?:static|volatile|extern)\b' if stars else r'\b(?:static|const|volatile|extern)\b', ty) or not uses[v] or any(x.k == 'init' for x in it.c):
                self.fixed.add(v)
                continue
            a, b = min(n.a for n in uses[v]), max(n.b for n in uses[v])
            a = min(a, it.a) if it.c else a
            deep = min((x for x in self.blocks if x.a <= a and b <= x.b and id(x) not in bodies), key=lambda x: x.b-x.a)
            scopes[v] = list({id(x): x for x in (chain[-1], self.tree, deep)}.values())
            if not stars and ty in self.classes:
                scalar[v] = ty
            around = [n for n in loops if n.c[1 if n.k != 'for' else 3].a <= a and b <= n.c[1 if n.k != 'for' else 3].b]
            for n in loops:                                            # alive through a whole loop that contains only some of its uses
                if n not in around and any(n.a <= u.a < n.b for u in uses[v]):
                    a, b = min(a, n.a), max(b, n.b)
            span[v] = a, b, ty+stars, id(around[-1]) if around else 0
        self.shared, kept = {}, set()                                  # one name for two locals that are not alive together
        order = sorted(span, key=lambda v: span[v][0])
        for i, v in enumerate(order):
            for w in order[i+1:]:
                if span[v][2:] == span[w][2:] and span[v][1] <= span[w][0] and v not in self.shared and w not in {*self.shared, *kept}:
                    self.shared[w] = v
                    kept.add(v)
        self.own = []                                                  # a loop counter of its own
        for n in loops:
            first = n.c[0] if n.k == 'for' else N('none', '', 0, 0)
            while first.k == 'bin' and first.op == ',':
                first = first.c[-1]
            if first.k != 'assign' or first.op != '=' or first.c[0].k != 'id' or (v := first.c[0].op) not in scalar or v in {*self.shared, *kept}:
                continue
            if sum(n.a <= u.a < n.b for u in uses[v]) < len(uses[v]) and not any(x.a < n.a and n.b <= x.b for x, _, _ in self.own):
                self.own.append((n, v, f'{v}_{len(self.own)+2}'))
        self.inline = {}                                               # set once, used up to eight times: the expression itself
        sets = collections.defaultdict(list)
        for s in (s for b in self.blocks for s in b.c if s.k == 'expr' and s.c[0].k == 'assign' and s.c[0].c[0].k == 'id'):
            sets[s.c[0].c[0].op].append(s.c[0])
        written = {id(x) for x in self.changed(self.tree)}
        for v in scopes:
            it, one = self.decls[v][1], sets[v]
            value = one[0].c[1] if len(one) == 1 and not it.c and one[0].op == '=' else it.c[0] if it.c and not one else None
            rest = [n for n in uses[v] if not one or n is not one[0].c[0]]
            if value is not None and not self.steps(value) and 0 < len(rest) <= 8 and value.b-value.a <= 80 \
                    and not any(id(n) in written or n.a < value.a for n in rest) and v not in {*self.shared, *kept}:
                if v not in self.reach(value):                         # a = b; b = a; would go round for ever
                    self.inline[v] = value
        for v, where in scopes.items():
            line = self.declare(v, v, scalar)
            for i, b in enumerate(where):
                x = line if len(where) == 1 else self.gene(*(line if j == i else '' for j in range(len(where))), name='scope_'+v)
                for kind, group in (('inline_', self.inline), ('share_', self.shared)):
                    if v in group:
                        x = self.gene(x, '', name=kind+v)
                self.place[id(b)].append(x)
        for k, (_, v, new) in enumerate(self.own):
            self.place[id(self.tree)].append(self.gene('', self.declare(v, new, scalar), name=f'counter_{k}'))

    def reach(self, value):
        """Every name in an expression when the locals in it are replaced too"""
        seen, left = set(), self.names(value)
        while left:
            v = left.pop()
            seen.add(v)
            left |= (self.names(self.inline[v]) if v in self.inline else set())-seen
        return seen

    def declare(self, v, name, scalar):
        d, it, _ = self.decls[v]
        ty = self.type(d)
        if v not in scalar:
            return f'{ty} {it.op[1]}{name};'
        like = v if self.full else re.sub(r'(?<![a-z])(x|y|w|h|width|height|row|column|col)(?![a-z])', '0', v)+re.sub(r'\W', '_', ty)
        return self.gene(ty, *self.others(ty), name='type_'+like)+f' {name};'

    def local(self, n):
        for k, (loop, v, new) in enumerate(self.own):
            if v == n.op and loop.a <= n.a < loop.b:
                return self.gene(v, new, name=f'counter_{k}')
        return self.gene(n.op, self.shared[n.op], name='share_'+n.op) if n.op in self.shared else n.op

    def introduce(self):
        """New locals: the statement computes the value first"""
        found, later_if = [], {id(n.c[2]) for n in self.tree.walk() if n.k == 'if' and len(n.c) > 2}
        for b in self.blocks:
            rows = [s for s in b.c if s.k != 'decl']
            for i, s in enumerate(rows):
                if s.k not in ('expr', 'if', 'return', 'for') or not s.c or s.c[0].k == 'none' or id(s) in later_if:
                    continue
                head = s.c[0]
                no = {id(x) for x in self.changed(head)}
                no |= {id(z) for x in head.walk() if x.k == 'cond' or x.k == 'bin' and x.op in ('&&', '||') for y in x.c[1:] for z in y.walk()}
                args, seen = {id(y) for x in head.walk() if x.k == 'call' for y in x.c[1:]}, {}
                for e in head.walk():
                    if id(e) not in no and not self.steps(e) and not self.pointer(e) and (
                            e.k == 'bin' and e.op in ('+', '-', '*', '&', '>>', '<<', '/') or e.k in ('index', 'field')
                            or e.k == 'id' and id(e) in args and e.op not in self.decls):
                        t = self.S(e)
                        if 3 <= len(t) <= 70 and re.search(r'[A-Za-z_]', re.sub(r'0x\w+', '', t)):
                            seen.setdefault(t, []).append(e)
                for t, same in seen.items():
                    mine, written = self.names(same[0]), {z for x in self.changed(head) for z in self.names(x)}
                    if written & mine:                                 # p = p->next
                        continue
                    for s2 in rows[i+1:i+4]:                           # the same value in the next statements
                        if s2.k != 'expr' or any(x.k == 'call' for x in s2.walk()):
                            break
                        no2 = {id(x) for x in self.changed(s2)}
                        same += [x for x in s2.walk() if x.k == same[0].k and id(x) not in no2 and self.S(x) == t]
                        if {z for x in self.changed(s2) for z in self.names(x)} & mine:
                            break
                    if s.k == 'if' and not {z for x in self.changed(s) for z in self.names(x)} & mine:   # and everywhere behind the test
                        same += [x for y in s.c[1:] for x in y.walk() if x.k == same[0].k and self.S(x) == t]
                    found.append((-4*(len(same) > 1)-2*(same[0].k == 'bin')-(id(same[0]) in args), same[0].a, s, same))
        taken, per, k = set(), collections.Counter(), 0
        for _, _, s, same in sorted(found, key=lambda f: f[:2]):
            if k >= VALUES:
                break
            if per[id(s)] >= 4 or any(id(x) in taken for e in same for x in e.walk()):
                continue
            new = f'value{k}'
            while re.search(rf'\b{new}\b', self.t):
                new += '_'
            per[id(s)] += 1
            for e in same:
                taken |= {id(x) for x in e.walk()}
                self.value[id(e)] = k, new
            self.before[id(s)].append((k, new, same[0]))
            self.place[id(self.tree)].append(self.gene('', *(f'{self.spelled[c]} {new};' for c in ('s32', 's16')), name=f'value_{k}'))
            k += 1

    def pointer(self, e):
        """Certainly no number: a sum with a local pointer or array in it"""
        return any(x.k == 'id' and x.op in self.decls and any(self.decls[x.op][1].op[1:]) for _, x in self.chain(e))

    def first(self, s):
        """The assignments to the new locals that statement s uses"""
        return [self.gene('', *[f'{new} = {self.written(e)};']*2, name=f'value_{k}') for k, new, e in self.before.pop(id(s), [])]

    # ---- expressions
    def E(self, n):
        x = self.written(n)
        if id(n) not in self.value:
            return x
        k, new = self.value[id(n)]
        return self.gene(x, new, new, name=f'value_{k}')

    def written(self, n):
        """n itself, also where a new local has its value"""
        if id(n) not in self.memo:
            self.memo[id(n)] = self.form(n)
            self.keep(n)
        return self.memo[id(n)]

    def par(self, n):
        return self.E(n) if n.k in PLAIN else f'({self.E(n)})'

    def side(self, n):
        return self.par(n) if n.k in ('bin', 'cond', 'assign') else self.E(n)

    def left(self, n):
        return self.local(n) if n.k == 'id' and n.op in self.decls else self.E(n)

    def chain(self, n):
        """[(sign, term)] of a sum"""
        return [*self.chain(n.c[0]), (n.op, n.c[1])] if n.k == 'bin' and n.op in ('+', '-') else [('+', n)]

    def sum(self, terms):
        return ''.join((f' {s} ' if i else '')+(self.E(x) if x.k == 'bin' and x.op in ('*', '/', '%') else self.side(x))
                       for i, (s, x) in enumerate(terms))

    def orders(self, n):
        """Orders of a sum that begin with a positive term"""
        terms = self.chain(n)
        out = [terms]
        if len(terms) <= 5 and not any(self.steps(x) for _, x in terms):
            for i in range(len(terms)):
                for j in range(len(terms)):
                    q = terms[:]
                    q.insert(j, q.pop(i))
                    if q[0][0] == '+' and q not in out:
                        out.append(q)
        return out[:13]

    def form(self, n):
        k, op = n.k, n.op
        if k == 'id':
            if id(n) in self.merged:
                name, step = self.merged[id(n)]
                x = self.local(n) if op in self.decls else op
                return self.gene(x, x+step, name=name)
            if op in self.inline:
                return self.gene(op, self.par(self.inline[op]), name='inline_'+op)
            return self.local(n) if op in self.decls else op
        if k == 'post' and id(n) in self.merged:
            return self.gene(self.left(n.c[0])+op, self.left(n.c[0]), name=self.merged[id(n)][0])
        if k == 'bin' and op in ('+', '-'):
            return self.gene(*[self.sum(q) for q in self.orders(n)])
        if k == 'bin' and op in FLIP:
            return self.compare(n, op)
        if k == 'bin' and op in ('&&', '||'):
            return self.logic(n, op)
        if k == 'cast' and '*' not in op and not self.steps(n):
            return self.gene(self.copy(n), self.par(n.c[0]), kind='cast')
        if k == 'call' and n.c[0].k == 'id':
            return self.call(n)
        if k == 'bin' and (op == '*' or self.full and op in ('&', '|', '^')) and n.c[1].k != 'num' and not self.steps(n):
            a, b = n.c
            return self.gene(f'{self.E(a) if a.k == "bin" and a.op == op else self.side(a)} {op} {self.side(b)}', f'{self.side(b)} {op} {self.side(a)}')
        if k == 'un' and op == '&' and n.c[0].k == 'index' and n.c[0].c[0].k in ('id', 'field'):
            a, i = n.c[0].c
            return self.gene('&'+self.E(n.c[0]), f'{self.par(a)} + {self.par(i)}', kind='address')
        return self.copy(n)

    def logic(self, n, op):
        """The operands of a || b || c in another order"""
        terms, left = [n.c[1]], n.c[0]
        while left.k == 'bin' and left.op == op:
            terms.append(left.c[1])
            left = left.c[0]
        terms = [left, *reversed(terms)]
        texts, out = [self.E(x) for x in terms], []
        places = range(len(terms)) if len(terms) <= 4 and not any(self.steps(x) for x in terms) else (0,)
        for i in places:
            for j in places:
                q = texts[:]
                q.insert(j, q.pop(i))
                out.append(f' {op} '.join(q))
        return self.gene(*out)

    def call(self, n):
        name, args = n.c[0].op, []
        if name not in self.alike and not n.c[1:]:
            return self.copy(n)
        for x in n.c[1:]:
            t = self.E(x)
            whole = x.k in ('field', 'index') or x.k == 'bin' and x.op in ('+', '-', '*', '/', '%', '>>', '<<', '&')
            args.append(self.gene(t, f'({self.spelled["s16"]})({t})', kind='cast') if whole and not self.steps(x) and not self.pointer(x) else t)
        called = self.gene(*self.alike[name], name='alike_'+name) if name in self.alike else name
        return f'{called}({", ".join(args)})'

    def compare(self, n, op):
        """a op b, where op may be the opposite of what the text has"""
        a, b = n.c
        plain = f'{self.arith(a)} {op} {self.arith(b)}'
        if b.k == 'num' and op not in ('==', '!=') and re.fullmatch(r'0[xX][0-9a-fA-F]+|[1-9]\d*|0', b.op):
            other, k = {'>': ('>=', 1), '<': ('<=', -1), '>=': ('>', -1), '<=': ('<', 1)}[op]
            return self.gene(plain, f'{self.arith(a)} {other} {int(b.op, 0)+k}', kind='bound')
        if b.k == 'num' and op in ('==', '!=') and b.op == '0':        # the same for an unsigned value
            return self.gene(plain, f'{self.arith(a)} {"<=" if op == "==" else ">"} 0', kind='bound')
        terms = self.chain(b)
        if op not in ('==', '!=') and len(terms) > 1 and terms[-1][1].k == 'num' and re.fullmatch(r'[1-9]\d*', terms[-1][1].op) and not self.steps(n):
            other, k = {'>': ('>=', 1), '<': ('<=', -1), '>=': ('>', -1), '<=': ('<', 1)}[op]
            value = int(terms[-1][1].op)*(1 if terms[-1][0] == '+' else -1)+k
            rest = self.sum(terms[:-1])
            end = f' + {value}' if value > 0 else f' - {-value}' if value else ''
            return self.gene(plain, f'{self.arith(a)} {other} {rest}{end}', f'{self.arith(b)} {FLIP[op]} {self.arith(a)}', kind='bound')
        if b.k == 'un' and b.op == '-' and b.c[0].k == 'num':
            return self.gene(plain, plain+'U', kind='bound') if op in ('==', '!=') and b.c[0].op.isdigit() else plain
        if b.k != 'num' and a.k != 'num' and not self.steps(n):
            return self.gene(plain, f'{self.arith(b)} {FLIP[op]} {self.arith(a)}')
        return plain

    def arith(self, n):
        """A side of a comparison: a sum or product needs no brackets there"""
        return self.E(n) if n.k == 'bin' and n.op in ('+', '-', '*', '/', '%', '<<', '>>') else self.side(n)

    def opposite(self, n):
        if n.k == 'paren':
            return self.opposite(n.c[0])
        if n.k == 'bin' and n.op in NEG:
            return self.compare(n, NEG[n.op])
        if n.k == 'un' and n.op == '!':
            return self.E(n.c[0])
        return '!'+self.par(n)

    def copy(self, n):
        if n.k == 'str':
            return self.t[n.a:n.b]
        out, at = '', n.a
        for c in sorted(n.c, key=lambda c: c.a):
            out += self.gap(at, c.a)+self.E(c)
            at = c.b
        return out+self.gap(at, n.b)

    def gap(self, a, b):
        return re.sub(r'\s*\|\|\s*', ' || ', re.sub(r'\s+', ' ', self.t[a:b]))

    # ---- statements
    def step(self, e):
        """An assignment or a step whose value is not used"""
        if e.k == 'bin' and e.op == ',' and not any(x.k == 'call' for x in e.walk()):
            a, b = self.step(e.c[0]), self.step(e.c[1])
            return self.gene(f'{a}, {b}', f'{b}, {a}')
        if e.k != 'assign':
            return self.E(e)
        a, b = e.c
        x = self.left(a)
        if e.op != '=':
            out = f'{x} {e.op} {self.E(b)}'
            return out if self.steps(a) else self.gene(out, f'{x} = {x} {e.op[:-1]} {self.par(b)}', kind='compound')
        out, terms, kind = [f'{x} = {self.E(b)}'], self.chain(b), 'cast'
        value = b.c[0] if b.k == 'paren' else b
        if value.k == 'bin' and value.op+'=' in ASSIGN and value.op not in ('+', '-') and self.S(value.c[0]) == self.S(a) and not self.steps(a):
            kind = 'compound'
            out.append(f'{x} {value.op}= {self.E(value.c[1])}')
        if len(terms) > 1 and self.S(terms[0][1]) == self.S(a) and not self.steps(a):
            sign, kind = terms[1][0], 'compound'
            out.append(f'{x} {sign}= '+self.sum([(s if sign == '+' else '+' if s == '-' else '-', y) for s, y in terms[1:]]))
        ty = self.type(self.decls[a.op][0]) if a.k == 'id' and a.op in self.decls and not self.decls[a.op][1].op[1] else ''
        if ty in self.classes and b.k == 'bin' and b.op != ',':
            out.append(f'{x} = ({ty if self.classes[ty][1:] != "32" else self.spelled["s16"]})({self.E(b)})')
        return self.gene(*out, kind=kind)

    def simple(self, s):
        """An assignment that may change its place in a run"""
        return s.k == 'expr' and s.c[0].k == 'assign' and not any(self.steps(x) for x in s.c[0].c) and s.c[0].c[1].k != 'cond' \
            and not (s.c[0].c[1].k == 'paren' and s.c[0].c[1].c[0].k == 'cond')

    def assignment(self, s):
        e, p = s.c[0], ''.join(x+' ' for x in self.first(s))
        chain, v = [], e
        while v.k == 'assign' and v.op == '=':
            chain.append(v.c[0])
            v = v.c[1]
        if len(chain) > 1 and not any(self.steps(x) for x in (v, *chain)):
            each = [f'{self.left(x)} = {self.E(v)};' for x in chain]
            return p+self.gene(' = '.join(map(self.left, chain))+f' = {self.E(v)};', ' '.join(each), ' '.join(reversed(each)), kind='both')
        out = self.step(e)+';'
        a, b = e.c if e.k == 'assign' else (None, None)
        value = b.c[0] if b is not None and b.k == 'paren' else b
        if value is not None and value.k == 'cond' and e.op == '=' and not self.steps(a):
            c, p1, p2 = value.c
            x, test, y, z = self.left(a), self.E(c), self.E(p1), self.E(p2)
            out = self.gene(out, f'if ({test}) {x} = {y}; else {x} = {z};', *([f'{x} = {z}; if ({test}) {x} = {y};'] if not self.steps(p2) else []),
                            f'if ({self.opposite(c)}) {x} = {z}; else {x} = {y};', kind='side')
        if a is None or a.k != 'id' or a.op not in self.decls or e.op != '=':
            return p+out
        terms, x = self.chain(b), self.left(a)
        if 1 < len(terms) <= 4 and not self.steps(b) and a.op not in self.names(b):
            def behind(k):
                return f'{x} = {self.sum(terms[:-k])};'+''.join(f' {x} {s}= {self.E(y)};' for s, y in terms[-k:])
            forms = [out, *(behind(k) for k in sorted({1, len(terms)-1}))]
            if terms[-1][0] == '+':
                forms.append(f'{x} = {self.E(terms[-1][1])}; {x} += {self.sum(terms[:-1])};')
            if s.op:                                                   # as written in this body: the last s.op terms in steps of their own
                forms.insert(0, behind(s.op))
            out = self.gene(*forms, kind='split')
        return self.gene(p+out, '', name='inline_'+a.op) if a.op in self.inline else p+out

    def target(self, s):
        """(left side, right side) of a branch that is one assignment"""
        s = s.c[0] if s.k == 'block' and len(s.c) == 1 else s
        return s.c[0].c if s.k == 'expr' and s.c[0].k == 'assign' and s.c[0].op == '=' else None

    def either(self, s):
        x, y = (self.target(q) for q in s.c[1:3])
        return x and y and self.S(x[0]) == self.S(y[0]) and not self.steps(x[0])

    def keep(self, n):
        """Nodes are known by id, so one made here must not be freed"""
        self.kept.append(n)
        return n

    def branch(self, s, pad, extra=''):
        return self.block(s if s.k == 'block' else self.keep(N('block', '', s.a, s.b, [s])), pad, extra)

    def statement(self, s, pad, extra=''):
        return pad+self.write(s, pad, extra)

    def write(self, s, pad, extra):
        k = s.k
        if k == 'block':
            return self.block(s, pad)
        if k == 'expr':
            return self.assignment(s)
        if k == 'if':
            return self.condition(s, pad, extra)
        if k == 'for':
            i, c, e, body = s.c
            first = self.step(i) if i.k != 'none' else ''
            parts = [self.step(x) for x in i.c] if i.k == 'bin' and i.op == ',' else []
            return self.loop(s.op or 'for', first, parts, self.E(c) if c.k != 'none' else '', self.step(e) if e.k != 'none' else '', body, pad)
        if k in ('while', 'do'):
            c, body = s.c
            return self.loop(s.op or k, '', [], self.E(c), '', body, pad, self.steps(c))
        if k == 'switch':
            plain = f'switch ({self.E(s.c[0])}) '+(self.cases(s.c[1], pad) or self.branch(s.c[1], pad))
            chain = self.ifs(s, pad)
            return self.gene(plain, chain, kind='choose') if chain and len(plain)+len(chain) < 2*TEXT else plain
        if k == 'return' and s.c:
            return f'return {self.E(s.c[0])};'
        return s.op if k == 'text' else self.t[s.a:s.b]

    def ifs(self, s, pad):
        """A switch as a chain of ifs, or None"""
        x, rows, body = s.c[0], [], s.c[1].c if s.c[1].k == 'block' else []
        if self.steps(x) or x.k not in ('id', 'field', 'index', 'paren') or not body or body[0].k != 'label':
            return None
        for i, y in enumerate(body):
            if y.k == 'label':
                if not i or body[i-1].k in ('break', 'return', 'goto', 'continue'):
                    rows.append(([], []))
                elif body[i-1].k != 'label':                           # runs into the next case
                    return None
                rows[-1][0].append(self.S(y)[:-1].strip())
            elif y.k == 'decl':
                return None
            elif y.k != 'break' or i+1 < len(body) and body[i+1].k != 'label':
                rows[-1][1].append(y)
        last = [r for r in rows if 'default' in r[0]]
        if len(rows) > 5 or len(rows) == len(last) or any(n.k == 'break' for _, b in rows for y in b for n in y.walk()):
            return None
        out = []
        for labels, b in (*(r for r in rows if r not in last), *last):
            test = ' || '.join(f'{self.par(x)} == {n[4:].strip()}' for n in labels)
            inner = self.branch(self.keep(N('block', '', body[0].a, body[-1].b, b)), pad)
            out.append(inner if 'default' in labels else f'if ({test}) {inner}')
        return ' else '.join(out)

    def switch(self, s, pad):
        """if (x == A) .. else if (x == B) .. else .. as a switch, or None"""
        x, rows = None, []
        while s is not None:
            s = s.c[0] if s.k == 'block' and len(s.c) == 1 and s.c[0].k == 'if' else s
            tests = [s.c[0]] if s.k == 'if' else []
            while tests and tests[0].k == 'bin' and tests[0].op == '||':
                tests[:1] = tests[0].c
            good = [t for t in tests if t.k == 'bin' and t.op == '==' and (t.c[1].k == 'num' or t.c[1].k == 'id' and t.c[1].op.isupper())
                    and (x is None or self.S(t.c[0]) == self.S(x)) and not self.steps(t.c[0])]
            if not good or len(good) < len(tests) or len({self.S(t.c[0]) for t in good}) > 1:
                if not rows:
                    return None
                rows.append((['default'], s))
                break
            x = good[0].c[0]
            rows.append((['case '+self.S(t.c[1]) for t in good], s.c[1]))
            s = s.c[2] if len(s.c) > 2 else None
        if len(rows) > 5 or len({n for r in rows for n in r[0]}) < sum(len(r[0]) for r in rows) \
                or any(n.k == 'break' for _, b in rows for n in b.walk()):
            return None
        deep = pad+'    '
        return f'switch ({self.E(x)}) {{\n'+''.join(f'{deep}{" ".join(n+":" for n in labels)} {self.branch(b, deep)} break;\n' for labels, b in rows)+pad+'}'

    def condition(self, s, pad, extra, inner=False):
        plain = self.branches(s, pad, extra)
        other = self.switch(s, pad) if not extra and not inner else None
        return self.gene(plain, other, kind='choose') if other and len(plain)+len(other) < 2*TEXT else plain

    def branches(self, s, pad, extra):
        c, a = s.c[0], s.c[1]
        b = s.c[2] if len(s.c) > 2 else None
        if b is None:
            return f'if ({self.E(c)}) {self.branch(a, pad, extra)}'
        if not extra and self.either(s):
            (l, p), (_, q) = self.target(a), self.target(b)
            l, test, p, q, safe = self.left(l), self.E(c), self.E(p), self.E(q), not self.steps(q)
            return self.gene(f'if ({test}) {l} = {p}; else {l} = {q};', f'{l} = ({test}) ? {p} : {q};',
                             *([f'{l} = {q}; if ({test}) {l} = {p};'] if safe else []), f'if ({self.opposite(c)}) {l} = {q}; else {l} = {p};', kind='side')
        if b.k == 'if' and (not extra or len(b.c) > 2):
            return f'if ({self.E(c)}) {self.branch(a, pad, extra)} else {self.condition(b, pad, extra, True)}'
        x, y = self.branch(a, pad, extra), self.branch(b, pad, extra)
        if len(x)+len(y) > TEXT:
            return f'if ({self.E(c)}) {x} else {y}'
        side = self.name('side')
        return f'if ({self.gene(self.E(c), self.opposite(c), name=side)}) {self.gene(x, y, name=side)} else {self.gene(y, x, name=side)}'

    def loop(self, kind, first, parts, test, after, body, pad, once=False):
        """once: the test changes something, so it cannot be written twice"""
        head, deep = first+'; ' if first else '', pad+'    '
        last, close = f'{deep}{after};\n' if after else '', f'{pad}}}'
        forms = {'while': (f'{head}while ({test or 1}) {{', last+close)}
        if kind == 'for' or after:
            forms['for'] = f'for ({first}; {test}; {after}) {{', close
        if kind == 'for' and first:
            forms['before'] = f'{first}; for (; {test}; {after}) {{', close
        if parts:
            forms['part'] = f'{parts[0]}; for ({parts[1]}; {test}; {after}) {{', close
        if test:
            forms['do'] = f'{head}do {{', f'{last}{pad}}} while ({test});'
            if not once:
                forms['guard'] = f'{head}if ({test}) do {{', f'{last}{pad}}} while ({test});'
        if any(n.k == 'continue' for n in body.walk()):                # it would skip the step or the test
            forms = {k: f for k, f in forms.items() if k == kind or kind == 'for' and k in ('before', 'part')}
        rows = [forms.pop(kind), *forms.values()]
        inner = self.branch(body, pad)[1:].rstrip()[:-1].rstrip(' ')
        if len(rows) == 1:
            return rows[0][0]+inner+rows[0][1]
        name = self.name('loop')
        return self.gene(*(h for h, _ in rows), name=name)+inner+self.gene(*(t for _, t in rows), name=name)

    def cases(self, body, pad):
        """The cases of a switch in any order, when none runs into the next"""
        parts, ends = [[]], ('break', 'return', 'goto', 'continue')
        for s in body.c if body.k == 'block' else ():
            if s.k == 'label' and parts[-1] and parts[-1][-1].k in ends:
                parts.append([])
            parts[-1].append(s)
        if len(parts) < 2 or any(s.k == 'decl' for p in parts for s in p) or any(p[0].k != 'label' for p in parts):
            return None
        if parts[-1][-1].k not in ends:
            parts[-1].append(self.keep(N('text', 'break;', 0, 0)))
        rows = ['\n'.join(self.rows(p, pad+'    ')) for p in parts]
        return '{\n<<:\n'+'\n--\n'.join(rows)+f'\n>>\n{pad}}}'

    def block(self, n, pad, extra=''):
        deep, lines, out, items = pad+'    ', list(self.place[id(n)]), [], []
        for s in n.c:
            if s.k != 'decl':
                items.append(s)
                continue
            if not s.c:
                out.append(deep+self.t[s.a:s.b])
            for it in s.c:
                kept = it.op[0] in self.fixed
                if kept and it.c and it.c[0].k != 'init' and not it.op[2] and not re.search(r'\b(?:static|const)\b', s.op):
                    kept = False                                       # its value keeps its place between the others
                    lines.append(f'{self.type(s)} {it.op[1]}{it.op[0]};')
                if kept:
                    lines.append(f'{self.type(s)} {self.S(it)};')
                elif it.c:                                             # the initialiser as an assignment
                    name = N('id', it.op[0], it.a, it.a)
                    items.append(self.keep(N('expr', '', it.a, it.b, [N('assign', '=', it.a, it.b, [name, it.c[0]])])))
        if lines:
            out += ['<<', *(deep+x for x in lines), '>>']
        out += self.rows(self.fold(items), deep)
        return '{\n'+'\n'.join(out+([deep+extra] if extra else []))+f'\n{pad}}}'

    def rows(self, items, pad):
        """The lines of statements in a row, with the choices that concern more than one of them"""
        out, run, i = [], [], 0

        def flush():
            out.extend(['<<;', *run, '>>'] if len(run) > 1 else run)
            run.clear()

        def put(line, sortable=False):
            if not sortable:
                flush()
            (run if sortable else out).append(line)
        while i < len(items):
            s, after = items[i], items[i+1] if i+1 < len(items) else None
            if step := self.stepped(s, after):                         # before anything is written with these names in it
                self.merged[id(step[0])] = self.name('step'), step[1]
            for line in self.first(s):                                 # in the run, so it can be computed earlier
                put(pad+line, True)
            two, follow = self.pair(s, after, items[i+2] if i+2 < len(items) else None, pad), None
            if two:
                for line, sortable in two[1]:
                    put(line, sortable)
                i += two[0]
                continue
            if s.k == 'expr' and s.c[0].k == 'assign':
                here = [n for n in s.walk() if n.k == 'post' and n.c[0].k == 'id']
                if len(here) == 1 and sum(n.k == 'id' and n.op == here[0].c[0].op for n in s.walk()) == 1:
                    name = self.name('step')                           # p[n++] = x; as two statements
                    self.merged[id(here[0])] = name, here[0].op
                    follow = self.gene('', self.left(here[0].c[0])+here[0].op+';', name=name)
            put(pad+self.assignment(s) if s.k == 'expr' else self.statement(s, pad), self.simple(s))
            if follow:
                put(pad+follow)
            i += 1
        flush()
        return out

    def stepped(self, s, after):
        """(the only n in s, '++') for s(n); n++;"""
        v = self.single(after) if after is not None else None
        if not v or s.k != 'expr' or s.c[0].k not in ('assign', 'call') or v[0] in self.inline:
            return None
        here = [n for n in s.walk() if n.k == 'id' and n.op == v[0]]
        return (here[0], v[1]) if len(here) == 1 and here[0] is not s.c[0].c[0] and id(here[0]) not in self.value else None

    def pair(self, s, after, later, pad):
        """(number of statements, [(line, may move in its run)]) for statements that are written together, or None"""
        if s.k == 'if' and len(s.c) > 2 and not self.either(s):
            if after is not None and self.simple(after) and s.b-s.a < 900:     # the statement behind the branches, or in each of them
                name, x = self.name('tail'), self.assignment(after)
                return 2, [(self.statement(s, pad, self.gene('', x, name=name)), False), (pad+self.gene(x, '', name=name), False)]
            if q := self.ending(s):
                name, x = self.name('tail'), self.assignment(q[0])
                return 1, [(self.statement(q[1], pad, self.gene(x, '', name=name)), False), (pad+self.gene('', x, name=name), False)]
        if after is None:
            return None
        if step := self.stepped(s, after):                             # p[n] = x; n++;
            return 2, [(pad+self.assignment(s), False), (pad+self.gene(self.step(after.c[0])+';', '', name=self.merged[id(step[0])][0]), False)]
        if self.simple(s) and self.simple(after):
            (a, x), (b, y) = s.c[0].c, after.c[0].c
            if s.c[0].op == after.c[0].op == '=' and self.S(x) == self.S(y) and not {self.S(a), self.S(b)} & self.inline.keys() \
                    and self.S(a) not in self.S(y) and id(after) not in self.before:
                name, a, b, x = self.name('both'), self.left(a), self.left(b), self.E(x)
                return 2, [(pad+self.gene(f'{a} = {x};', f'{a} = {b} = {x};', f'{b} = {a} = {x};', name=name), True),
                           (pad+self.gene(f'{b} = {x};', '', '', name=name), True)]
        if self.simple(s) != self.simple(after) and self.moves < MOVES and not (later is not None and self.stepped(after, later)):
            one, two = (s, after) if self.simple(s) else (after, s)
            if two.k == 'expr' and two.c[0].k in ('call', 'assign') and not self.names(one.c[0].c[0]) & self.names(two) \
                    and not {z for n in self.changed(two) for z in self.names(n)} & self.names(one):
                self.moves += 1                                        # an assignment on the other side of a call
                name, x = self.name('move'), self.assignment(one)
                here, there = (x, ''), ('', x)
                return 2, [(pad+self.gene(*(here if one is s else there), name=name), True), (self.statement(two, pad), False),
                           (pad+self.gene(*(there if one is s else here), name=name), True)]
        return None

    def single(self, s):
        """(name, '++' or '--') of a statement that only steps a variable"""
        e = s.c[0] if s.k == 'expr' else None
        if e is not None and e.k in ('post', 'un') and e.op in STEPS and e.c[0].k == 'id':
            return e.c[0].op, e.op
        if e is not None and e.k == 'assign' and e.op in ('+=', '-=') and e.c[0].k == 'id' and self.S(e.c[1]) == '1':
            return e.c[0].op, e.op[0]*2
        return None

    def ending(self, s):
        """(last statement, the branches without it) when both branches end alike"""
        if any(x.k != 'block' or len(x.c) < 2 for x in s.c[1:]):
            return None
        a, b = s.c[1:]
        if not self.simple(a.c[-1]) or self.S(a.c[-1]) != self.S(b.c[-1]):
            return None
        parts = [N('block', '', x.a, x.b, x.c[:-1]) for x in (a, b)]
        for x, y in zip((a, b), parts):
            self.place[id(y)] = self.place[id(x)]
        return a.c[-1], self.keep(N('if', '', s.a, s.b, [s.c[0], *parts]))

    def fold(self, items):
        """x = a; x += b; as one statement, and i = 0; while (i < n) { ..; i++; } as one loop. Their first form is the one written here"""
        out = []
        for s in items:
            if s.k == 'if' and len(s.c) == 2:                          # if (c) do { } while (c);
                inner = s.c[1].c[0] if s.c[1].k == 'block' and len(s.c[1].c) == 1 else s.c[1]
                if inner.k == 'do' and self.S(inner.c[0]) == self.S(s.c[0]) and not self.steps(s.c[0]) and not self.before.get(id(s)):
                    s = self.keep(N('while', 'guard', s.a, s.b, inner.c))
            p = out[-1] if out else None
            new = self.joined(p, s) if p is not None and self.simple(p) and p.c[0].op == '=' and p.c[0].c[0].k == 'id' else None
            if new is None:
                out.append(s)
                continue
            self.before[id(self.keep(new))] = self.before.pop(id(p), [])
            out[-1] = new
        return out

    def joined(self, p, s):
        x, value = p.c[0].c
        if self.simple(s) and s.c[0].op in ('+=', '-=') and s.c[0].c[0].k == 'id' and s.c[0].c[0].op == x.op and x.op in self.decls \
                and len(self.chain(value)) < 4 and x.op not in self.names(value) | self.names(s.c[0].c[1]) and not self.before.get(id(s)):
            total = N('bin', s.c[0].op[0], value.a, s.b, [value, s.c[0].c[1]])
            return N('expr', (p.op or 0)+1, p.a, s.b, [N('assign', '=', p.a, s.b, [x, total])])
        body = s.c[1] if s.k in ('while', 'do') else None
        if body is None or body.k != 'block' or len(body.c) < 2 or body.c[-1].k != 'expr' or x.op in self.inline:
            return None
        e, k = body.c[-1].c[0], 1
        while k < 3 and len(body.c) > k+1 and self.single(body.c[-1]) and self.single(body.c[-1-k]):   # i++; p++;
            k += 1
            e = N('bin', ',', body.c[-k].a, e.b, [body.c[-k].c[0], e])
        if x.op not in self.names(s.c[0]) or not (self.single(body.c[-1]) or e.k == 'assign') or self.before.get(id(body.c[-1])) \
                or x.op not in {z for n in self.changed(e) for z in self.names(n)} or self.steps(s.c[0]) or any(n.k == 'continue' for n in body.walk()):
            return None
        inner = N('block', '', body.a, body.b, body.c[:-k])
        self.place[id(inner)] = self.place[id(body)]
        return N('for', s.op or s.k, p.a, s.b, [p.c[0], s.c[0], e, inner])
