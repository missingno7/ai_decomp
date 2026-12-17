"""The part of a compiler adapter that does not depend on the compiler: compare versions with the wanted code."""
from ..problem import Problem, Result
from ..x86.code import same_reference, wrong_references
from ..x86.score import differing_bytes, score, stall
from .source import sections


class Compared(Problem):
    """Needs names, target, frame, fit, batch(texts) -> {index: {name: Code}} and refused(parts) -> bool."""

    def evaluate(self, texts):
        out, live = {}, [t for t in texts if not self.refused(sections(t, self.names))]
        for i, got in self.batch(live).items():
            total, n = 0., 0
            for name, want in self.target.items():
                total += score(want.data, got[name].data, wrong_references(want, got[name]), self.frame, self.fit)
                n += differing_bytes(want.data, got[name].data)
            out[live[i]] = Result(total, tuple(got[name].key for name in self.names if name in got), n)
        return out

    def explain(self, texts):
        got = self.batch(list(texts))
        out = []
        for name, want in self.target.items():
            codes = [got[i][name] for i in sorted(got)]
            out.append(f'{name}: '+stall(want.data, [c.data for c in codes], self.frame))
            equal = [dict(c.refs) for c in codes if c.data == want.data]
            refs = {k: v for k, v in want.refs if equal and not any(k in r and same_reference(v, r[k]) for r in equal)}
            out += [f'  +{k:04x} no version refers to {v}' for k, v in list(refs.items())[:8]]
        return '\n'.join(out)
