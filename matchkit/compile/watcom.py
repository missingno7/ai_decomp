"""Many versions of one function in one Watcom run.

Every version becomes a renamed copy in a code segment of its own, at the place of the original in the unmodified source
file. So declarations, pragmas and inline helpers before it stay the same, and copies cannot share return tails.

Measured against separate builds: Watcom 9.5, 176 of 176 changed versions in Lame Duke and all 25 open functions
(tools/probes/watcom.py). Watcom 10.6, 188 of 189 and 1,330 of 1,392 functions in Rayman. The layout is checked again for
every function at the start. If neither batch layout agrees, versions are compiled individually in place.

A version may hold several functions, such as a helper and the caller that expands it:

    @@ helper
    { ... }
    @@ caller
    { ... }

Text in front of the first { replaces the function's header, else the header of the source is used.
"""
import atexit
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path

try:
    import fcntl
except ImportError:                                                    # Windows
    fcntl = None

from ..formats import omf
from ..unset import unset
from ..x86.code import Code, filler_after, is_filler, literal, leaving, same_reference, trim, wrong_references
from . import inline
from .compared import Compared
from ..x86.score import differences
from .source import SECTION, blank, functions, sections

FOLDERS = {}                                                          # {Compiler.place(): (folder, names of the headers, its lock)}
COPY = re.compile(r'_?zv(\d{5})_(\d+)_?')


def clear():
    for work, _, held in FOLDERS.values():
        held.close()
        shutil.rmtree(work, ignore_errors=True)
    FOLDERS.clear()


