"""Source templates: one C text with marked alternatives.

    [[a~~b~~c]]        one of the texts. They may be empty and may contain further choices. `||` separates too, but the C
                       operator || then needs a space in front
    [[name=a~~b]]      the same, with a name
    [[name?a~~b]]      follows the choice `name`: the same alternative number, so a declaration and its uses go together
    <<                 on lines of their own around plain declarations: their order is sampled too
    >>

A version is a genome: {choice: number, (block, declared name): sort key}. Sort keys stay when a choice adds or removes a
name, so a change of structure does not scramble the order of the others.

From mdk_recon@f365f89:tools/forms.py, same behaviour for the same random numbers.
"""
import re
from functools import lru_cache

NAME = re.compile(r'(\w+)([=?])(?!=)')
DECLARATION = re.compile(r'((?:const |unsigned |signed )*(?:struct\s*\w*\s*\{.*\}|(?:struct )?\w+))'
                         r'(?:\s+|(?=[*(]))([*(\s]*[A-Za-z_].*)$', re.S)


def parse(text, i=0, depth=0):
    """A sequence of strings and choices (name, kind, [sequence])."""
    seq, buf, alts, index = [], '', [], 0                              # index: open [ of C code, so x[y[i]] does not end a choice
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
            index += (text[i] == '[')-(text[i] == ']' and index > 0)
            buf += text[i]
            i += 1
    if depth:
        raise ValueError('a choice [[ is not closed')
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
                    out += [(m[1], d, re.search(r'[A-Za-z_]\w*', d)[0]) for d in (m[2], *part[1:])]
                part = []
    if block[at:].strip():
        raise ValueError('no ; after '+block[at:].strip())
    return out


class Template:
    """size: {choice: number of alternatives}. text: {choice: [short text of each alternative]}."""

    def __init__(self, text):
        text = text.replace('\r\n', '\n')
        if re.search(r'(?m)(?:\]\]|~~|\|\||[=?])[ \t]*<<[ \t]*$', text):
            raise ValueError('<< must stand on its own line')
        blocks = [0]

        def mark(m):
            blocks[0] += 1
            return f'<<{blocks[0]}\n'
        marked = re.sub(r'(?m)^[ \t]*<<[ \t]*\n', mark, text.strip()+'\n')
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
        for name, count in followers:
            if self.size.get(name) != count:
                raise ValueError(f'[[{name}?..]] has {count} alternatives, its choice has {self.size.get(name)}')

    def express(self, g, rng):
        """(text, choices in use, [names per declaration block]).

        A name without a sort key gets one: that of the same name in another block, else a random one, often near the names
        of the same type. g is completed in place."""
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
            declared, block, near = items(m[2]), m[1], {}
            for kind, _, name in declared:
                if (block, name) not in g:
                    other = [g[k] for k in g if isinstance(k, tuple) and k[1] == name]
                    if kind not in near:
                        near[kind] = rng.random()
                    g[block, name] = other[0] if other else near[kind]+rng.random()/50 if rng.random() < .6 else rng.random()
            declared = sorted(declared, key=lambda x: g[block, x[2]])
            blocks.append([(block, name) for _, _, name in declared])
            rows = []
            for kind, declarator, _ in declared:
                if rows and rows[-1][0] == kind and '=' not in declarator+rows[-1][1][-1]:
                    rows[-1][1].append(declarator)
                else:
                    rows.append((kind, [declarator]))
            return ''.join(f'    {kind} {", ".join(ds)};\n' for kind, ds in rows)
        text = re.sub(r'(?ms)^<<(\d+)\n(.*?)^[ \t]*>>[ \t]*\n', ordered, render(self.seq)).rstrip('\n')
        return text, used, blocks
