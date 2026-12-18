"""The part of a compiler adapter that does not depend on the compiler: compare versions with the wanted code."""
import re

from ..problem import Problem, Result
from ..x86.code import same_reference, wrong_references
from ..x86.facts import differs, told
from ..x86.score import differing_bytes, score, signature, stall
from . import repairs
from .source import SECTION, blank, sections


class Compared(Problem):
    """Needs names, target, frame, fit, batch(texts, wanted) -> {index: {name: Code}}, refused(parts) -> bool and ERROR, the
    pattern of the compiler's error message in self.log. wanted: {index: the functions that are asked for}.

    With several functions in a version each one is compiled once for each text of itself and of what is expanded in it, so a
    version that differs in one caller costs one caller. hold: functions that must keep their target's code. They are compiled
    first, and a version that breaks one is left out before its callers cost anything."""
    hold = ()
    inside = None                                                      # {caller: {helper: copies}}, from inline.expanded
    layout = ''
    known_code = None                                                  # {text of a function and its helpers: (score, differing bytes, key)}
    table = None                                                       # which repairs a difference suggests, see repairs.py
    places_of = None
    cost = 0                                                           # characters of function text compiled so far

    def error(self, log):
        m = re.search(self.ERROR, log)
        return m[1].strip() if m else log[-200:]

    def needs(self, name, parts):
        """The functions of this version whose text decides the code of one of them."""
        if len(parts) < 2:
            return (name,)
        seen, left = {name}, [name]
        while left:
            n = left.pop()
            called = {m for m in re.findall(r'(?<![\w.>])([A-Za-z_]\w*)\s*\(', blank(parts[n])) if m in parts}
            if self.inside is not None:                                # what the source calls too is known to be expanded there or not
                called -= self.calls.get(n, set())-self.inside.get(n, {}).keys()
            left += called-seen
            seen |= called
        return tuple(sorted(seen))

    def through(self, text, blame):
        """The code of an expanded helper belongs to the line of the call. So each caller that is wrong there speaks against the helper."""
        lines, name, rows = blank(text).split('\n'), None, {}
        for i, line in enumerate(lines):
            m = re.match(r'@@ (\S+)', text.split('\n')[i]) if line.startswith('@@') else None
            name = m[1] if m else name
            rows.setdefault(name, []).append(i)
        for helper in {h for x in (self.inside or {}).values() for h in x if h in rows}:
            hit = sum(w for i, w in blame.items() if re.search(rf'(?<![\w.>]){helper}\s*\(', lines[i]))
            for i in rows[helper] if hit else ():
                blame[i] = blame.get(i, 0)+hit
        return blame

    def expect(self, text):
        if not self.table:
            return {}
        got, out = self.batch([text]).get(0, {}), {}
        wrong = {n: signature(want.data, got[n].data, self.frame) for n, want in self.target.items()
                 if n in got and score(want.data, got[n].data, wrong_references(want, got[n]))}
        for name in self.names:                                        # a helper that is right alone is judged by its callers
            signs = [wrong[name]] if name in wrong else [s for n, s in wrong.items() if name in (self.inside or {}).get(n, ())]
            if signs:
                each = [repairs.expect(self.table, s) for s in signs]
                out[name] = {k: sum(e.get(k, 0) for e in each)/len(each) for k in set().union(*each)}
        return out

    def clues(self, text):
        got, out = self.batch([text]).get(0, {}), []
        marks = [(m[1], m.end()) for m in SECTION.finditer(text)] or [(self.names[0], 0)]
        for k, (name, at) in enumerate(marks):
            end = len(text) if k+1 == len(marks) else text.rfind('@@', 0, marks[k+1][1])
            cut, missing = at+blank(text[at:end]).find('{'), {}
            for kind, rows in differs(self.target[name], got[name], self.frame).items() if name in got and name in self.target else ():
                missing[kind] = list(dict.fromkeys(self.spelled(kind, what) for what, there, here in rows if there > here))
            if name not in self.hold:
                out.append((cut, end, missing, text[at:cut].strip() or self.source[slice(*self.places[name][:2])], self.source))
        return out

    def spelled(self, kind, what):
        """A name or number of the compiled code as the source writes it"""
        what = what[0] if isinstance(what, tuple) else what
        if kind == 'number':
            return what
        name = {a: n for n, a in (self.places_of or {}).items()}.get(what, str(what))
        return name[1:] if name.startswith('_') else name.rstrip('_')

    def links(self):
        parts = sections(self.start(), self.names)
        return {n: self.needs(n, parts) for n in self.target}

    def evaluate(self, texts):
        cut = {t: sections(t, self.names) for t in texts}
        live, out = [t for t in cut if not self.refused(cut[t])], {}
        need = {t: {n: self.needs(n, cut[t]) for n in self.target} for t in live}
        if self.known_code is None or len(self.known_code) > 60000:
            self.known_code = {}
        for group in (self.hold, [n for n in self.target if n not in self.hold]):
            keys = {t: {n: (self.layout, n, *(cut[t][m].strip() for m in need[t][n])) for n in group} for t in live}
            todo, asked = [], set()
            for t in live:
                new = [n for n, k in keys[t].items() if k not in self.known_code and k not in asked]
                asked |= {keys[t][n] for n in new}
                if new:
                    todo.append((t, new))
            self.cost += sum(len(cut[t][n]) for t, new in todo for n in new)
            for i, got in self.batch([t for t, _ in todo], dict(enumerate(new for _, new in todo))).items():
                for name in todo[i][1]:
                    want, code = self.target[name], got[name]
                    self.known_code[keys[todo[i][0]][name]] = (score(want.data, code.data, wrong_references(want, code), self.frame, self.fit),
                                                               differing_bytes(want.data, code.data), code.key)
            live = [t for t in live if all(k in self.known_code for k in keys[t].values())
                    and not (group is self.hold and any(self.known_code[k][0] for k in keys[t].values()))]
            for t in live:
                out.setdefault(t, {}).update({n: self.known_code[k] for n, k in keys[t].items()})
        return {t: Result(sum(s for s, *_ in (out[t][n] for n in self.target)), tuple(out[t][n][2] for n in self.target),
                          sum(out[t][n][1] for n in self.target), tuple((n, out[t][n][0]) for n in self.target)) for t in live}

    def refusal(self, text):
        if self.refused(sections(text, self.names)):
            return 'reads a local before it is set'
        self.log = ''
        got = self.batch([text])
        broken = [n for n in self.hold if got and score(self.target[n].data, got[0][n].data, wrong_references(self.target[n], got[0][n]))]
        if broken:
            return f'changes the code of {", ".join(broken)}'
        return 'compiles alone' if got else self.error(self.log)

    def explain(self, texts):
        got = self.batch(list(texts))
        out = []
        for name, want in self.target.items():
            codes = [got[i][name] for i in sorted(got)]
            out.append(f'{name}: '+stall(want.data, [c.data for c in codes], self.frame))
            if codes and (other := told(want, codes[0], self.frame)):
                out.append(f'  the best version is another program, original:ours  {other}')
            equal = [dict(c.refs) for c in codes if c.data == want.data]
            refs = {k: v for k, v in want.refs if equal and not any(k in r and same_reference(v, r[k]) for r in equal)}
            out += [f'  +{k:04x} no version refers to {v}' for k, v in list(refs.items())[:8]]
        return '\n'.join(out)

    def facts(self, texts):
        texts = list(texts)
        places = {a: n for n, a in sorted((self.places_of or {}).items(), reverse=True)}
        return {texts[i]: '; '.join(f'{n}: {why}' for n, want in self.target.items()
                                   if (why := told(want, codes[n], self.frame, places)))
                for i, codes in self.batch(texts).items() if self.target.keys() <= codes.keys()}
