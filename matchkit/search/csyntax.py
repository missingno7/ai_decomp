"""One C function body as a tree whose nodes keep their place in the text. No types are checked and macros stay calls.

From rayman_recon@3c09836:tools/bsearch_ops.py, with the type names as a parameter and lists of declarations that the caller can read.
"""
import re

TOK = re.compile(r'''\s+|(?P<num>(?:0[xX][0-9a-fA-F]+|(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?)[uUlLfF]*)|(?P<id>(?:::)?[A-Za-z_]\w*(?:::~?[A-Za-z_]\w*)*)|
(?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(?P<op>->|\+\+|--|<<=|>>=|<<|>>|<=|>=|==|!=|&&|\|\||[-+*/%&|^]=|\.\.\.|[^\s\w])''', re.X)
BIN = [('||',), ('&&',), ('|',), ('^',), ('&',), ('==', '!='), ('<', '>', '<=', '>='), ('<<', '>>'),
       ('+', '-'), ('*', '/', '%')]
TYPES = {'int', 'char', 'short', 'long', 'float', 'double', 'unsigned', 'signed', 'void', 'struct', 'union', 'const', 'enum', 'typedef',
         'static', 'register', 'extern', 'volatile'}
CASTS = {'static_cast', 'reinterpret_cast', 'const_cast', 'dynamic_cast'}
ASSIGN = {'=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>='}
FLIP = {'<': '>', '>': '<', '<=': '>=', '>=': '<=', '==': '==', '!=': '!='}
NEG = {'<': '>=', '>': '<=', '<=': '>', '>=': '<', '==': '!=', '!=': '=='}


class N:
    """kind, operator or name, start, end, children"""
    __slots__ = ('k', 'op', 'a', 'b', 'c')

    def __init__(self, k, op, a, b, c=()):
        self.k, self.op, self.a, self.b, self.c = k, op, a, b, list(c)

    def walk(self):
        yield self
        for x in self.c:
            yield from x.walk()


