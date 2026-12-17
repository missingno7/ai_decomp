"""The usual way to search one open function of a C file with Watcom, from its present body to a confirmed version or a reason.

    from matchkit.solve import solve
    print(solve(compiler, source, 'f', target, types={'s16': 's16'}, minutes=10, jobs=12, frame='esp', places=places, free=open_functions))

target(name) gives the Code of a function in the original or None, for the function itself, its helpers and their other callers. The
search starts at the body: edits that keep the meaning, then others, then a population, see search/climb.py. First the function alone,
for a third of the time. Then together with the helpers that the compiler expands in it, and with the other callers of these helpers,
because each of them is evidence about the helper. A helper whose own code is right has to keep it. Before all that it says where the body is another program than the original: then a person or a model
should read the original first, because a search does not invent a missing store or another constant. What is found still goes through the project's gate.
"""
from .compile import inline, watcom
from .compile.repairs_watcom import TABLE
from .compile.source import functions, sections
from .search import auto, driver
from .x86.facts import told


def family(compiler, source, name):
    """(helpers that are expanded in the function, other callers of them), as the compiler does it now."""
    compiler.check()
    data, _ = compiler(inline.probed(source))
    if not data:
        return [], []
    obj, found = watcom.Object(data), functions(source)
    called = {n: [v[1] for _, v in obj.code(n).refs if v[0] == 'symbol'] for n in found if obj.find(n)}
    inside = inline.expanded(called)
    helpers = [h for h in inside.get(name, ()) if h in found]
    return sorted(helpers, key=found.get), sorted({c for c, x in inside.items() if x.keys() & set(helpers)}-{name}-set(helpers), key=found.get)


def check(compiler, source, name, target, frame='ebp', places=None):
    """In a second, without a search: what the original calls, mentions or compares and this body does not, see x86/facts.py. '' is good."""
    p = watcom.Functions.__new__(watcom.Functions)
    p.prepare(compiler, source.replace('\r\n', '\n'), [name], places)
    return told(target(name), p.code(p.real, name), frame, {a: n for n, a in sorted((places or {}).items(), reverse=True)})


def solve(compiler, source, name, target, types=None, alike=(), minutes=10., jobs=8, seed=1, most=6, report=print, **k):
    """The last driver.Report. most: other callers that take part. k: frame, free, places and known of watcom.Functions."""
    source = source.replace('\r\n', '\n')
    found = functions(source)
    body = {n: source[b:e] for n, (_, b, e) in found.items()}
    if name not in found:
        raise ValueError(f'no definition of {name}')
    watcom.Functions.table = watcom.Functions.table or TABLE

    def go(names, part, hold=()):
        wanted = {n: target(n) for n in names}

        def write(text, full):
            return auto.templates(sections(text, names), types, full, alike) if len(names) > 1 else auto.template(text, types, full, alike)
        start = ''.join(f'@@ {n}\n{body[n]}\n' for n in names) if len(names) > 1 else body[name]
        return driver.relay(watcom.Functions, (compiler, source, names, {n: c for n, c in wanted.items() if c}, *(k.get(x, d) for x, d in (
            ('frame', 'ebp'), ('fit', 'grade'), ('known', ()), ('free', ()), ('places', None))), hold), start, write, minutes*part, types=types or (), jobs=jobs, seed=seed)
    helpers, others = family(compiler, source, name)
    if other := check(compiler, source, name, target, k.get('frame', 'ebp'), k.get('places')):
        report(f'{name} is another program, original:ours  {other}')
    r = go([name], 1/3 if helpers else 1)
    if r.exact or not helpers:
        return r
    report(f'{name} alone: best score {r.best[0][0].score if r.best else None}. Now with {", ".join(helpers)}')
    names, right = [*helpers, name], {}
    for n in [*helpers, *others]:                                      # only what can be compared and is right now counts as evidence
        if code := target(n):
            try:
                p = watcom.Functions(compiler, source, [n], {n: code}, *(k.get(x, d) for x, d in (('frame', 'ebp'), ('fit', 'grade'))), places=k.get('places'))
                right[n] = p.evaluate([p.start()])[p.start()].score == 0
            except (ValueError, KeyError):
                continue
    k['free'] = {*k.get('free', ()), *(n for n in others if n in right and not right[n])}    # wrong now, so the right helper may change it
    names += [n for n in sorted(others, key=lambda n: len(body[n])) if right.get(n)][:most]
    names = [n for n in names if n not in helpers or n in right or not target(n)]
    # from the body in the source again: what fitted the wrong helper best can lead away from the right one
    return go(names, 2/3, tuple(h for h in helpers if right.get(h)))
