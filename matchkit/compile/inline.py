"""Which functions does the compiler expand in which others? Asked of the compiler itself, not guessed from sizes and flags.

Every definition gets a call of a function of its own in front, { probe_helper(); { ... } }. Where that call turns up in the compiled
file the helper was expanded, also through a second helper, and it turns up once for each copy. Works for every C compiler whose
objects name the functions that are called. The extra call can push a helper over a size limit, so a helper can be missed there.
"""
import collections

from .source import functions

PROBE = 'zvprobe_'


def probed(source):
    """The source with a probe in front of every definition."""
    found, out, at = functions(source), [], 0
    for name, (_, b, e) in sorted(found.items(), key=lambda x: x[1]):
        out += [source[at:b], f'{{ {PROBE}{name}(); ', source[b:e], '}']
        at = e
    return ''.join(f'extern void {PROBE}{n}(void); ' for n in found)+'\n#line 1\n'+''.join(out)+source[at:]


def expanded(called):
    """{caller: {helper: copies}} from {function: names of the functions that its compiled code calls, once for each call}."""
    out = {}
    for name, calls in called.items():
        inside = collections.Counter(c.strip('_')[len(PROBE):] for c in calls if c.strip('_').startswith(PROBE))
        inside.subtract([name])
        if rest := {h: n for h, n in inside.items() if n > 0}:
            out[name] = rest
    return out


def related(inside, names):
    """(helpers, callers) that have to be looked at together with these functions: what they expand and everything that expands the same."""
    helpers = {h for n in names for h in inside.get(n, ())} | {n for n in names if any(n in x for x in inside.values())}
    return helpers, {c for c, x in inside.items() if helpers & x.keys()}