class Parser:
    def __init__(self, text, types=()):
        self.t = text
        masked = re.sub(r'(?m)^[ \t]*#.*$', lambda m: ' '*len(m[0]), strip_comments(text))
        self.toks = [(m.lastgroup, m[0], m.start(), m.end()) for m in TOK.finditer(masked) if m.lastgroup]
        self.i = 0
        self.types = TYPES | set(types)

    def peek(self, k=0):
        return self.toks[self.i+k][1] if self.i+k < len(self.toks) else ''

    def next(self):
        x = self.toks[self.i]
        self.i += 1
        return x

    def need(self, s):
        x = self.next()
        if x[1] != s:
            raise ValueError(f'expected {s} got {x[1]} at {x[2]}')
        return x

    def pos(self):
        return self.toks[self.i][2]

    def last(self):
        return self.toks[self.i-1][3]

    # statements
    def block(self):
        a = self.need('{')[2]
        out = []
        while self.peek() != '}':
            out.append(self.stmt())
        self.next()
        return N('block', '', a, self.last(), out)

    def is_decl(self):
        g, s, _, _ = self.toks[self.i]
        if s in self.types:
            return True
        if g != 'id' or s in ('return', 'goto', 'else', 'sizeof', 'delete', 'new', 'throw'):
            return False
        j = 1
        while self.peek(j) == '*':
            j += 1
        if self.i+j < len(self.toks) and self.toks[self.i+j][0] == 'id' and self.peek(j+1) in ('=', ';', ',', '['):
            return True
        return j == 1 and self.i+1 < len(self.toks) and self.toks[self.i+1][0] == 'id'

    def stmt(self):
        s, a = self.peek(), self.pos()
        if s == '{':
            return self.block()
        if s == ';':
            self.next()
            return N('empty', '', a, self.last())
        if s in ('if', 'while', 'switch'):
            self.next()
            self.need('(')
            c = self.expr()
            self.need(')')
            kids = [c, self.stmt()]
            if s == 'if' and self.peek() == 'else':
                self.next()
                kids.append(self.stmt())
            return N(s, '', a, self.last(), kids)
        if s == 'for':
            self.next()
            self.need('(')
            parts = []
            for end in (';', ';', ')'):
                if not parts and self.peek() != end and self.is_decl():    # C++: for (int i = 0; ..). Kept whole: nothing in it is edited
                    b = self.pos()
                    while self.peek() != ';':
                        self.skip() if self.peek() in ('(', '[') else self.next()
                    parts.append(N('raw', 'decl', b, self.last()))
                else:
                    parts.append(N('none', '', self.pos(), self.pos()) if self.peek() == end else self.expr())
                self.need(end)
            body = self.stmt()
            return N('for', '', a, self.last(), [*parts, body])
        if s == 'do':
            self.next()
            body = self.stmt()
            self.need('while')
            self.need('(')
            c = self.expr()
            self.need(')')
            self.need(';')
            return N('do', '', a, self.last(), [c, body])
        if s in ('case', 'default'):
            while self.next()[1] != ':':
                pass
            return N('label', '', a, self.last())
        if self.toks[self.i][0] == 'id' and self.peek(1) == ':':
            self.next()
            self.next()
            return N('label', '', a, self.last())
        if s in ('break', 'continue', 'goto'):
            while self.next()[1] != ';':
                pass
            return N(s, '', a, self.last())
        if s == 'return':
            self.next()
            kids = [] if self.peek() == ';' else [self.expr()]
            self.need(';')
            return N('return', '', a, self.last(), kids)
        if self.is_decl():
            return self.decl()
        e = self.expr()
        if self.peek() != ';':
            if e.k != 'call':
                raise ValueError(f'expected ; at {self.pos()} got {self.peek()}')
            return N('macro', '', a, self.last())    # statement macro without semicolon
        self.next()
        return N('expr', '', a, self.last(), [e])

    def decl(self):
        a = self.pos()
        while self.peek() in self.types or self.peek() == '{' or self.peek(1) not in ('=', ';', ',', '[', '*') and self.peek() not in ('*', '(', ';'):
            if self.next()[1] == '{':                                  # struct { .. } x;
                depth = 1
                while depth:
                    depth += {'{': 1, '}': -1}.get(self.next()[1], 0)
            if self.i >= len(self.toks):
                raise ValueError('declaration')
        # a typedef name directly before '*' belongs to the type
        if self.toks[self.i][0] == 'id' and self.peek(1) == '*':
            self.next()
        if self.peek() == '(' or self.peek(1) == '(':              # function pointer or prototype: opaque
            while self.next()[1] != ';':
                pass
            return N('decl', self.t[a:self.last()], a, self.last())
        if self.peek() == ';':                                         # enum { A, B };
            self.next()
            return N('decl', self.t[a:self.last()], a, self.last())
        ty = self.t[a:self.last()] if self.last() > a else ''
        items = []
        while True:
            b = self.pos()
            stars = 0
            while self.peek() == '*':
                stars += 1
                self.next()
            if self.peek() == '(':
                raise ValueError('function pointer declaration')
            nm = self.next()
            while self.peek() == '[':
                d = 0
                while True:
                    x = self.next()[1]
                    d += (x == '[')-(x == ']')
                    if not d:
                        break
            e = self.last()
            init = []
            if self.peek() == '=':
                self.next()
                if self.peek() == '{':
                    d = 0
                    while True:
                        x = self.next()[1]
                        d += (x == '{')-(x == '}')
                        if not d:
                            break
                    init = [N('init', '', e, self.last())]
                else:
                    init = [self.assign()]
            items.append(N('item', (nm[1], '*'*stars, '[' in self.t[nm[3]:e]), b, self.last(), init))
            if self.peek() == ',':
                self.next()
                continue
            self.need(';')
            return N('decl', ty, a, self.last(), items)

    # expressions
    def expr(self):
        a = self.assign()
        while self.peek() == ',':
            self.next()
            b = self.assign()
            a = N('bin', ',', a.a, b.b, [a, b])
        return a

    def assign(self):
        l = self.cond()
        if self.peek() in ASSIGN:
            op = self.next()[1]
            r = self.assign()
            return N('assign', op, l.a, r.b, [l, r])
        return l

    def cond(self):
        c = self.binary(0)
        if self.peek() == '?':
            self.next()
            x = self.expr()
            self.need(':')
            y = self.cond()
            return N('cond', '', c.a, y.b, [c, x, y])
        return c

    def binary(self, lv):
        if lv == len(BIN):
            return self.unary()
        l = self.binary(lv+1)
        while self.peek() in BIN[lv]:
            op = self.next()[1]
            r = self.binary(lv+1)
            l = N('bin', op, l.a, r.b, [l, r])
        return l

    def fptr_cast(self):
        # (type (*)(...)) or (type (CONV *)(...))
        j = 1
        while self.peek(j) == '*' or self.i+j < len(self.toks) and self.toks[self.i+j][0] == 'id':
            j += 1
        if j == 1 or self.peek(j) != '(':
            return 0
        k = j+1
        while self.i+k < len(self.toks) and self.toks[self.i+k][0] == 'id':
            k += 1
        if self.peek(k) != '*' or self.peek(k+1) != ')' or self.peek(k+2) != '(':
            return 0
        d, k = 0, 0
        while True:
            d += (self.peek(k) == '(')-(self.peek(k) == ')')
            k += 1
            if not d:
                return k

    def is_cast(self):
        if self.peek() != '(':
            return False
        j, n = 1, 0
        while self.i+j < len(self.toks) and self.toks[self.i+j][0] == 'id':
            j += 1
            n += 1
        if not n:
            return False
        st = 0
        while self.peek(j) == '*':
            j += 1
            st += 1
        if self.peek(j) != ')':
            return False
        if self.peek(1) in self.types or st or n > 1:
            return True
        g = self.toks[self.i+j+1] if self.i+j+1 < len(self.toks) else ('', '')
        return g[0] in ('id', 'num', 'str')

    def unary(self):
        s, a = self.peek(), self.pos()
        if self.is_cast():
            while self.next()[1] != ')':
                pass
            ty = self.t[a:self.last()]
            e = self.unary()
            return N('cast', ty, a, e.b, [e])
        if s in ('-', '+', '!', '~', '*', '&', '++', '--'):
            self.next()
            e = self.unary()
            return N('un', s, a, e.b, [e])
        if s == 'sizeof':
            self.next()
            if self.peek() == '(':
                d = 0
                while True:
                    x = self.next()[1]
                    d += (x == '(')-(x == ')')
                    if not d:
                        break
            else:
                self.unary()
            return N('num', 'sizeof', a, self.last())
        if s == 'delete':                                              # C++: delete p, delete [] p
            self.next()
            if self.peek() == '[' and self.peek(1) == ']':
                self.next(), self.next()
            e = self.unary()
            return N('un', 'delete', a, e.b, [e])
        if s == 'new':                                                 # C++: new T, new T[n], new T(a, b). Kept whole: nothing in it is edited
            self.next()
            while self.peek() in self.types or self.peek() == '*' or self.toks[self.i][0] == 'id' and self.peek(1) in ('[', '(', '*', ';', ')', ','):
                self.next()
            if self.peek() in ('[', '('):
                self.skip()
            return N('raw', 'new', a, self.last())
        if s in CASTS and self.peek(1) == '<':                         # C++: static_cast<T>(e)
            self.next()
            while self.next()[1] != '>':
                pass
            ty = self.t[a:self.last()]
            self.need('(')
            e = self.expr()
            self.need(')')
            return N('cast', ty, a, self.last(), [e])
        return self.postfix()

    def skip(self):
        """Over one bracketed group"""
        depth = 0
        while True:
            x = self.next()[1]
            depth += (x in '[(')-(x in '])')
            if not depth:
                return

    def postfix(self):
        g, s, a, b = self.next()
        if s == '(':
            e = self.expr()
            self.need(')')
            n = N('paren', '', a, self.last(), [e])
        elif g in ('id', 'num', 'str'):
            n = N(g, s, a, b)
            while g == 'str' and self.i < len(self.toks) and self.toks[self.i][0] in ('str',):
                n.b = self.next()[3]
        else:
            raise ValueError(f'unexpected {s} at {a}')
        while True:
            s = self.peek()
            if s == '[':
                self.next()
                e = self.expr()
                self.need(']')
                n = N('index', '', a, self.last(), [n, e])
            elif s == '(':
                self.next()
                args = []
                while self.peek() != ')':
                    if self.peek() == ',':                         # empty macro argument
                        self.next()
                        continue
                    args.append(self.assign())
                    if self.peek() == ',':
                        self.next()
                self.next()
                n = N('call', '', a, self.last(), [n]+args)
            elif s in ('.', '->'):
                self.next()
                f = self.next()
                n = N('field', f[1], a, f[3], [n])
            elif s in ('++', '--'):
                self.next()
                n = N('post', s, a, self.last(), [n])
            else:
                return n


def strip_comments(t):
    return re.sub(r'/\*.*?\*/|//[^\n]*', lambda m: re.sub(r'[^\n]', ' ', m[0]), t, flags=re.S)
