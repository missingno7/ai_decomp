"""Many versions of one function in one Watcom run.

Every version becomes a renamed copy in a code segment of its own, at the place of the original in the unmodified source
file. So declarations, pragmas and inline helpers before it stay the same, and copies cannot share return tails.

Measured against separate builds: Watcom 9.5, 176 of 176 changed versions in Lame Duke and all 25 open functions
(tools/probes/watcom.py). Watcom 10.6, 188 of 189 and 1,330 of 1,392 functions in Rayman. The layout is checked again for
every function at the start, and a function for which no layout agrees with the normal build is refused.

A version may hold several functions, such as a helper and the caller that expands it:

    @@ helper
    { ... }
    @@ caller
    { ... }

Text in front of the first { replaces the function's header, else the header of the source is used.
"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ..formats import omf
from ..problem import Problem, Result
from ..unset import unset
from ..x86.code import Code, filler_after, is_filler, literal, same_reference, trim, wrong_references
from ..x86.score import differing_bytes, score, stall

SECTION = re.compile(r'(?m)^@@ (\w+)[ \t]*\n')
COPY = re.compile(r'_?zv(\d{5})_(\d+)_?')


@dataclass(frozen=True)
class Compiler:
    """wcc386 in a fresh folder with a name of constant length: on Watcom 11.0 the path length changes the code.

    sha256 pins the executable. include: folders whose .h and .inc files are copied next to the source, the first wins."""
    exe: str
    sha256: str
    flags: tuple
    name: str                                                          # file name of the source, as the compiler sees it
    include: tuple = ()
    scratch: str = ''
    timeout: int = 300

    def check(self):
        got = hashlib.sha256(Path(self.exe).read_bytes()).hexdigest()
        if got != self.sha256:
            raise ValueError(f'{self.exe} has SHA-256 {got}, expected {self.sha256}')

    def __call__(self, text):
        """(object bytes or None, messages)"""
        if self.scratch:
            Path(self.scratch).mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix='w', dir=self.scratch or None))
        try:
            for folder in reversed(self.include):
                for f in Path(folder).iterdir():
                    if f.suffix.lower() in ('.h', '.inc') and f.is_file():
                        shutil.copyfile(f, work/f.name)
            (work/self.name).write_bytes(text.encode('latin1'))
            root = Path(self.exe).resolve().parent.parent
            env = {'SYSTEMROOT': os.environ.get('SYSTEMROOT', ''), 'WATCOM': str(root), 'INCLUDE': f'{work};{root/"H"}',
                   'PATH': str(Path(self.exe).parent), 'TMP': str(work), 'TEMP': str(work)}
            r = subprocess.run([self.exe, *self.flags, self.name, '-fo=o.obj'], cwd=work, env=env, capture_output=True,
                               timeout=self.timeout)
            obj = work/'o.obj'
            log = (r.stdout+r.stderr).decode('latin1')
            listed = work/(Path(self.name).stem+'.err')
            if listed.exists():
                log += listed.read_text('latin1')
            return (obj.read_bytes() if r.returncode == 0 and obj.exists() else None), log
        finally:
            shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------- source text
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


# ---------------------------------------------------------------- compiled code
class Object:
    """The functions of one compiled file with their references named independently of addresses."""

    def __init__(self, data):
        self.mod, _ = omf.parse_module(data)
        self.public = {}
        for name, seg, off, _ in self.mod.publics:
            self.public.setdefault((seg, off), name)
        self.where = {name: (seg, off) for name, seg, off, _ in self.mod.publics}
        self.fixups = {}
        for f in self.mod.fixups:
            self.fixups.setdefault(f.seg, {})[f.off] = f
            if f.size() != 4:
                raise ValueError(f'a reference of kind {f.kind()} in 32-bit code')

    def find(self, name):
        return next((self.where[n] for n in (name+'_', name, '_'+name) if n in self.where), None)

    def target(self, f):
        """(segment, offset) inside this object, or (name, distance) of an external."""
        data = self.mod.segments[f.seg].data
        add = f.disp+int.from_bytes(data[f.off:f.off+4], 'little') & 0xffffffff
        kind, datum = f.target[0] & 3, f.target[1]
        if kind == 2:
            return self.mod.externs[datum], add
        if kind == 0:
            return datum, add
        raise ValueError('a reference relative to a group or frame')

    def code(self, name, rename=lambda n: n):
        """Code of one function up to the next public or the end of its segment. None when it is not in the object."""
        spot = self.find(name)
        if spot is None:
            return None
        si, start = spot
        seg = self.mod.segments[si]
        end = min((o for s, o in self.public if s == si and o > start), default=seg.size)
        data, refs, unknown = bytearray(seg.data[start:end]), [], []
        for off, f in sorted(self.fixups.get(si, {}).items()):
            if start <= off < end:
                ref = self.name(f, si, start, end, rename)
                data[off-start:off-start+4] = bytes(4)
                (refs if ref is not None else unknown).append((off-start, ref))
        return Code(bytes(data), tuple(refs), tuple(o for o, _ in unknown))

    def name(self, f, si, start, end, rename):
        where, add = self.target(f)
        if isinstance(where, str):
            return 'symbol', rename(where), add
        if where == si and start <= add < end and not (f.self_rel and add == start):
            return 'inside', add-start
        if (where, add) in self.public:
            return 'symbol', rename(self.public[where, add]), 0
        table = self.table(where, add, start)
        if table:
            return 'table', table
        seg = self.mod.segments[where]
        value = literal(bytes(self.mod.segments[si].data[max(0, f.off-2):f.off]), seg.data, add) if seg.name in ('CONST', 'CONST2') else None
        if value is None or any(x in self.fixups.get(where, {}) for x in range(add-3, add+len(value))):
            return None                                                # unnamed data, such as a static variable
        return 'constant', value

    def table(self, where, add, start):
        """The entries of a switch table, relative to the function."""
        out, near = [], self.fixups.get(where, {})
        while add in near and (add == 0 or not out or (where, add) not in self.public):
            at, to = self.target(near[add])
            if at != where:
                return ()
            out.append(to-start)
            add += 4
        return tuple(out)


# ---------------------------------------------------------------- the problem
class Functions(Problem):
    """One or more functions of a C file, and the code they should have.

    target: {function: Code}, without the filler that follows the function. A function of `names` that is not in it is
    edited too but not compared. That is wrong for a helper that has an accepted standalone copy, so list it.
    known: names of locals that may be read unset, because the original does it.
    places: {name in the C source: address} when the target comes from an image, see x86.code.original.
    free: functions of the file that may change, because they do not match yet. Every other one is protected.
    """
    layouts = ('beside', 'instead')

    def __init__(self, compiler, source, names, target, frame='ebp', fit='grade', known=(), free=(), places=None):
        compiler.check()
        for n, code in target.items():
            if filler_after(code.data):
                raise ValueError(f'the target of {n} ends with {filler_after(code.data)} bytes of filler, so nothing can equal it')
        if not target or set(target)-set(names):
            raise ValueError('target must name functions of `names`')
        self.prepare(compiler, source.replace('\r\n', '\n'), names, places)
        self.target, self.frame, self.fit = target, frame, fit
        self.allowed |= set(known)
        self.free = set(free)
        if self.free-set(functions(self.source)):
            raise ValueError(f'no definition of {sorted(self.free-set(functions(self.source)))}')
        self.calibrate()

    def prepare(self, compiler, source, names, places=None):
        self.places_of = places or {}
        self.compile, self.source, self.names, self.target = compiler, source, list(names), {}
        found = functions(self.source)
        missing = [n for n in self.names if n not in found]
        if missing:
            raise ValueError(f'no definition of {missing}')
        self.places = {n: found[n] for n in self.names}
        self.words = set(re.findall(r'\w+', self.source))
        self.allowed = set()
        for a, b, e in self.places.values():
            self.allowed |= unset(self.source[b:e], self.words)
        self.most, self.layout, self.steady = 120, 'beside', 1.
        self.real = self._object(self.source)
        if self.real is None:
            raise ValueError('the source does not compile: '+self.log[-300:])
        missing = [n for n in self.names if self.real.find(n) is None]
        if missing:
            raise ValueError(f'the compiled file has no public {missing}')

    def _object(self, text):
        data, self.log = self.compile(text)
        return Object(data) if data else None

    def start(self):
        """The version that the source file holds now."""
        return ''.join(f'@@ {n}\n{self.source[b:e]}\n' for n, (_, b, e) in self.places.items())

    def calibrate(self):
        """Choose the layout in which copies of the current functions equal the functions in place.

        Watcom 11.0 compiles a few copies of some functions differently, depending on their place in memory: 8 of 60 for
        one function of MDK, 1 to 3 of 60 for others. A wrong layout fails for every copy. So most copies have to agree."""
        reasons, n = [], 10
        for self.layout in self.layouts:
            got = self.batch([self.start()]*n)
            if len(got) < n:
                error = re.search(r'\(\d+\): (Error! .*)', self.log)
                reasons.append(f'{self.layout}: copies do not compile. {error[1].strip() if error else self.log[-200:]}')
                continue
            good = {name: sum(self.agrees(got[i][name], name) for i in got) for name in self.target}
            self.steady = min(good.values())/n                         # below 1: a search loses that share of its versions
            if self.steady >= .7:
                return
            reasons.append(f'{self.layout}: {sorted(x for x in good if good[x] < .7*n)} differ from the normal build')
        raise ValueError('batching does not reproduce this function. '+'; '.join(reasons))

    def agrees(self, copy, name):
        """The copy ends with its segment. The function in place may be followed by filler or the switch table of the next one."""
        real = self.code(self.real, name)
        n = len(real.data)
        data = trim(copy.data, n) if len(copy.data) > n else copy.data
        return data == real.data[:len(data)] and all(dict(copy.refs).get(k) == v for k, v in real.refs if k < len(data))

    # ------------------------------------------------------------ batches
    def unit(self, versions):
        """The source file with a copy of every version. versions: [(number, {function: text})]"""
        out, at = [], 0
        order = sorted(self.places.items(), key=lambda x: x[1])
        for place, (name, (a, b, e)) in enumerate(order):
            later = {n: re.sub(r'\bstatic\b|\s+', ' ', self.source[x:y]).strip() for n, (x, y, _) in order[place+1:]}   # a header names the real one only
            out.append(self.source[at:a])
            line = self.source.count('\n', 0, a)+1
            head = re.sub(r'\b(?:static|__inline|inline)\b', '', self.source[a:b])
            for i, parts in versions:
                text = parts[name].strip('\n')
                cut = blank(text).find('{')
                if cut < 0:
                    raise ValueError('a version without {')
                text = (text[:cut] if text[:cut].strip() else head)+text[cut:]
                text = ''.join(f'{h}; ' for n, h in later.items()
                               if h.endswith(')') and re.search(rf'(?<![\w.]){n}\s*\(', text))+text
                for k, n in enumerate(self.names):
                    text = re.sub(rf'(?<![\w.]){n}\b(?!->)(?=\s*\()', f'zv{i:05d}_{k}', text)
                out.append(f'\n#pragma code_seg("zv{i:05d}_{self.names.index(name)}_TEXT", "CODE")\n'
                           f'#line {line} "zv{i:05d}.c"\n{text}\n')
            out.append(f'\n#pragma code_seg("_TEXT", "CODE")\n#line {line} "{self.compile.name}"\n')
            at = a if self.layout == 'beside' else e
        return ''.join(out)+self.source[at:]

    def batch(self, texts):
        """{index: {function: Code}} of the versions that compile."""
        out, todo = {}, [(i, sections(t, self.names)) for i, t in enumerate(texts)]
        while todo:
            part, todo = todo[:self.most], todo[self.most:]
            out.update(self._part(part))
        return out

    def _part(self, part):
        obj = self._object(self.unit(part)) if part else None
        if obj:
            return {i: {n: self.copy(obj, i, n) for n in self.names} for i, _ in part}
        if len(part) < 2:
            return {}
        bad = {int(x) for x in re.findall(r'zv(\d{5})\.c\(\d+\): Error! E(?!1145|1118)', self.log)} & {i for i, _ in part}
        if bad:                                                        # the compiler stops after 20 errors
            return self._part([(i, p) for i, p in part if i not in bad])
        half = len(part)//2                                            # too much for the compiler, or a version that it cannot survive
        out = {**self._part(part[:half]), **self._part(part[half:])}
        if len(out) == len(part):
            self.most = min(self.most, len(part)-half)
        return out

    def copy(self, obj, i, name):
        def back(n):
            m = COPY.fullmatch(n)
            return self.symbol(self.names[int(m[2])]) if m else n
        code = self.code(obj, f'zv{i:05d}_{self.names.index(name)}', back)
        own, real = f'zv{i:05d}.c'.encode(), self.compile.name.encode()   # __FILE__ in a copy
        code = Code(code.data, tuple((k, (v[0], v[1].replace(own, real)) if v[0] == 'constant' else v) for k, v in code.refs), code.unknown)
        want = self.target.get(name)
        if not want:
            return code
        data = trim(code.data, len(want.data))
        return Code(data, tuple(r for r in code.refs if r[0] < len(data)), tuple(o for o in code.unknown if o < len(data)))

    def code(self, obj, name, rename=lambda n: n):
        """Code of one function. Symbols with a known address are named by it."""
        code = obj.code(name, rename)
        if not code or not self.places_of:
            return code

        def place(ref):
            if ref[0] != 'symbol':
                return ref
            bare = ref[1][1:] if ref[1].startswith('_') else ref[1].removesuffix('_')
            at = self.places_of.get(ref[1], self.places_of.get(bare))  # library names need no change
            return ref if at is None else ('at', at+(ref[2] if ref[2] < 1 << 31 else ref[2]-(1 << 32)))
        return Code(code.data, tuple((k, place(v)) for k, v in code.refs), code.unknown)

    def symbol(self, name):
        spot = self.real.find(name)
        return self.real.public.get(spot, name)

    def evaluate(self, texts):
        out, live = {}, []
        for t in texts:
            parts = sections(t, self.names)
            if all(unset(p[blank(p).find('{'):], self.words) <= self.allowed for p in parts.values()):
                live.append(t)
        for i, got in self.batch(live).items():
            total, n = 0., 0
            for name, want in self.target.items():
                total += score(want.data, got[name].data, wrong_references(want, got[name]), self.frame, self.fit)
                n += differing_bytes(want.data, got[name].data)
            out[live[i]] = Result(total, tuple(got[name].key for name in self.names), n)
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

    # ------------------------------------------------------------ the real file
    @staticmethod
    def ends(code, n):
        """Only filler and the switch table of the next function follow."""
        fields = sorted(k for k in {k for k, _ in code.refs} | set(code.unknown) if k >= n)
        first, last = (fields[0], fields[-1]+4) if fields else (len(code.data),)*2
        gaps = code.data[n:first], code.data[last:]
        return last-first == 4*len(fields) and all(len(g) <= 15 and is_filler(g) for g in gaps)

    def full(self, text):
        """The source file with this version in place."""
        parts, out, at = sections(text, self.names), [], 0
        for name, (a, b, e) in sorted(self.places.items(), key=lambda x: x[1]):
            new = parts[name].strip('\n')
            has_head = new[:blank(new).find('{')].strip()
            out.append(self.source[at:a if has_head else b]+new)
            at = e
        return ''.join(out)+self.source[at:]

    def confirm(self, text):
        """Compile the whole file normally. The functions must have the target's code and no protected one may change."""
        obj = self._object(self.full(text))
        if obj is None:
            return 'does not compile in place'
        for name, want in self.target.items():
            got = self.code(obj, name)
            n = len(want.data)
            if got.data[:n] != want.data or not self.ends(got, n):
                return f'{name} differs in place'
            refs = dict(got.refs)
            nameless = [k for k in got.unknown if k in dict(want.refs)]
            if nameless:                                               # a static or "": not wrong, but not proved
                return f'{name}: no name for the reference at {nameless[0]:#x}, check it with the project'
            if any(k not in refs or not same_reference(v, refs[k]) for k, v in want.refs) or \
                    {k for k in refs if k < n}-{k for k, _ in want.refs}:
                return f'{name} refers to something else in place'
            if set(want.unknown) != {o for o in got.unknown if o < len(want.data)}:
                return f'{name} has a reference that cannot be named'
        lost = [n for n in self.real.where if n.strip('_') not in self.free.union(self.names) and self.real.code(n) != obj.code(n)
                and self.real.mod.segments[self.real.where[n][0]].cls == 'CODE']
        return f'changes {", ".join(sorted(lost)[:6])}' if lost else None


def compiled_target(compiler, source, names):
    """The code that functions of a C file have now, as a target for tests and benchmarks.

    Cut where a copy in a segment of its own ends. What follows in the file is filler or the switch table of the next function."""
    source, out = source.replace('\r\n', '\n'), {}
    for n in names:
        p = Functions.__new__(Functions)
        p.prepare(compiler, source, [n])
        real = p.real.code(n)
        p.target = {n: real}
        p.calibrate()
        like = [c[n] for c in p.batch([p.start()]*10).values() if p.agrees(c[n], n)]
        size = min(len(real.data), len(like[0].data))
        size -= filler_after(real.data[:size])                         # Watcom 11.0 also aligns the end of a segment
        out[n] = Code(real.data[:size], tuple(x for x in real.refs if x[0] < size), tuple(x for x in real.unknown if x < size))
    return out
