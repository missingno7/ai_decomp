"""Functions in the text of a C or C++ file, without a full parser."""
import re

SECTION = re.compile(r'(?m)^@@ (\S+)[ \t]*\n')


def blank(text):
    """Comments, strings and preprocessor lines replaced by spaces of the same length."""
    return re.sub(r'(?sm)/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|^[ \t]*#(?:\\\n|[^\n])*',
                  lambda m: re.sub(r'[^\n]', ' ', m[0]), text)


KR = re.compile(r'\s*(?:[A-Za-z_]\w*[\s*]+)*[A-Za-z_]\w*\s*\([\w\s,]*\)\s*[A-Za-z_][^(){}=]*$')


def functions(text):
    """{name: (start of the header, the opening brace, end)} of the definitions in a C file."""
    t, out, depth, start, body, name = blank(text), {}, 0, 0, None, None
    for i, c in enumerate(t):
        if c == '{':
            if not depth:
                head = t[start:i]
                m = re.search(r'\b([A-Za-z_]\w*)\s*\(', head)
                plain = m and '=' not in head and not re.search(r'\b(?:struct|union|enum)\s*\w*\s*$', head)
                body, name = (i, m[1]) if plain else (None, None)
            depth += 1
        elif c == '}':
            depth -= 1
            if not depth and body is not None:
                out[name] = (start+len(t[start:body])-len(t[start:body].lstrip()), body, i+1)
                start = i+1
        elif c == ';' and not depth and not KR.match(t[start:i]):      # not inside a K&R parameter list
            start = i+1
    return out


def sections(text, names):
    """{function: text}. A version without @@ lines is the body of the only function."""
    parts = SECTION.split(text)
    if len(parts) == 1:
        if len(names) != 1:
            raise ValueError('a version for several functions needs @@ lines')
        return {names[0]: text}
    if parts[0].strip():
        raise ValueError('text before the first @@ line')
    got = dict(zip(parts[1::2], parts[2::2]))
    if sorted(got) != sorted(names) or len(parts) != 2*len(names)+1:
        raise ValueError(f'the @@ lines name {sorted(got)}, expected {sorted(names)}')
    return got


SCOPE = re.compile(r'\s*(?:extern\s+"?\s*"?|namespace(?:\s+\w+)?)\s*$')
NAME = re.compile(r'((?:[A-Za-z_]\w*\s*(?:<[^<>()]*>)?\s*::\s*)*(?:~\s*\w+|operator\s*(?:\(\s*\)|[^\s\w(]+|[\w\s*&]+)|[A-Za-z_]\w*))\s*\(')


def _name(head):
    """(where the header starts, name) of the function in front of a {, or (0, None) for a class or an initializer.

    A macro call without a semicolon may precede it, and the initializers of a constructor may follow."""
    groups, depth, at = [], 0, 0
    for i, c in enumerate(head):
        if c == '(':
            if not depth:
                at = i
            depth += 1
        elif c == ')':
            depth -= 1
            if not depth:
                groups.append((at, i+1))
    if not groups:
        return 0, None
    pick = next((k for k, (_, e) in enumerate(groups) if re.match(r'\s*:(?!:)', head[e:])), None)
    if pick is None:
        pick = next(k for k in reversed(range(len(groups))) if k == 0 or not re.search(r'\bthrow\s*$', head[:groups[k][0]]))
        if not re.fullmatch(r'\s*(?:const|volatile|\s|throw\s*\([^()]*\))*', head[groups[pick][1]:]):
            return 0, None
    before = groups[pick-1][1] if pick else 0
    if re.search(r'\boperator\s*$', head[:groups[pick][0]]) is None and re.search(r'\boperator\s*\(\s*\)\s*$', head[:groups[pick][0]]):
        before = groups[pick-2][1] if pick > 1 else 0                  # operator()(...)
    if before:
        line = head.find('\n', before, groups[pick][0])
        before = line+1 if line >= 0 else before
    m = None
    for m in NAME.finditer(head, before, groups[pick][0]+1):
        if m.end() == groups[pick][0]+1:
            break
    if not m or m.end() != groups[pick][0]+1 or '=' in head[before:m.start()]:
        return 0, None
    return before, re.sub(r'\s+', ' ' if 'operator' in m[1] else '', m[1]).strip()


def definitions(text):
    """{name: (start of the header, the opening brace, end)} of the functions that a C++ file defines outside of classes.

    Names are written as in the source, CBindMgr::Load. A second function of the same name is called CBindMgr::Load#2.
    Bodies inside extern "C" and namespaces count, members defined in their class do not."""
    t, out, i, start, seen = blank(text), {}, 0, 0, {}
    while i < len(t):
        c = t[i]
        if c == ';':
            start = i+1
        elif c == '}':                                                 # the end of a scope
            start = i+1
        elif c == '{':
            head = t[start:i]
            if SCOPE.match(head):
                start = i = i+1
                continue
            end, depth = i, 0
            while end < len(t):
                depth += {'{': 1, '}': -1}.get(t[end], 0)
                end += 1
                if not depth:
                    break
            at, name = _name(head)
            if name:
                head = head[at:]
                start += at
                seen[name] = seen.get(name, 0)+1
                out[name if seen[name] == 1 else f'{name}#{seen[name]}'] = (start+len(head)-len(head.lstrip()), i, end)
                start = end
            i = end
            continue
        i += 1
    return out