atexit.register(clear)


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

    def __call__(self, text, seconds=0):
        """(object bytes or None, messages)"""
        work, headers = self.folder()
        try:
            (work/self.name).write_bytes(text.encode('latin1'))
            root = Path(self.exe).resolve().parent.parent
            env = {'SYSTEMROOT': os.environ.get('SYSTEMROOT', ''), 'WATCOM': str(root), 'INCLUDE': f'{work};{root/"H"}',
                   'PATH': str(Path(self.exe).parent), 'TMP': str(work), 'TEMP': str(work)}
            r = subprocess.run([self.exe, *self.flags, self.name, '-fo=o.obj'], cwd=work, env=env, capture_output=True,
                               timeout=seconds or self.timeout)
            obj = work/'o.obj'
            log = (r.stdout+r.stderr).decode('latin1')
            listed = work/(Path(self.name).stem+'.err')
            if listed.exists():
                log += listed.read_text('latin1')
            return (obj.read_bytes() if r.returncode == 0 and obj.exists() else None), log
        finally:
            for f in os.listdir(work):
                if f not in headers:
                    try:
                        (shutil.rmtree if (work/f).is_dir() else os.remove)(work/f)
                    except OSError:                                    # a killed compiler can still hold it
                        FOLDERS.pop(self.place(), None)

    def place(self):
        return os.getpid(), threading.get_ident(), self.include, self.scratch

    def folder(self):
        """(folder of this thread that holds the headers, their names). Copying them for every run took longer than the compiler."""
        key = self.place()
        if key not in FOLDERS:
            top = Path(self.scratch or tempfile.gettempdir())
            top.mkdir(parents=True, exist_ok=True)
            for old in top.glob('w????????/.used'):                    # left by a worker that was stopped
                try:
                    if os.name != 'nt':
                        fcntl.flock(old.open(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    old.unlink()                                       # Windows refuses while the file is open
                    shutil.rmtree(old.parent, ignore_errors=True)
                except OSError:
                    pass
            work = Path(tempfile.mkdtemp(prefix='w', dir=top))
            held = (work/'.used').open('w')
            if os.name != 'nt':
                fcntl.flock(held, fcntl.LOCK_EX)
            for folder in reversed(self.include):
                for f in Path(folder).iterdir():
                    if f.suffix.lower() in ('.h', '.inc') and f.is_file():
                        shutil.copyfile(f, work/f.name)
            FOLDERS[key] = work, set(os.listdir(work)), held
        return FOLDERS[key][:2]


# ---------------------------------------------------------------- compiled code
class Object:
    """The functions of one compiled file with their references named independently of addresses."""

    def __init__(self, data):
        self.mod, _ = omf.parse_module(data)
        self.public = {}
        for name, seg, off, _ in self.mod.publics:
            self.public.setdefault((seg, off), name)
        self.where = {name: (seg, off) for name, seg, off, _ in self.mod.publics}
        self.code_segments = {i for i, s in enumerate(self.mod.segments) if s and s.cls == 'CODE'}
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
        fields = {off for off, _ in refs} | {off for off, _ in unknown}
        for at, size, to in leaving(data) if si in self.code_segments else ():
            near = max((o for s, o in self.public if s == si and o <= start+to), default=None)
            if near is not None and at not in fields:                  # into the end of a neighbour
                data[at:at+size] = bytes(size)
                refs.append((at, ('symbol', rename(self.public[si, near]), start+to-near)))
        refs.sort()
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
class Functions(Compared):
    """One or more functions of a C file, and the code they should have.

    target: {function: Code}, without the filler that follows the function. A function of `names` that is not in it is
    edited too but not compared. That is wrong for a helper that has an accepted standalone copy, so list it.
    known: names of locals that may be read unset, because the original does it.
    places: {name in the C source: address} when the target comes from an image, see x86.code.original.
    free: functions of the file that may change, because they do not match yet. Every other one is protected.
    hold: functions of the target that every version has to keep exact, such as an accepted helper.
    """
    layouts = ('beside', 'instead')
    ERROR = r'\(\d+\): (Error! .*)'

    def __init__(self, compiler, source, names, target, frame='ebp', fit='grade', known=(), free=(), places=None, hold=()):
        compiler.check()
        for n, code in target.items():
            if filler_after(code.data):
                raise ValueError(f'the target of {n} ends with {filler_after(code.data)} bytes of filler, so nothing can equal it')
        if not target or set(target)-set(names):
            raise ValueError('target must name functions of `names`')
        self.prepare(compiler, source.replace('\r\n', '\n'), names, places)
        self.target, self.frame, self.fit = target, frame, fit
        self.allowed |= set(known)
        self.free, self.hold = set(free), tuple(hold)
        if set(hold)-set(target):
            raise ValueError('hold must name functions of the target')
        if len(self.names) > 1:
            self.expansions()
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
        self.most, self.layout, self.steady, self.usual = 120, 'beside', 1., 0.
        self.real = self._object(self.source)
        if self.real is None:
            raise ValueError('the source does not compile: '+self.log[-300:])
        missing = [n for n in self.names if self.real.find(n) is None]
        if missing:
            raise ValueError(f'the compiled file has no public {missing}')
        self.company = {n: self.neighbours(n, found) for n in self.names}
        self.every = [*self.names, *sorted({m for c in self.company.values() for m in c}-set(self.names))]

    def neighbours(self, name, found):
        """The functions whose ends this one jumps into now. Each copy gets copies of them in front of it in its segment,
        so they are shared there too. An end that is shared with a later function is not reproduced: such a function stays refused."""
        seg, start = self.real.find(name)
        seg_data = self.real.mod.segments[seg].data
        end = min((o for s, o in self.real.public if s == seg and o > start), default=len(seg_data))
        where = {spot: n for n in found if (spot := self.real.find(n)) and spot[0] == seg and spot[1] < start}
        self.bodies, first = found, start
        for _, _, to in leaving(bytes(seg_data[start:end])):
            first = min(first, max((at for _, at in where if at <= start+to), default=start))
        return sorted((n for (_, at), n in where.items() if at >= first), key=found.get)    # and what lies between, for the same distances

    def _object(self, text):
        """Some versions make a compiler hang. They count as not compiled after a multiple of the usual time."""
        t0, usual = time.time(), self.usual
        try:
            data, self.log = self.compile(text, usual and max(30, 10*usual))
        except subprocess.TimeoutExpired:
            if not usual:
                raise
            self.log = '(1): Error! the compiler did not finish'
            return None
        self.usual = max(usual, time.time()-t0)
        return Object(data) if data else None

    def expansions(self):
        """Which of the functions the compiler expands in which others now."""
        obj = self._object(inline.probed(self.source))
        if obj:
            called = {n: [v[1] for _, v in obj.code(n).refs if v[0] == 'symbol'] for n in self.names if obj.find(n)}
            self.inside = inline.expanded(called)
            self.calls = {n: {m for m in self.names if re.search(rf'(?<![\w.>]){m}\s*\(', blank(self.source[b:e]))} for n, (_, b, e) in self.places.items()}

    def start(self):
        """The version that the source file holds now."""
        return ''.join(f'@@ {n}\n{self.source[b:e]}\n' for n, (_, b, e) in self.places.items())

    def calibrate(self):
        """Choose the layout in which copies of the current functions equal the functions in place.

        Watcom 11.0 compiles a few copies of some functions differently, depending on their place in memory: 8 of 60 for
        one function of MDK, 1 to 3 of 60 for others. A wrong layout fails for every copy. So most copies have to agree.
        If neither layout passes, compile one complete version per file under its original names (step=1)."""
        reasons, n = [], 10
        for self.layout in self.layouts:
            got = self.batch([self.start()]*n)
            if len(got) < n:
                reasons.append(f'{self.layout}: copies do not compile. {self.error(self.log)}')
                continue
            good = {name: sum(self.agrees(got[i][name], name) for i in got) for name in self.target}
            self.steady = min(good.values())/n                         # below 1: a search loses that share of its versions
            if self.steady >= .7:
                return
            reasons.append(f'{self.layout}: {sorted(x for x in good if good[x] < .7*n)} differ from the normal build')
        self.layout, self.most, self.step, self.steady = 'single', 1, 1, 1.
        self.calibration = '; '.join(reasons)

    def needs(self, name, parts):
        # A normal TU build can depend on any edited function, including shared return tails.
        return tuple(sorted(parts)) if self.layout == 'single' else super().needs(name, parts)

    def agrees(self, copy, name):
        """The copy ends with its segment. The function in place may be followed by filler or the switch table of the next one."""
        real = self.code(self.real, name)
        n = len(real.data)
        data = trim(copy.data, n) if len(copy.data) > n else copy.data
        return data == real.data[:len(data)] and all(dict(copy.refs).get(k) == v for k, v in real.refs if k < len(data))

    # ------------------------------------------------------------ batches
    def unit(self, versions, rows=None):
        """The source file with a copy of every version. versions: [(number, {function: text})]

        rows: gets (first line, number) of each copy, and every copy has line numbers of its own."""
        out, at = [], 0
        order = sorted(self.places.items(), key=lambda x: x[1])
        for place, (name, (a, b, e)) in enumerate(order):
            later = {n: re.sub(r'\bstatic\b|\s+', ' ', self.source[x:y]).strip() for n, (x, y, _) in order[place+1:]}   # a header names the real one only
            out.append(self.source[at:a])
            line = self.source.count('\n', 0, a)+1
            head = re.sub(r'\b(?:static|__inline|inline)\b', '', self.source[a:b])
            for i, parts in versions:
                if name not in parts:                                  # not asked for, and nothing that is depends on it
                    continue
                text = parts[name].strip('\n')
                cut = blank(text).find('{')
                if cut < 0:
                    raise ValueError('a version without {')
                text = (text[:cut] if text[:cut].strip() else head)+text[cut:]
                text = ''.join(f'{h}; ' for n, h in later.items()
                               if n in parts and h.endswith(')') and re.search(rf'(?<![\w.]){n}\s*\(', text))+text
                for k, n in enumerate(self.names):
                    text = text if n not in parts else re.sub(rf'(?<![\w.]){n}\b(?!->)(?=\s*\()', f'zv{i:05d}_{k}', text)
                around = ''
                for n in self.company[name]:
                    x, y, z = self.bodies[n]
                    own = re.sub(r'\b(?:static|__inline|inline)\b', '', self.source[x:y])+(parts[n][blank(parts[n]).find('{'):] if n in parts else self.source[y:z])
                    around += re.sub(rf'(?<![\w.]){n}\b(?!->)(?=\s*\()', f'zv{i:05d}_{1000+1000*self.names.index(name)+self.every.index(n)}', own)+'\n'
                text = around+text
                if rows is not None:
                    rows.append((rows[-1][0]+rows[-1][2] if rows else 1, i, text.count('\n')+3))
                out.append(f'\n#pragma code_seg("zv{i:05d}_{self.names.index(name)}_TEXT", "CODE")\n'
                           f'#line {rows[-1][0] if rows else line} "zv{i:05d}.c"\n{text}\n')
            out.append(f'\n#pragma code_seg("_TEXT", "CODE")\n#line {line if rows is None else 60000} "{self.compile.name}"\n')
            at = a if self.layout == 'beside' else e
        return ''.join(out)+self.source[at:]

    def batch(self, texts, wanted=None):
        """{index: {function: Code}} of the versions that compile. wanted: {index: the functions that are asked for}, else all."""
        if self.layout == 'single':
            out = {}
            for i, text in enumerate(texts):
                if obj := self._object(self.full(text)):
                    codes = {n: self.code(obj, n) for n in self.names}
                    if all(codes.values()):
                        out[i] = {}
                        for n, c in codes.items():
                            data = trim(c.data, len(self.target[n].data)) if n in self.target else c.data
                            out[i][n] = Code(data, tuple(r for r in c.refs if r[0] < len(data)),
                                            tuple(o for o in c.unknown if o < len(data)))
            return out
        out, todo = {}, [(i, sections(t, self.names)) for i, t in enumerate(texts)]
        if wanted:
            todo = [(i, {n: parts[n] for n in {m for w in wanted[i] for m in self.needs(w, parts)}}) for i, parts in todo]
        while todo:
            part, todo = todo[:self.most], todo[self.most:]
            out.update(self._part(part))
        return out

    def _part(self, part):
        obj = self._object(self.unit(part)) if part else None
        if obj:
            return {i: {n: self.copy(obj, i, n) for n in parts} for i, parts in part}
        if len(part) < 2:
            return {}
        bad = {int(x) for x in re.findall(r'zv(\d{5})\.c\(\d+\): Error! E(?!1145|1118)', self.log)} & {i for i, _ in part}
        if not bad and re.search(r'\(\d+\): Error! E(?!1145|1118)', self.log):
            bad = self.culprits(part)
        if bad:                                                        # the compiler stops after 20 errors
            return self._part([(i, p) for i, p in part if i not in bad])
        half = len(part)//2                                            # too much for the compiler, or a version that it cannot survive
        out = {**self._part(part[:half]), **self._part(part[half:])}
        if len(out) == len(part):
            self.most = min(self.most, len(part)-half)
        return out

    def culprits(self, part):
        """For an error whose line the compiler gives with the name of the wrong file: once more, with lines that only one version has."""
        rows = []
        text = self.unit(part, rows)
        if rows[-1][0] > 59000 or self._object(text):
            return set()
        lines = {int(n) for n in re.findall(r'\((\d+)\): Error! E(?!1145|1118)', self.log)}
        return {i for first, i, size in rows for n in lines if first <= n < first+size}

    def copy(self, obj, i, name):
        def back(n):
            m = COPY.fullmatch(n)
            return self.symbol(self.every[int(m[2]) % 1000]) if m else n
        code = self.code(obj, f'zv{i:05d}_{self.names.index(name)}', back)
        own, real = f'zv{i:05d}.c'.encode(), self.compile.name.encode()   # __FILE__ in a copy
        code = Code(code.data, tuple((k, (v[0], v[1].replace(own, real)) if v[0] == 'constant' else v) for k, v in code.refs), code.unknown)
        want = self.target.get(name)
        if not want:
            return code
        data = trim(code.data, len(want.data))
        return Code(data, tuple(r for r in code.refs if r[0] < len(data)), tuple(o for o in code.unknown if o < len(data)))

    def blame(self, text):
        """From the line numbers that -d1 adds. They change the code of 1 of 3,830 functions (Watcom 9.5, 10.6, 11.0).

        The version stands in place, because 10.6 and 11.0 write no line numbers for copies in segments of their own."""
        first, compiler, at, out = 30000, self.compile, 1, {}          # no line of the rest of the file is that high
        for piece in re.split(r'(?m)^(?=@@ )', text):                  # number the lines as they stand in the version
            m = SECTION.match(piece)
            name, body = (m[1] if m else self.names[0]), piece[m.end() if m else 0:]
            if body.strip():
                cut = blank(body).find('{')
                brace = at+(1 if m else 0)+body[:cut].count('\n')
                head = body[:cut] if body[:cut].strip() else self.source[slice(*self.places[name][:2])]
                out[name] = f'{head}\n#line {first+brace}\n{body[cut:].rstrip()}\n#line 1\n'
            at += piece.count('\n')
        parts, out = out, {}
        try:
            self.compile = replace(compiler, flags=(*compiler.flags, '-d1'))
            obj = self._object(self.full(''.join(f'@@ {n}\n{t}' for n, t in parts.items())))
        finally:
            self.compile = compiler
        for name, want in self.target.items() if obj else ():
            got = self.code(obj, name)
            if got.data[:len(want.data)] == want.data and not wrong_references(want, got):    # filler or a table may follow
                continue
            seg, start = obj.find(name)
            rows = sorted((off-start, line-first) for s, off, line in obj.mod.lines if s == seg and off >= start)
            for off, weight in differences(want.data, got.data, self.frame).items():
                line = next((n for o, n in reversed(rows) if o <= off), 0)
                if line > 0:
                    out[line-1] = out.get(line-1, 0)+weight
        return self.through(text, out)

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

    def refused(self, parts):
        """A version that reads a local before it is set."""
        return not all(unset(p[blank(p).find('{'):], self.words) <= self.allowed for p in parts.values())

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
