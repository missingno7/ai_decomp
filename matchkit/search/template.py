"""Source templates: one C text with marked alternatives.

    [[a~~b~~c]]        one of the texts. They may be empty and may contain further choices. `||` separates too, but the C
                       operator || then needs a space in front
    [[name=a~~b]]      the same, with a name
    [[name?a~~b]]      follows the choice `name`: the same alternative number, so a declaration and its uses go together
    <<                 on lines of their own around plain declarations: their order is sampled too
    >>
    <<;                the same around assignments. One per line, deeper indented lines belong to it. One that mentions what an
    >>                 earlier one sets, or sets what an earlier one mentions, stays behind it. Only the text is seen: calls and
                       stores that may overlap are for the author to keep out
    <<:                pieces of text in any order, separated by lines that contain only --. They may contain other blocks
    --
    >>

A version is a genome: {choice: number, (block, declared name): sort key}. Sort keys stay when a choice adds or removes a
name, so a change of structure does not scramble the order of the others.

From mdk_recon@f365f89:tools/forms.py, same behaviour for the same random numbers.
"""
import re
from functools import lru_cache

NAME = re.compile(r'(\w+)([=?])(?!=)')
BLOCK = re.compile(r'(?m)^<<(\d+)([;:]?)\n((?:(?!<<\d+[;:]?$|[ \t]*>>[ \t]*$).*\n)*)[ \t]*>>[ \t]*(?:\n|\Z)')   # one without another inside
BEFORE = 'const', 'volatile', 'far', '_far', '__far', 'near', '_near', '__near', 'huge', '_huge', '__huge'     # in front of a name
DECLARATION = re.compile(r'((?:const |static |register |volatile |unsigned |signed )*(?:(?:struct|union)\s*\w*\s*\{.*\}|(?:struct |union |enum )?\w+(?: int\b)?))'
                         r'(?:\s+|(?=[*(]))([*(\s]*[A-Za-z_].*)$', re.S)


def parse(text, i=0, depth=0):
    """A sequence of strings and choices (name, kind, [sequence])."""
    start, seq, buf, alts, index = i, [], '', [], 0                              # index: open [ of C code, so x[y[i]] does not end a choice
    while i < len(text):
        if text.startswith('[[', i):
            seq.append(buf)
            buf = ''
            m = NAME.match(text, i+2)
            alternatives, i = parse(text, m.end() if m else i+2, depth+1)
            seq.append((m[1] if m else None, m[2] if m else '=', alternatives))
        elif depth and (text.startswith('~~', i) or text.startswith('||', i) and text[i-1] != ' '):
            seq.append(buf)
            alts.append(seq)
            seq, buf = [], ''
            i += 2
        elif depth and not index and text.startswith(']]', i):
            seq.append(buf)
            alts.append(seq)
            return alts, i+2
        else:
            if text[i-1:i+2] != f"'{text[i]}'":                        # not the character '['
                index += (text[i] == '[')-(text[i] == ']' and index > 0)
            buf += text[i]
            i += 1
    if depth:
        line = text.count('\n', 0, start)
        raise ValueError(f'a choice [[ is not closed, line {line+1}: {text.split(chr(10))[line].strip()[:80]}')
    return seq+[buf], i


def number(seq, count):
    """Give every unnamed choice the name c1, c2, ..."""
    out = []
    for x in seq:
        if isinstance(x, str):
            out.append(x)
            continue
        name, kind, alternatives = x
        if name is None:
            count[0] += 1
            name = f'c{count[0]}'
        out.append((name, kind, [number(a, count) for a in alternatives]))
    return out


@lru_cache(maxsize=None)
def items(block):
    """[(type, declarator, name)] of the declarations in one block."""
    out, depth, at, part = [], 0, 0, []
    for i, ch in enumerate(block):
        depth += (ch in '({[')-(ch in ')}]')
        if ch in ',;' and not depth:
            part.append(block[at:i].strip())
            at = i+1
            if ch == ';':
                if part[0]:
                    m = DECLARATION.match(part[0])
                    if not m:
                        raise ValueError('not a declaration: '+part[0])
                    out += [(m[1], d, next(x for x in re.findall(r'[A-Za-z_]\w*', d) if x not in BEFORE)) for d in (m[2], *part[1:])]
                part = []
    if block[at:].strip():
        raise ValueError('no ; after '+block[at:].strip())
    return out


SET = re.compile(r'\s*([^=;]+?)\s*(?:(?:[-+*/%&|^]|<<|>>)=|(?<![<>!=])=)(?!=)')


@lru_cache(maxsize=None)
def statements(block):
    """[(text, name, {numbers of the statements it has to follow})] of the assignments in one block."""
    texts, margin = [], None
    for line in block.split('\n'):
        if not line.strip():
            continue
        depth = len(line)-len(line.lstrip())
        if margin is None or depth <= margin:
            margin = depth
            texts.append(line+'\n')
        else:
            texts[-1] += line+'\n'
    out, seen = [], []

    def uses(flat, words, left):                                       # p->x and a[i] count where the same text appears
        return left in words if re.fullmatch(r'\w+', left) else left in flat
    for text in texts:
        sets = []
        for part in text.split(';'):
            at = 0
            while m := SET.match(part, at):                            # a = b = 0 sets two
                sets.append(re.sub(r'\s+', '', m[1]))
                at = m.end()
        if not SET.match(text) or not text.rstrip().endswith(';'):
            raise ValueError('not an assignment: '+text.strip())
        words, flat = set(re.findall(r'[A-Za-z_]\w*', text)), re.sub(r'\s+', '', text)
        after = {i for i, (_, old, f, w) in enumerate(seen) if any(uses(flat, words, x) for x in old) or any(uses(f, w, x) for x in sets)}
        out.append((text, sets[0]+'='*sum(n == sets[0] for n, *_ in seen), after))
        seen.append((sets[0], sets, flat, words))
    return out


