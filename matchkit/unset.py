"""Refuse versions that gain their bytes by being wrong.

unset() finds scalar locals whose first use in the text is a read. It is lexical: it does not follow paths, so it misses a
read on one branch only. For C89 bodies the flow analysis rayman_recon@4cbcc92:tools/bsearch_valid.py is stricter. From
mdk_recon@f365f89:tools/bsearch.py, which only sees declarations at the start of a line.
"""
import re

DECLARATION = re.compile(r'(?m)(?:^|(?<=[{;]))[ \t]*(?!return\b|goto\b|else\b|case\b|extern\b|static\b|typedef\b)'
                         r'(?:(?:const|unsigned|signed|struct|union|enum|register)\s+)*[A-Za-z_]\w*[ \t*]+([^;(){}]+);')


def unset(body, known=None):
    """A macro may assign its argument, but only to a name of the starting source (known), not to an invented one."""
    text = re.sub(r'(?s)/\*.*?\*/|"(?:\\.|[^"\\])*"', ' ', body)
    out = set()
    for m in DECLARATION.finditer(text):
        for k, part in enumerate(m[1].split(',')):
            n = re.fullmatch(r'[\s*]*([A-Za-z_]\w*)\s*', part)         # no array, no initialiser
            if not n:
                continue
            use = re.compile(r'(?<![\w.])(?<!->)'+n[1]+r'\b').search(text, m.end())
            if not use:
                continue
            before, after = text[:use.start()].rstrip(), text[use.end():].lstrip()
            pointer = '*' in part or not k and '*' in m[0][:m.start(1)-m.start()]
            through = before.endswith('*') or pointer and after[:1] == '['     # *p = x and p[i] = x read p
            if re.match(r'=(?!=)|\.|\[', after) and not through:
                continue
            if before.endswith('sizeof(') or re.search(r'(?<!&)&$', before):
                continue
            if re.search(r'\bfor\s*\([^;{}]*;[^;{}]*;[^;{}]*$', before):       # for (...; p = next)
                continue
            if (known is None or n[1] in known) and re.search(r'\b[A-Z][A-Z0-9_]{2,}\([^;]*$', text[m.end():use.start()]):
                continue
            out.add(n[1])
    return out
