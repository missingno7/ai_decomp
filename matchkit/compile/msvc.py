"""Many versions of one function with Visual C++: one file for each version, many files in one run of cl.

Renamed copies in one file do not work here as they do with Watcom: Visual C++ 5.0 compiled them differently in 10 of 16
settings, while separate files equalled the normal build in 960 of 960 (tools/probes/vc5.py).

Most of the time goes into headers, so they are expanded once for a batch. On 4,060 accepted functions of one project that
was 3 times as fast and gave the normal code for 97%. Every function is checked at the start, and whole files are used where
it differs. A later version can still differ, so the search has its best versions compiled as whole files too. Two things do not work: cutting the file behind the function (1% differ, static functions vanish, no faster)
and precompiled headers.

A version replaces the body, or the header as well when there is text in front of the first {. Several functions:

    @@ CBindMgr::Load
    { ... }
    @@ CBindMgr::Free
    { ... }

The same source often serves two images with different flags. Give the second one as `also`: its functions and all their
neighbours must hold there as well.
"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ..formats import coff
from ..x86.code import Code, filler_after, is_filler, literal, same_reference, trim
from .compared import Compared
from .source import blank, definitions, sections

NUMBERED = re.compile(r'_?\$[A-Z]+\d+(?:\$\w*)?')                       # $SG123, $T123, _$E12: the number changes with the text
CONSTANT = re.compile(r'\?\?_C@|__real@|_?\$(?:SG|T)\d|\.')
UNSET = re.compile(r"warning C4700: \w+ variable '([^']+)'", re.I)


@dataclass(frozen=True)
class Compiler:
    """cl.exe with its own INCLUDE and PATH only.

    pins: ((file, SHA-256), ...) of cl.exe and the passes it starts. flags: without /c and /Fo, folders absolute.
    include: searched before the folders in `flags`, first the folder of the source itself. system: the INCLUDE variable.
    path: folders that cl.exe needs to start, for mspdb50.dll.
    layouts: ('whole',) where expanding the headers once is known to change code for this compiler build: with Visual C++
    4.2 it changed 200 of 664 functions of one project and a calibrated function's neighbours, and whole files were faster
    end to end there (ignition_recon research/search)."""
    exe: str
    pins: tuple
    flags: tuple
    name: str                                                          # file name of the source, as the compiler sees it
    include: tuple = ()
    system: tuple = ()
    path: tuple = ()
    scratch: str = ''
    timeout: int = 600
    layouts: tuple = ('expanded', 'whole')                             # batch layouts to try, in order (see Functions.calibrate)

    def check(self):
        if not any(Path(f).resolve() == Path(self.exe).resolve() for f, _ in self.pins):
            raise ValueError('pin the compiler itself')
        for file, want in self.pins:
            got = hashlib.sha256(Path(file).read_bytes()).hexdigest()
            if got != want:
                raise ValueError(f'{file} has SHA-256 {got}, expected {want}')

    def __call__(self, texts, real=False):
        """[(object bytes or None, messages)]. real: one text under the real name of the file."""
        names = [self.name] if real else [f'zv{i:05d}{Path(self.name).suffix}' for i in range(len(texts))]
        if len(names) != len(texts):
            raise ValueError('only one file has the real name')
        files, log = self.run(names, texts, '/c')
        own, at = {n: [] for n in names}, names[0]
        for line in log.splitlines():                                  # cl prints the name of a file before its messages
            at = line.strip() if line.strip() in own else at
            own[at].append(line)
        return [(files.get(Path(n).stem+'.obj'), '\n'.join(own[n])) for n in names]

    def expand(self, text):
        """The file after the preprocessor, or None."""
        return self.run([self.name], [text], '/E')[0]

    def run(self, names, texts, mode):
        """({object: bytes}, messages), or for /E (output or None, messages)"""
        if self.scratch:
            Path(self.scratch).mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix='v', dir=self.scratch or None))
        try:
            for n, t in zip(names, texts):
                (work/n).write_bytes(t.encode('latin1'))
            system = os.environ.get('SYSTEMROOT', '')
            env = {'SYSTEMROOT': system, 'INCLUDE': ';'.join(self.system), 'TMP': str(work), 'TEMP': str(work),
                   'PATH': ';'.join((str(Path(self.exe).parent), *self.path, str(Path(system)/'system32')))}
            folders = [x for f in self.include for x in ('/I', f)]
            r = subprocess.run([self.exe, '/nologo', mode, *folders, *self.flags, *names], cwd=work, env=env, capture_output=True,
                               stdin=subprocess.DEVNULL, timeout=self.timeout)
            if mode == '/E':
                return (None if r.returncode else r.stdout.decode('latin1').replace('\r\n', '\n')), r.stderr.decode('latin1')
            return {f.name: f.read_bytes() for f in work.glob('*.obj')}, (r.stdout+r.stderr).decode('latin1')
        finally:
            shutil.rmtree(work, ignore_errors=True)


def plain(symbol):
    """The qualified name of a decorated one, or None: ?Load@CBindMgr@@QAEHPAD@Z is CBindMgr::Load, _main is main."""
    if not symbol.startswith('?'):
        return symbol[1:].split('@')[0] if symbol[:1] in '_@' else symbol
    m = re.match(r'\?(\?[01])?([\w@]+?)@@', symbol)
    if not m:
        return None
    parts = [p for p in m[2].split('@') if p][::-1]
    if m[1]:
        parts.append(('~' if m[1] == '?1' else '')+parts[-1])
    return '::'.join(parts)


class Object:
    """The functions of one object with their references named independently of addresses."""

    def __init__(self, data):
        self.file = coff.Object(data)
        self.where = {s.name: (s.section, s.value) for s in self.file.symbols.values()
                      if s.function and s.section > 0 and self.file.sections[s.section].flags & coff.CODE}
        starts = {}
        for section, value in self.where.values():
            starts.setdefault(section, set()).add(value)
        self.starts = {k: sorted(v) for k, v in starts.items()}

    def code(self, symbol):
        """Up to the next function or the end of the section, with the switch tables and without filler behind it."""
        if symbol not in self.where:
            return None
        number, start = self.where[symbol]
        section = self.file.sections[number]
        end = min((x for x in self.starts[number] if x > start), default=len(section.data))
        data, refs, unknown = bytearray(section.data[start:end]), [], []
        for at, index, kind in sorted(section.relocs):
            if start <= at < end and self.file.symbols[index].name != '__except_list':    # the number 0: mov eax, fs:[0]
                if kind not in (coff.DIR32, coff.REL32):
                    raise ValueError(f'a relocation of kind {kind} in {symbol}')
                ref = self.name(section, at, self.file.symbols[index], kind, number, start, end)
                data[at-start:at-start+4] = bytes(4)
                if ref:
                    refs.append((at-start, ref))
                else:
                    unknown.append(at-start)
        for at, target in calls(data):                                 # inside one section the compiler resolves calls itself
            if at not in dict(refs) and at not in unknown:
                near = next((n for n, w in self.where.items() if w == (number, start+target)), None)
                if near:
                    data[at:at+4] = bytes(4)
                    refs.append((at, ('symbol', near, 0)))
        size = full(data, [*dict(refs), *unknown])
        return Code(bytes(data[:size]), tuple(sorted(refs)), tuple(unknown))

    def name(self, section, at, symbol, kind, number, start, end):
        add = int.from_bytes(section.data[at:at+4], 'little')
        if symbol.section == number and start <= symbol.value+add < end and not (symbol.function and not add):
            return 'inside', symbol.value+add-start
        if symbol.name.startswith('__imp_'):
            return 'import', imported(symbol.name)
        if symbol.section > 0 and CONSTANT.match(symbol.name):
            body = self.file.sections[symbol.section]
            value = literal(bytes(section.data[max(0, at-2):at]), body.data, symbol.value+add)
            hidden = any(symbol.value+add-3 <= x < symbol.value+add+len(value or b'') for x, _, _ in body.relocs)
            return None if value is None or hidden else ('constant', value)
        return None if NUMBERED.fullmatch(symbol.name) else ('symbol', steady(symbol.name), add)


def steady(name):
    """A static of a file or function is _count$S1234, and the number changes with the text in front of it."""
    return re.sub(r'(?<=\w)\$S\d+$', '$S', name)


def full(data, fields):
    """Size without the filler at the end. A switch table there is no filler, though its relocated fields are zero."""
    last = max(fields, default=-4)+4
    return last if last and is_filler(bytes(data[last:])) else max(len(data)-filler_after(bytes(data)), last)


def imported(name):
    """__imp__GetTickCount@0 is GetTickCount in the import table. Some libraries export _AIL_lock@0 with its decoration."""
    name = name.removeprefix('__imp_')
    return name if name.startswith('?') else re.sub(r'@\d+$', '', name.removeprefix('_'))


def calls(data):
    """(offset of the field, target) of the near calls and jumps that leave the code or call its own start."""
    from ..x86.score import decode
    at = 0
    for i in decode(bytes(data)):
        end = at+i.size
        if data[at] in (0xe8, 0xe9) and i.size == 5:
            to = end+int.from_bytes(data[end-4:end], 'little', signed=True)
            if to != end and (data[at] == 0xe8 or not 0 <= to < len(data)):
                yield end-4, to
        at = end


def target(image, address, size, known=None):
    """The wanted code of a function, from a formats.pe.Image. known: references to say differently, {address: reference}."""
    from ..x86.code import original
    code = original(address, size, image.read(address, size), image.fixups(address, size), image.read)
    names = {a: ('import', imported(n) if re.fullmatch(r'_\w+@\d+', n) else n) for a, (_, n) in image.imports.items()} | (known or {})

    def name(ref):
        if ref[0] == 'any':
            return 'any', tuple(name(r) for r in ref[1])
        return names.get(ref[1], ref) if ref[0] == 'at' else ref
    refs = tuple((k, name(v)) for k, v in code.refs)
    cut = full(code.data, dict(refs))
    return Code(code.data[:cut], tuple(r for r in refs if r[0] < cut))


def bound(places):
    """{symbol: address} without the numbers of statics. Two statics of one name with different addresses have none."""
    out = {}
    for name, address in (places or {}).items():
        out.setdefault(steady(name), set()).add(address)
    return {n: a.pop() for n, a in out.items() if len(a) == 1}


@dataclass(frozen=True)
class Build:
    """One more image that is made from the same source. target may miss functions that are not exact there yet."""
    compiler: Compiler
    target: dict
    places: dict
    free: tuple = ()


class Functions(Compared):
    """Functions of one C or C++ file, and the code they should have.

    names: as compile.source.definitions writes them. One that is always expanded inline has no target.
    target: {name: Code}. symbols: {name: decorated name}, needed only where
    the decoration does not lead back to the name, as for overloads and operators.
    places: {symbol: address} of everything that is bound in the image. A reference to a symbol without a place is not
    counted, and confirm asks for it.
    free: symbols of functions that may change, because they do not match yet or the linker dropped them.
    known: locals that may be read unset, because the original does it. also: other builds of the same source."""
    layouts = ('expanded', 'whole')
    ERROR = r'\(\d+\) : ((?:fatal )?error .*)'

    def __init__(self, compiler, source, names, target, symbols=None, frame='esp', fit='grade', known=(), free=(), places=None, also=()):
        compiler.check()
        self.compile, self.source, self.names = compiler, source.replace('\r\n', '\n'), list(names)
        self.target, self.frame, self.fit, self.also, self.free = dict(target), frame, fit, tuple(also), set(free)
        self.places_of = bound(places)
        if not target or set(target)-set(names):
            raise ValueError('target must name functions of `names`')
        for n, code in target.items():
            if filler_after(code.data):
                raise ValueError(f'the target of {n} ends with filler, so nothing can equal it')
        found = definitions(self.source)
        missing = [n for n in self.names if n not in found]
        if missing:
            raise ValueError(f'no definition of {missing}')
        self.places = {n: found[n] for n in self.names}
        self.real, log = self.object(self.source)
        if self.real is None:
            raise ValueError('the source does not compile: '+log[-400:])
        self.allowed = set(UNSET.findall(log)) | set(known)
        self.symbols = {n: (symbols or {}).get(n) or self.symbol(n) for n in self.target}
        lost = [s for s in self.symbols.values() if s not in self.real.where]
        if lost:
            raise ValueError(f'the object has no function {lost}')
        self.others = []
        for b in self.also:
            b.compiler.check()
            data, log = b.compiler([self.source], real=True)[0]
            if data is None:
                raise ValueError('the source does not compile for the other image: '+log[-400:])
            self.others.append(Object(data))
        self.calibrate()

    def needs(self, name, parts):
        # Symbol numbers run through the whole file: a change in one function can change the code of a later one.
        return tuple(sorted(parts))

    def symbol(self, name):
        got = [s for s in self.real.where if plain(s) == name]
        if len(got) != 1:
            raise ValueError(f'{len(got)} symbols could be {name}, say which in `symbols`: {got[:6]}')
        return got[0]

    def object(self, text):
        data, log = self.compile([text], real=True)[0]
        return (Object(data) if data else None), log

    def start(self):
        """The version that the source file holds now."""
        return ''.join(f'@@ {n}\n{self.source[b:e]}\n' for n, (_, b, e) in self.places.items())

    def calibrate(self):
        reasons = []
        layouts = self.compile.layouts
        if not layouts or set(layouts)-set(self.layouts):
            raise ValueError(f'layouts must be taken from {self.layouts}')
        for self.layout in layouts:
            got = self.batch([self.start()]*3)
            if len(got) < 3:
                reasons.append(f'{self.layout}: copies do not compile. {self.error(self.log)}')
                continue
            wrong = sorted({n for g in got.values() for n in g if g[n] != self.placed(self.real.code(self.symbols[n]), self.places_of, n)})
            if not wrong:
                return
            reasons.append(f'{self.layout}: {wrong} differ from the normal build')
        raise ValueError('batching does not reproduce this function. '+'; '.join(reasons))

    # ------------------------------------------------------------ versions
    def parts(self, text):
        """[(start in the source, end, new text)] of one version, in the order of the file."""
        got, out = sections(text, self.names), []
        for name, (a, b, e) in sorted(self.places.items(), key=lambda x: x[1]):
            new = got[name].strip('\n')
            cut = blank(new).find('{')
            if cut < 0:
                raise ValueError('a version without {')
            out.append((a, e, new if new[:cut].strip() else self.source[a:b]+new[cut:]))
        return out

    def full(self, text):
        """The source file with this version in place."""
        out, at = [], 0
        for a, e, new in self.parts(text):
            out += [self.source[at:a], new]
            at = e
        return ''.join(out)+self.source[at:]

    def files(self, texts):
        """One file for each version. Expanded: all versions pass the preprocessor together, between marks."""
        if self.layout == 'whole':
            return [self.full(t) for t in texts]
        versions, out, at = [self.parts(t) for t in texts], [], 0
        for k in range(len(self.names)):
            a, e, _ = versions[0][k]
            out += [self.source[at:a], '\n', *(f'zv_mark\n{v[k][2]}\n' for v in versions), 'zv_mark\n']
            at = e
        pieces = re.split(r'(?m)^[ \t]*zv_mark[ \t]*$', self.compile.expand(''.join(out)+self.source[at:]) or '')
        if len(pieces) != len(self.names)*(len(texts)+1)+1:            # a version that swallows a mark
            return [self.full(t) for t in texts]
        n = len(texts)+1
        return [''.join(pieces[k*n]+pieces[k*n+1+i] for k in range(len(self.names)))+pieces[-1] for i in range(len(texts))]

    def batch(self, texts, wanted=None):
        """{index: {name: Code}} of the versions that compile and read no new local before it is set. Always all functions."""
        out, self.log = {}, ''
        if not texts:
            return out
        for i, (data, log) in enumerate(self.compile(self.files(texts))):
            if data is None:
                self.log = log
            elif set(UNSET.findall(log))-self.allowed:
                self.log = 'reads a local before it is set: '+', '.join(sorted(set(UNSET.findall(log))-self.allowed))
            else:
                obj = Object(data)
                if all(s in obj.where for s in self.symbols.values()):
                    own = f'zv{i:05d}{Path(self.compile.name).suffix}'.encode()
                    out[i] = {n: self.placed(renamed(obj.code(s), own, self.compile.name.encode()), self.places_of, n) for n, s in self.symbols.items()}
        return out

    def settle(self, texts):
        if self.layout == 'whole' or not texts:
            return {}
        fast, self.layout = self.layout, 'whole'
        try:
            return self.evaluate(texts)
        finally:
            self.layout = fast

    def refused(self, parts):
        return False                                                   # warning C4700 is read in batch

    def placed(self, code, places, name=None):
        """Symbols with a known address are named by it, the others are not compared."""
        if places:
            refs, unknown = [], list(code.unknown)
            for k, v in code.refs:
                if v[0] != 'symbol':
                    refs.append((k, v))
                elif v[1] in places:
                    refs.append((k, ('at', places[v[1]]+(v[2] if v[2] < 1 << 31 else v[2]-(1 << 32)))))
                else:
                    unknown.append(k)
            code = Code(code.data, tuple(refs), tuple(sorted(unknown)))
        want = self.target.get(name)
        if not want or len(code.data) <= len(want.data):
            return code
        data = trim(code.data, len(want.data))
        return Code(data, tuple(r for r in code.refs if r[0] < len(data)), tuple(o for o in code.unknown if o < len(data)))

    # ------------------------------------------------------------ the real file
    def confirm(self, text):
        """Compile the whole file normally for every image. The target must hold and no protected neighbour may change."""
        whole = self.full(text)
        obj, _ = self.object(whole)
        if obj is None:
            return 'does not compile in place'
        why = self.compared(obj, self.real, self.target, self.places_of, self.free | set(self.symbols.values()))
        for b, before in zip(self.also, self.others):
            if why:
                break
            data, _ = b.compiler([whole], real=True)[0]
            why = self.compared(Object(data), before, b.target, bound(b.places), set(b.free) | {self.symbols[n] for n in b.target}) if data \
                else 'does not compile'
            why = why and 'other image: '+why
        return why

    def compared(self, obj, before, target, places, free):
        for name, want in target.items():
            got = obj.code(self.symbols[name])
            if got is None:
                return f'{name} is gone'
            got = self.placed(got, places)
            if got.data != want.data:
                return f'{name} differs in place'
            refs = dict(got.refs)
            if any(k in refs and not same_reference(v, refs[k]) for k, v in want.refs) or {k for k, _ in want.refs} != refs.keys() | set(got.unknown):
                return f'{name} refers to something else in place'
            if got.unknown:
                return f'{name}: no name for the reference at {got.unknown[0]:#x}, check it with the project'
        lost = [s for s in before.where if s not in free and before.code(s) != obj.code(s)]
        return f'changes {", ".join(sorted(lost)[:6])}' if lost else None


def renamed(code, own, real):
    """__FILE__ of a version is the name of the real file."""
    return Code(code.data, tuple((k, (v[0], v[1].replace(own, real)) if v[0] == 'constant' else v) for k, v in code.refs), code.unknown)


def compiled_target(compiler, source, names, symbols=None):
    """The code that functions have now, as a target for tests and benchmarks."""
    data, log = compiler([source.replace('\r\n', '\n')], real=True)[0]
    if data is None:
        raise ValueError('the source does not compile: '+log[-400:])
    obj = Object(data)
    pick = {n: (symbols or {}).get(n) or next(s for s in obj.where if plain(s) == n) for n in names}
    return {n: obj.code(s) for n, s in pick.items()}