class Template:
    """size: {choice: number of alternatives}. text: {choice: [short text of each alternative]}."""

    def __init__(self, text):
        text = text.replace('\r\n', '\n')
        if re.search(r'(?m)(?:\]\]|~~|\|\||[=?])[ \t]*<<[;:]?[ \t]*$', text):
            raise ValueError('<< must stand on its own line')
        if '[[[' in text:
            line = next(x for x in text.split('\n') if '[[[' in x)
            raise ValueError(f'write x[ [[a~~b]] ] with a space, not [[[: {line.strip()[:80]}')
        blocks = [0]

        def mark(m):
            blocks[0] += 1
            return f'<<{blocks[0]}{m[1]}\n'
        marked = re.sub(r'(?m)^[ \t]*<<([;:]?)[ \t]*\n', mark, text.strip()+'\n')
        self.seq = number(parse(marked)[0], [0])
        self.size, self.text, followers = {}, {}, []

        def walk(seq):
            for x in seq:
                if isinstance(x, str):
                    continue
                name, kind, alternatives = x
                if kind == '?':
                    followers.append((name, len(alternatives)))
                elif self.size.setdefault(name, len(alternatives)) != len(alternatives):
                    raise ValueError(f'choice {name} is defined twice with different numbers of alternatives')
                if kind == '=':
                    self.text.setdefault(name, [''.join(y if isinstance(y, str) else '..' for y in a).strip()[:60]
                                                for a in alternatives])
                for a in alternatives:
                    walk(a)
        walk(self.seq)
        self.part, section = {}, [None]                                # {choice or number of a block: the functions (@@ lines) it stands in}
        self.kind = {k: re.match('[a-z]*', k)[0] for k in self.size}   # what auto.py calls it, and for a block names, run or pieces

        def owners(seq):
            for x in seq:
                if isinstance(x, str):
                    for m in re.finditer(r'(?m)^(?:@@ (\S+)|<<(\d+)([;:]?))', x):
                        section[0] = m[1] or section[0]
                        if m[2]:
                            self.part.setdefault(m[2], set()).add(section[0])
                            self.kind[m[2]] = {'': 'names', ';': 'run', ':': 'pieces'}[m[3]]
                else:
                    self.part.setdefault(x[0], set()).add(section[0])
                    for a in x[2]:
                        owners(a)
        owners(self.seq)
        for name, count in followers:
            if self.size.get(name) != count:
                raise ValueError(f'[[{name}?..]] has {count} alternatives, its choice has {self.size.get(name)}')

    def first(self):
        """The genome of the text as it stands: the first alternative everywhere and every block in its written order."""
        g = dict.fromkeys(self.size, 0)
        self.express(g)
        return g

    def express(self, g, rng=None):
        """(text, choices in use, [names per declaration block]).

        A name without a sort key gets one: that of the same name in another block, else a random one, often near the names
        of the same type. Without rng they keep the order of the text. g is completed in place."""
        used, blocks = set(), []

        def render(seq):
            out = []
            for x in seq:
                if isinstance(x, str):
                    out.append(x)
                else:
                    used.add(x[0])
                    out.append(render(x[2][g[x[0]]]))
            return ''.join(out)

        def ordered(m):
            if m[2] == ':':
                pieces = re.split(r'(?m)^[ \t]*--[ \t]*\n', m[3])
                return moved(m[1], [(p, p.strip().split('\n')[0], set()) for p in pieces])
            if m[2]:
                return moved(m[1], statements(m[3]))
            declared, block, near = items(m[3]), m[1], {}
            for n, (kind, _, name) in enumerate(declared):
                if rng is None:
                    g.setdefault((block, name), n/64)
                elif (block, name) not in g:
                    other = [g[k] for k in g if isinstance(k, tuple) and k[1] == name]
                    if kind not in near:
                        near[kind] = rng.random()
                    g[block, name] = other[0] if other else near[kind]+rng.random()/50 if rng.random() < .6 else rng.random()
            declared = sorted(declared, key=lambda x: g[block, x[2]])
            blocks.append([(block, name) for _, _, name in declared])
            rows = []
            for kind, declarator, _ in declared:
                if rows and rows[-1][0] == kind and declarator[0] not in '_cfhnv' and '=' not in declarator+rows[-1][1][-1]:
                    rows[-1][1].append(declarator)
                else:
                    rows.append((kind, [declarator]))
            return ''.join(f'    {kind} {", ".join(ds)};\n' for kind, ds in rows)

        def moved(block, rows):
            for n, (_, name, _) in enumerate(rows):
                g.setdefault((block, name), n/64 if rng is None else rng.random())
            left, out = dict(enumerate(rows)), []
            while left:                                                # the lowest key among those that may come now
                i = min((i for i, r in left.items() if not r[2] & left.keys()), key=lambda i: (g[block, left[i][1]], i))
                out.append(left.pop(i))
            blocks.append([(block, name) for _, name, _ in out])
            return ''.join(text for text, _, _ in out)
        text, n = render(self.seq), 1
        while n:
            text, n = BLOCK.subn(ordered, text)
        return text.rstrip('\n'), used, blocks
