#!/usr/bin/env python3
"""layoutkit - reproducible MSVC-family data-layout experiment (stdlib only).

What it does
  Generates C/C++ probe sources (deterministic seed), compiles them with each configured toolchain and
  flag set (CL /c ...), parses the COFF objects itself, and checks a set of data-layout rules (R1..R9 and
  exploratory X1..X3) against the observed .bss/.data/COMMON placement. Every rule carries negative
  controls: wrong models (wrong hash, wrong key, wrong tie direction, wrong table size, ...) that MUST NOT
  reproduce the observation, plus a checker control (a perturbed observation must be rejected).

Usage (Python 3.8+, run with -I; nothing is installed or executed except the configured compilers)
  python -I layoutkit.py selftest                      # hash worked example + checker controls, no compiler
  python -I layoutkit.py versions [--only NAME ...]    # toolchain inventory (PE version resources, SHA-256)
  python -I layoutkit.py run [--only NAME ...] [--flags "/O2" --flags "/Od" ...] [--out DIR]
  python -I layoutkit.py matrix [--out DIR]            # markdown matrix from DIR/results/*.json

  --toolchains FILE  toolchain table (default: msvc_layout_toolchains.json next to this script)
  --out DIR          output root (default: %TEMP%\\msvc_layout; never inside the repository)

Status values per rule: PASS (rule reproduces every sub-test and every control is rejected),
FAIL (rule mismatches at least one sub-test), INCONCLUSIVE (rule held but a control also held),
NA (probe did not compile / no data). Details are in DIR/results/<toolchain>.json.
"""
import argparse
import hashlib
import json
import os
import random
import re
import shutil
import tempfile
import string
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261220
# "/Og /Oi /Ot /Oy /Ob1 /Gs /Gf" = /O2 without /Gy (VC4.2-VC6 CL reject "/Gy-": D4002 ignoring '/G-')
DEFAULT_FLAGSETS = ["/O2", "/Od", "/Og /Oi /Ot /Oy /Ob1 /Gs /Gf", "/Od /Gy"]

# ---------------------------------------------------------------------------------------------------------
# The hash (the rule under test) and the wrong variants used as negative controls
# ---------------------------------------------------------------------------------------------------------


def fold32(name):
    """h = (h >> 4) + 4*h + c per byte (32-bit unsigned), then h ^ (h >> 16). The bucket is fold32 & mask."""
    h = 0
    for c in name.encode("latin1"):
        h = ((h >> 4) + 4 * h + c) & 0xFFFFFFFF
    return (h ^ (h >> 16)) & 0xFFFFFFFF


def raw32(name):
    h = 0
    for c in name.encode("latin1"):
        h = ((h >> 4) + 4 * h + c) & 0xFFFFFFFF
    return h


def bucket(name, mask=0x3FF):
    return fold32(name) & mask


def h31(name):
    h = 0
    for c in name.encode("latin1"):
        h = (31 * h + c) & 0xFFFFFFFF
    return h


def elf_hash(name):
    h = 0
    for c in name.encode("latin1"):
        h = ((h << 4) + c) & 0xFFFFFFFF
        g = h & 0xF0000000
        if g:
            h ^= g >> 24
        h &= ~g & 0xFFFFFFFF
    return h


HASHES = {  # name -> function(key) -> sortable bucket
    "vc_fold_0x3FF": lambda s: fold32(s) & 0x3FF,          # the rule
    "no_fold_0x3FF": lambda s: raw32(s) & 0x3FF,           # control: missing h ^ (h >> 16)
    "fold_0x1FF": lambda s: fold32(s) & 0x1FF,             # control: table of 512
    "fold_0x7FF": lambda s: fold32(s) & 0x7FF,             # control: table of 2048
    "fold_mod1021": lambda s: fold32(s) % 1021,            # control: prime-sized table
    "h31_0x3FF": lambda s: h31(s) & 0x3FF,                 # control: different hash function
    "elf_0x3FF": lambda s: elf_hash(s) & 0x3FF,            # control: different hash function
}


def norm(sym):
    """Compiler-internal name of an emitted symbol: VC4.2/VC5 append '$S<n>' to statics and VC5/VC6 (without the
    Processor Pack) prefix decorated local statics with '_' ('_?x@?1??f@@...$S12'); both are dropped."""
    sym = re.sub(r"\$S\d+$", "", sym)
    return sym[1:] if sym.startswith("_?") else sym


def plain(sym):
    """Undecorated name: '_x' -> x, '?x@@3HA' -> x, '?x@?1??f@@YAHH@Z@4HA' -> x, '_x$S12' -> x."""
    sym = norm(sym)
    if sym.startswith("?"):
        return sym[1:].split("@")[0]
    return sym[1:] if sym.startswith("_") else sym


# ---------------------------------------------------------------------------------------------------------
# COFF object reader (i386)
# ---------------------------------------------------------------------------------------------------------

class Coff:
    def __init__(self, data, name=""):
        self.name = name
        machine, nsec, self.timestamp, symptr, nsyms, optsz, _ = struct.unpack_from("<HHIIIHH", data, 0)
        if machine != 0x14C:
            raise ValueError(f"{name}: machine {machine:#x} is not i386")
        strtab = data[symptr + 18 * nsyms:]

        def sname(off):
            return strtab[off:strtab.index(b"\0", off)].decode("latin1")

        self.sections = []  # (index, name, size, characteristics, comdat_selection)
        for i in range(nsec):
            p = 20 + optsz + 40 * i
            nm = data[p:p + 8].rstrip(b"\0").decode("latin1")
            if nm.startswith("/"):
                nm = sname(int(nm[1:]))
            _vs, _va, size, _raw, _rel, _lin, _nr, _nl, ch = struct.unpack_from("<IIIIIIHHI", data, p + 8)
            self.sections.append({"index": i + 1, "name": nm, "size": size, "chars": ch,
                                  "align": (1 << (((ch >> 20) & 0xF) - 1)) if (ch >> 20) & 0xF else None,
                                  "comdat": None})
        self.symbols = []  # dicts: name, value, section, cls, type
        k = 0
        while k < nsyms:
            p = symptr + 18 * k
            raw = data[p:p + 8]
            nm = sname(struct.unpack_from("<I", raw, 4)[0]) if raw[:4] == b"\0\0\0\0" else raw.rstrip(b"\0").decode("latin1")
            value, secn, typ, cls, naux = struct.unpack_from("<IhHBB", data, p + 8)
            if cls == 3 and value == 0 and naux and 0 < secn <= nsec and self.sections[secn - 1]["chars"] & 0x1000:
                self.sections[secn - 1]["comdat"] = data[p + 18 + 14]
            self.symbols.append({"name": nm, "value": value, "section": secn, "cls": cls, "type": typ, "index": k})
            k += 1 + naux

    def secname(self, n):
        return self.sections[n - 1]["name"] if 0 < n <= len(self.sections) else None

    def data_symbols(self):
        """Named data symbols (external or static) with a section, plus COMMON symbols (section 0, value>0)."""
        out = []
        for s in self.symbols:
            if s["cls"] not in (2, 3):
                continue
            nm = s["name"]
            if nm.startswith((".", "$SG", "??_C", "__real@", "@comp.id", "@feat")) or nm in ("",):
                continue
            if s["section"] > 0:
                sec = self.sections[s["section"] - 1]
                if sec["chars"] & 0x20 or sec["name"].startswith((".text", ".debug", ".drectve")):
                    continue  # code or debug
                out.append({"sym": nm, "section": sec["name"], "secidx": s["section"], "offset": s["value"],
                            "cls": s["cls"], "comdat": sec["comdat"]})
            elif s["section"] == 0 and s["cls"] == 2 and s["value"] > 0 and (s["type"] >> 4) != 2:
                out.append({"sym": nm, "section": "COMMON", "secidx": 0, "offset": None, "size": s["value"],
                            "cls": 2, "comdat": None})
        return out


# ---------------------------------------------------------------------------------------------------------
# PE version resource reader (for toolchain fingerprints)
# ---------------------------------------------------------------------------------------------------------

def pe_info(path):
    b = Path(path).read_bytes()
    info = {"path": str(path), "size": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    try:
        pe = struct.unpack_from("<I", b, 0x3C)[0]
        if b[pe:pe + 4] == b"PE\0\0":
            import datetime
            ts = struct.unpack_from("<I", b, pe + 8)[0]
            info["pe_timestamp_utc"] = datetime.datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    except struct.error:
        pass
    i = b.find(b"\xbd\x04\xef\xfe")  # VS_FIXEDFILEINFO signature
    if i >= 0:
        ms, ls = struct.unpack_from("<II", b, i + 8)
        info["fixed_file_version"] = f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    for key in ("FileVersion", "ProductVersion", "FileDescription"):
        k = (key + "\0").encode("utf-16-le")
        j = b.find(k)
        if j >= 0:
            j += len(k)
            while j % 4:
                j += 1
            end = j
            while end + 1 < len(b) and b[end:end + 2] != b"\0\0":
                end += 2
            try:
                info[key] = b[j:end].decode("utf-16-le").strip()
            except UnicodeDecodeError:
                pass
    return info


# ---------------------------------------------------------------------------------------------------------
# Toolchains
# ---------------------------------------------------------------------------------------------------------

def load_toolchains(path):
    return json.loads(Path(path).read_text())["toolchains"]


def find_file(dirs, name):
    for d in dirs:
        if d.is_dir():
            for f in d.iterdir():
                if f.name.lower() == name.lower():
                    return f
    return None


def toolchain_env(tc):
    root = Path(tc["root"])
    bins = [root / p for p in tc["bin"]]
    extra = [Path(p) if os.path.isabs(p) else root / p for p in tc.get("path", [])]
    sysroot = os.environ.get("SystemRoot", r"C:\Windows")
    e = {k: v for k, v in os.environ.items()
         if k.upper() not in ("CL", "_CL_", "LINK", "_LINK_", "INCLUDE", "LIB", "LIBPATH", "PATH", "ICL", "_ICL_")
         and not k.upper().startswith(("ICL", "INTEL"))}
    e["PATH"] = ";".join(str(p) for p in bins + extra + [Path(sysroot) / "System32", Path(sysroot)])
    e["INCLUDE"] = ";".join(str(Path(p) if os.path.isabs(p) else root / p) for p in tc.get("include", []))
    e["LIB"] = ";".join(str(Path(p) if os.path.isabs(p) else root / p) for p in tc.get("lib", []))
    for k, v in tc.get("env", {}).items():
        e[k] = v
    return e


def toolchain_inventory(tc):
    root = Path(tc["root"])
    dirs = [root / p for p in tc["bin"]] + [Path(p) if os.path.isabs(p) else root / p for p in tc.get("path", [])]
    e = toolchain_env(tc)
    inv = {"name": tc["name"], "root": str(root), "driver": tc["driver"], "base_flags": tc.get("base_flags", ["/nologo", "/c"]),
           "env": {k: e.get(k, "") for k in ("PATH", "INCLUDE", "LIB")}, "files": {}}
    for f in tc["fingerprint"]:
        p = find_file(dirs, f)
        inv["files"][f] = pe_info(p) if p else {"missing": True}
    return inv


def compile_batch(tc, flags, sources, workdir, timeout=300):
    """Compile all sources (absolute paths) into workdir; returns {source stem: (obj path or None, log)}."""
    workdir.mkdir(parents=True, exist_ok=True)
    tmp = workdir / "tmp"
    tmp.mkdir(exist_ok=True)
    env = toolchain_env(tc)
    env["TMP"] = env["TEMP"] = str(tmp)
    drv = find_file([Path(tc["root"]) / p for p in tc["bin"]], tc["driver"])
    if drv is None:
        return {Path(s).stem: (None, f"driver {tc['driver']} not found") for s in sources}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(12, os.cpu_count() or 4)) as ex:
        outs = list(ex.map(lambda s: compile_one(tc, drv, flags, s, workdir, env, timeout), sources))
    return dict(outs)


def compile_one(tc, drv, flags, src, workdir, env, timeout):
    """One CL invocation per file: a failing probe cannot hide another."""
    if True:
        stem = Path(src).stem
        obj = workdir / f"{stem}.obj"
        if obj.exists():
            obj.unlink()
        cmd = [str(drv), *tc.get("base_flags", ["/nologo", "/c"]), *flags.split(), f"/Fo{obj}", str(src)]
        try:
            r = subprocess.run(cmd, cwd=workdir, env=env, capture_output=True, timeout=timeout)
            log = (r.stdout + r.stderr).decode("latin1", "replace")
            rc = r.returncode
        except (OSError, subprocess.TimeoutExpired) as ex:
            log, rc = f"{type(ex).__name__}: {ex}", -1
        (workdir / f"{stem}.log").write_text(" ".join(cmd) + f"\nrc={rc}\n" + log)
        warn = re.findall(r"Command line warning D\d+ : [^\r\n]*", log)
        if warn:  # an ignored option means the flag set was not what was asked for: treat as failure
            rc = rc or 99
        return stem, (obj if rc == 0 and obj.exists() else None, f"rc={rc} " + log.strip()[-800:])


# ---------------------------------------------------------------------------------------------------------
# Probe source generation
# ---------------------------------------------------------------------------------------------------------

STRUCTS = """struct S1 { char a; };
struct S3 { char a; char b; char c; };
struct S4 { short a; char b; };
struct S8 { int a; char b; };
struct S16 { double a; char b; };
struct SA { char a[5]; };
"""
# type -> (decl base, array suffix, size, natural alignment, kind, field type)
TYPES = {
    "char": ("char", "", 1, 1, "scalar", "char"),
    "short": ("short", "", 2, 2, "scalar", "short"),
    "int": ("int", "", 4, 4, "scalar", "int"),
    "double": ("double", "", 8, 8, "scalar", "double"),
    "ptr": ("void *", "", 4, 4, "scalar", "void *"),
    "char[1]": ("char", "[1]", 1, 1, "array", "char"),
    "char[2]": ("char", "[2]", 2, 1, "array", "char"),
    "char[3]": ("char", "[3]", 3, 1, "array", "char"),
    "char[4]": ("char", "[4]", 4, 1, "array", "char"),
    "char[5]": ("char", "[5]", 5, 1, "array", "char"),
    "char[7]": ("char", "[7]", 7, 1, "array", "char"),
    "char[10]": ("char", "[10]", 10, 1, "array", "char"),
    "char[16]": ("char", "[16]", 16, 1, "array", "char"),
    "short[1]": ("short", "[1]", 2, 2, "array", "short"),
    "short[3]": ("short", "[3]", 6, 2, "array", "short"),
    "int[3]": ("int", "[3]", 12, 4, "array", "int"),
    "double[1]": ("double", "[1]", 8, 8, "array", "double"),
    "double[3]": ("double", "[3]", 24, 8, "array", "double"),
    "S1": ("struct S1", "", 1, 1, "struct", "char"),
    "S3": ("struct S3", "", 3, 1, "struct", "char"),
    "S4": ("struct S4", "", 4, 2, "struct", "short"),
    "S8": ("struct S8", "", 8, 4, "struct", "int"),
    "S16": ("struct S16", "", 16, 8, "struct", "double"),
    "SA": ("struct SA", "", 5, 1, "struct", None),
}


class V:
    """One variable of a probe."""

    def __init__(self, name, ty="int", scope="file", static=False, init=None, const=False, func=None,
                 extern_first=False, zero_spelling="0"):
        self.name, self.ty, self.scope, self.static, self.init = name, ty, scope, static, init
        self.const, self.func, self.extern_first, self.zero_spelling = const, func, extern_first, zero_spelling
        self.pos = None       # textual position of the definition (0, 1, ...)
        self.decl_pos = None  # textual position of the first declaration (extern or definition)

    @property
    def size(self):
        return TYPES[self.ty][2]

    def init_text(self, lang):
        base, arr, _size, _al, kind, _ft = TYPES[self.ty]
        if self.init is None:
            return ""
        if self.init == "zero":
            if kind != "scalar":
                return " = {0}"
            if self.ty == "double":
                return " = 0.0"
            if self.ty == "ptr":
                return " = ((void *)0)" if lang == "c" and self.zero_spelling == "NULL" else " = 0"
            return {"0": " = 0", "FALSE": " = FALSE_", "0L": " = 0L", "chr": " = '\\0'"}.get(self.zero_spelling, " = 0")
        if self.init == "value":
            if kind == "struct":
                return " = {{5}}" if self.ty == "SA" else " = {5}"
            if kind == "array":
                return " = {5}"
            if self.ty == "double":
                return " = 1.5"
            if self.ty == "ptr":
                return " = (void *)16"
            return " = 5"
        raise ValueError(self.init)

    def decl(self, lang):
        base, arr, *_ = TYPES[self.ty]
        q = "static " if self.static else ""
        c = "const " if self.const else ""
        return f"{q}{c}{base} {self.name}{arr}{self.init_text(lang)};"

    def lvalue(self):
        kind, ft = TYPES[self.ty][4], TYPES[self.ty][5]
        if kind == "array":
            return f"{self.name}[0]", ft
        if kind == "struct":
            return (f"{self.name}.a[0]", "char") if self.ty == "SA" else (f"{self.name}.a", ft)
        return self.name, ft

    def write(self):
        lv, ft = self.lvalue()
        return f"{lv} = ({ft})v;" if ft != "void *" else f"{lv} = (void *)v;"

    def read(self):
        lv, _ = self.lvalue()
        return f"(int){lv}"


class Probe:
    """A list of top-level items: V (file scope), ("func", fname, [V local statics]), ("extern", V), ("raw", text)."""

    def __init__(self, name, lang, rules, note=""):
        self.name, self.lang, self.rules, self.note = name, lang, rules, note
        self.items = []
        self.extra = []     # variables defined by raw text (X2); positions set by the generator
        self.pos_base = 0

    def file_var(self, v):
        self.items.append(v)
        return v

    def extern(self, v):
        self.items.append(("extern", v))

    def func(self, fname, locals_):
        for v in locals_:
            v.scope, v.func = "local", fname
        self.items.append(("func", fname, locals_))

    def raw(self, text):
        self.items.append(("raw", text))

    def vars(self):
        out = list(self.extra)
        for it in self.items:
            if isinstance(it, V):
                out.append(it)
            elif it[0] == "func":
                out += it[2]
        return out

    def source(self):
        lines = [f"/* layoutkit probe {self.name} ({self.note}) */", "#define FALSE_ 0", STRUCTS.strip()]
        pos = self.pos_base
        seen = {}
        file_vars, consts = [], []
        for it in self.items:
            if isinstance(it, V):
                it.pos = pos
                it.decl_pos = seen.get(it.name, pos)
                pos += 1
                lines.append(it.decl(self.lang))
                (consts if it.const else file_vars).append(it)
            elif it[0] == "extern":
                v = it[1]
                seen.setdefault(v.name, pos)
                pos += 1
                base, arr, *_ = TYPES[v.ty]
                lines.append(f"extern {base} {v.name}{arr};")
            elif it[0] == "raw":
                lines.append(it[1])
            elif it[0] == "func":
                _, fname, locs = it
                body = [f"int {fname}(int v)", "{"]
                for v in locs:
                    v.pos = v.decl_pos = pos
                    pos += 1
                    body.append("    " + v.decl(self.lang))
                for v in locs:
                    if not v.const:
                        body.append("    if (v > 1) " + v.write())
                body.append("    return 0" + "".join(f" + {v.read()}" for v in locs) + ";")
                body.append("}")
                lines += body
        # only internal-linkage variables need a reference to be emitted; external definitions always are
        # (keeps old optimisers fast: VC4.2 C2 is quadratic on a 1500-term function)
        file_vars = [v for v in file_vars if v.static]
        if file_vars:
            lines.append("void touch_all(int v)\n{")
            lines += ["    " + v.write() for v in file_vars]
            lines.append("}")
            lines.append("int read_all(void)\n{\n    return 0" + "".join(f"\n        + {v.read()}" for v in file_vars) + ";\n}")
        for i, v in enumerate(consts):
            lines.append(f"const void *const_addr_{i}(void) {{ return &{v.name}; }}")
        return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------------------
# Name generation (deterministic)
# ---------------------------------------------------------------------------------------------------------

FIRST = string.ascii_letters + "_"
REST = string.ascii_letters + string.digits + "_"
RESERVED = {"do", "if", "for", "int", "new", "try", "asm", "auto", "case", "char", "else", "enum", "goto", "long",
            "this", "void", "break", "catch", "class", "const", "float", "short", "throw", "union", "while",
            "delete", "double", "extern", "friend", "inline", "public", "return", "signed", "sizeof", "static",
            "struct", "switch", "default", "private", "typedef", "virtual", "continue", "register", "template",
            "unsigned", "volatile", "operator", "protected", "v", "main", "bool", "true", "false", "mutable",
            "typeid", "using", "wchar_t", "explicit", "typename", "namespace", "FALSE_", "touch_all", "read_all"}


class Names:
    def __init__(self, rng):
        self.rng = rng
        self.used = set()

    def ok(self, n):
        return n not in self.used and n not in RESERVED and not n.startswith("__") and not n.startswith(("S1", "S3", "S4", "S8", "S16", "SA")) \
            and not re.match(r"_[A-Z]", n)

    def one(self, lo=1, hi=12):
        while True:
            k = self.rng.randint(lo, hi)
            n = self.rng.choice(FIRST) + "".join(self.rng.choice(REST) for _ in range(k - 1))
            if self.ok(n):
                self.used.add(n)
                return n

    def many(self, n, lo=1, hi=12):
        return [self.one(lo, hi) for _ in range(n)]

    def pool(self, n, lo=3, hi=9):
        """Candidate names (not reserved yet)."""
        out = []
        while len(out) < n:
            k = self.rng.randint(lo, hi)
            s = self.rng.choice(FIRST) + "".join(self.rng.choice(REST) for _ in range(k - 1))
            if self.ok(s):
                out.append(s)
        return out

    def take(self, n):
        if not self.ok(n):
            return False
        self.used.add(n)
        return True


SCALARS = ["char", "short", "int", "double", "ptr", "char[3]", "char[7]", "int[3]", "short[3]", "char[10]"]


def make_probes(seed=SEED):
    rng = random.Random(seed)
    nm = Names(rng)
    P = []

    # R1: hash order of uninitialised file-scope variables (plain key), random names, mixed sizes
    for lang in ("c", "cpp"):
        for t in range(4):
            p = Probe(f"r1_{lang}_{t}", lang, ["R1", "R2", "R6", "R9"], "40 random uninitialised file-scope names")
            for i, n in enumerate(nm.many(40)):
                st = (lang == "c") or (i % 3 == 0)
                p.file_var(V(n, SCALARS[i % len(SCALARS)], static=st))
            P.append(p)
    p = Probe("r1_cpp_long", "cpp", ["R1", "R9"], "30 long names (40..240 chars)")
    for i, n in enumerate(nm.many(30, 40, 240)):
        p.file_var(V(n, "int", static=bool(i % 2)))
    P.append(p)
    p = Probe("r1_cpp_dense", "cpp", ["R1", "R2", "R9"], "1500 int globals: dense table, many ties")
    for n in nm.many(1500, 1, 10):
        p.file_var(V(n, "int"))
    P.append(p)

    # R2: deliberate collisions (equal bucket), several permutations, plus extern pre-declarations
    pool = nm.pool(60000)
    by = {}
    for s in pool:
        by.setdefault(bucket(s), []).append(s)
    groups = []
    for b in sorted(by, key=lambda b: -len(set(by[b]))):
        g = []
        for s in by[b]:
            if s not in g and nm.ok(s):
                g.append(s)
        if len(g) >= 5:
            g = g[:5]
            for s in g:
                nm.take(s)
            groups.append(g)
        if len(groups) == 6:
            break
    for lang in ("c", "cpp"):
        for perm in range(3):
            p = Probe(f"r2_{lang}_{perm}", lang, ["R2", "R1", "R9"], "colliding groups (5 names per bucket) + fillers")
            fill = nm.many(12)
            items = []
            for gi, g in enumerate(groups[perm * 2:perm * 2 + 2] if lang == "c" else groups[perm:perm + 3]):
                g2 = list(g)
                rng.shuffle(g2)
                items += [(s, gi) for s in g2]
            items += [(s, None) for s in fill]
            rng.shuffle(items)
            for i, (s, _g) in enumerate(items):
                p.file_var(V(s, "int" if i % 2 else "char", static=(lang == "c")))
            P.append(p)
    # extern-first: declaration order differs from definition order (insertion = first declaration?)
    p = Probe("r2_cpp_extern", "cpp", ["R2", "R9"], "colliding groups declared extern in one order, defined in another")
    for g in groups[3:6]:
        for s in g:
            p.extern(V(s))
    for g in groups[3:6]:
        for s in reversed(g):
            p.file_var(V(s))
    P.append(p)

    # R3: function-local statics (C++: decorated key) interleaved with file-scope uninitialised globals
    for lang in ("cpp", "c"):
        for t in range(2):
            p = Probe(f"r3_{lang}_{t}", lang, ["R3", "R9"], "local statics in 4 functions + file-scope uninitialised")
            fn = 0
            for k in range(6):
                for n in nm.many(4):
                    p.file_var(V(n, "int", static=(lang == "c") or k % 2 == 0))
                if k % 3 != 2:
                    p.func(f"lf_{t}_{fn}" if lang == "cpp" else f"clf{t}{fn}", [V(n, "int", static=True) for n in nm.many(4)])
                    fn += 1
            P.append(p)
    # R3 template used to construct decorated-key collisions in a second phase (per toolchain)
    for lang in ("cpp", "c"):
        p = Probe(f"r3_{lang}_tmpl", lang, ["R3"], "template: one local static QZQtmpl in tiefunc")
        p.func("tiefunc", [V("QZQtmpl", "int", static=True)])
        P.append(p)

    # R4: explicitly zero-initialised variables
    spellings = ["0", "FALSE", "0L", "chr"]
    for lang in ("c", "cpp"):
        for t in range(2):
            p = Probe(f"r4_{lang}_{t}", lang, ["R4", "R5", "R6", "R9"], "uninitialised / = 0 / = value interleaved")
            for i in range(30):
                n = nm.one()
                r = rng.random()
                ty = ["int", "char", "short", "ptr", "int", "double"][i % 6]
                if r < 0.4:
                    p.file_var(V(n, ty, static=True if lang == "c" else (i % 2 == 0)))
                elif r < 0.8:
                    p.file_var(V(n, ty, static=(i % 3 == 0), init="zero",
                                 zero_spelling="NULL" if ty == "ptr" else spellings[i % 4]))
                else:
                    p.file_var(V(n, ty, static=(i % 3 == 1), init="value"))
                if i % 10 == 9:
                    p.func(f"zf{lang}{t}{i}", [V(nm.one(), "int", static=True, init="zero"),
                                               V(nm.one(), "int", static=True),
                                               V(nm.one(), "int", static=True, init="zero"),
                                               V(nm.one(), "int", static=True, init="value")])
            P.append(p)
    # R4/R5 with extern pre-declarations in reverse order (header style): definition or declaration order?
    p = Probe("r4_cpp_extern", "cpp", ["R4", "R5", "R2", "R9"], "extern-declared (reversed) zero-init, init and uninit")
    vz = [V(n, "int", init="zero") for n in nm.many(8)]
    vv = [V(n, "int", init="value") for n in nm.many(8)]
    vu = [V(n, "int") for n in nm.many(8)]
    for v in reversed(vz + vv + vu):
        p.extern(v)
    mix = vz + vv + vu
    rng.shuffle(mix)
    for v in mix:
        p.file_var(v)
    P.append(p)

    # X1: zero-initialised aggregates, floating zero, const zero
    for lang in ("c", "cpp"):
        p = Probe(f"x1_{lang}_agg", lang, ["X1", "R9"], "= {0} aggregates, = 0.0, const = 0, interleaved")
        tys = ["int[3]", "S8", "char[10]", "S16", "double", "int", "S1", "char[3]"]
        for i, ty in enumerate(tys * 2):
            p.file_var(V(nm.one(), "int", static=True if lang == "c" else False))
            p.file_var(V(nm.one(), ty, static=(lang == "c" or i % 2 == 0), init="zero"))
        for i in range(3):
            p.file_var(V(nm.one(), "int", static=(lang == "c"), init="zero", const=True))
        P.append(p)

    # R5: initialised (non-zero) data
    for lang in ("c", "cpp"):
        p = Probe(f"r5_{lang}", lang, ["R5", "R6", "R9"], "initialised .data, random names, mixed types")
        for i in range(30):
            ty = (SCALARS + ["S8", "S3", "S16"])[i % 13]
            p.file_var(V(nm.one(), ty, static=(i % 3 == 0), init="value"))
            if i % 10 == 4:
                p.func(f"df{lang}{i}", [V(nm.one(), "int", static=True, init="value"),
                                        V(nm.one(), "char", static=True, init="value")])
        P.append(p)

    # R6: alignment, every type in several sequences; uninitialised (hashed) and zero-initialised (ordered)
    for lang in ("c", "cpp"):
        for t in range(3):
            p = Probe(f"r6_{lang}_{t}", lang, ["R6", "R1", "R4", "R9"], "alignment of all types")
            tys = list(TYPES)
            rng.shuffle(tys)
            for ty in tys:
                p.file_var(V(nm.one(), "char", static=True))
                p.file_var(V(nm.one(), ty, static=True))
            for ty in tys:
                p.file_var(V(nm.one(), "char", static=True, init="zero"))
                p.file_var(V(nm.one(), ty, static=True, init="zero"))
            for ty in tys:
                p.file_var(V(nm.one(), "char", static=True, init="value"))
                p.file_var(V(nm.one(), ty, static=True, init="value"))
            P.append(p)

    # R6 exhaustive pairs: zero-initialised (definition-ordered) groups "double, r x char, A, B" for every
    # ordered type pair (A, B) and every start residue r = 0..7 (the double resets to an 8-aligned offset)
    for r in range(8):
        p = Probe(f"r6_seq_r{r}", "cpp", ["R6", "R9"], f"every type pair after an 8-aligned double + {r} chars")
        for a in TYPES:
            for b in TYPES:
                p.file_var(V(nm.one(4, 10), "double", init="zero"))
                for _ in range(r):
                    p.file_var(V(nm.one(4, 10), "char", init="zero"))
                p.file_var(V(nm.one(4, 10), a, init="zero"))
                p.file_var(V(nm.one(4, 10), b, init="zero"))
        P.append(p)

    # R6 counterexample probe (VC6 C2 12.00): char[16], short[3], char[5], SA placed in the hashed region
    # (names chosen with ascending buckets) and the same sequence in the zero-initialised region
    p = Probe("r6_hashed_seq", "cpp", ["R6", "R9"], "same type sequence hashed (uninitialised) and zero-initialised")
    seq = ["char[16]", "short[3]", "char[5]", "SA", "char", "S3", "char[5]", "char[1]"]
    for k in range(3):
        cands = sorted(nm.pool(400), key=bucket)
        step = len(cands) // (len(seq) + 1)
        picks = [cands[(i + 1) * step] for i in range(len(seq))]
        for n, ty in zip(picks, seq):
            if nm.take(n):
                p.file_var(V(n, ty, static=True))
    for k in range(3):
        for ty in seq:
            p.file_var(V(nm.one(), ty, static=True, init="zero"))
    P.append(p)

    # R7: C tentative definitions vs C++ definitions
    for lang in ("c", "cpp"):
        p = Probe(f"r7_{lang}", lang, ["R7", "R9"], "extern-linkage uninitialised definitions")
        for ty in ["int", "char", "double", "int[3]", "char[10]", "S16"]:
            p.file_var(V(nm.one(), ty))
        p.file_var(V(nm.one(), "int", static=True))
        P.append(p)

    # R8: table size. Pairs whose fold agrees in bits 0..9 and 11..15 and differs in bit 10, defined
    # (bit10 = 0) first: a 1024 table ties them (reverse definition -> bit10=1 first), a >= 2048 table orders
    # bit10=0 first. Plus random names to separate 1024 from smaller tables / other hashes.
    pool = nm.pool(200000, 3, 8)
    cls = {}
    pairs = []
    for s in pool:
        f = fold32(s)
        c = f & 0xFBFF
        o = cls.get(c)
        if o is not None and (fold32(o) ^ f) & 0x400 and nm.ok(s) and nm.ok(o) and s != o:
            lo, hi = (o, s) if not fold32(o) & 0x400 else (s, o)
            nm.take(lo), nm.take(hi)
            pairs.append((lo, hi))
            del cls[c]
            if len(pairs) == 8:
                break
        else:
            cls[c] = s
    p = Probe("r8_cpp", "cpp", ["R8", "R9"], "bit-10-only pairs + 120 random names")
    for lo, hi in pairs:
        p.file_var(V(lo))
        p.file_var(V(hi))
    for n in nm.many(120):
        p.file_var(V(n))
    P.append(p)

    # X2: C++ class static data members and namespace-scope variables (exploratory, rule found on VC6):
    # class statics hash on their decorated symbol in the global table; a namespace is one entry of the global
    # table keyed by its name, and its members follow as a block ordered by their own (smaller) table.
    for t in range(2):
        P.append(make_x2(nm, rng, t))
    return P


def make_x2(nm, rng, t):
    p = Probe(f"x2_cpp_scopes_{t}", "cpp", ["X2", "R9"], "class statics, namespaces (one nested), globals")
    pos = 0
    lines = []
    allv = []

    def mk(name, ns=(), cls=None):
        v = V(name)
        v.ns, v.cls = ns, cls
        return v

    classes = {}
    for c in (f"Hc{t}a", f"Hc{t}b"):
        vs = [mk(n, cls=c) for n in nm.many(10)]
        lines.append(f"struct {c} {{")
        for v in vs:
            v.decl_pos = pos
            pos += 1
            lines.append(f"    static int {v.name};")
        lines.append("};")
        classes[c] = vs
        allv += vs
    nsnames = [nm.one(2, 6) for _ in range(3)]
    inner = nm.one(2, 6)
    p.ns_pos = {}

    def ns_block(path, members, nested=None):
        nonlocal pos
        p.ns_pos[path] = pos
        pos += 1
        lines.append(f"namespace {path[-1]} {{")
        half = len(members) // 2
        for v in members[:half]:
            v.decl_pos = v.pos = pos
            pos += 1
            lines.append(f"int {v.name};")
        if nested:
            ns_block(path + (nested[0],), nested[1])
        for v in members[half:]:
            v.decl_pos = v.pos = pos
            pos += 1
            lines.append(f"int {v.name};")
        lines.append("}")

    def globs(k):
        nonlocal pos
        out = []
        for n in nm.many(k):
            v = mk(n)
            v.decl_pos = v.pos = pos
            pos += 1
            lines.append(f"int {n};")
            out.append(v)
        return out

    n1 = [mk(n, (nsnames[0],)) for n in nm.many(24)]
    n1i = [mk(n, (nsnames[0], inner)) for n in nm.many(10)]
    ns_block((nsnames[0],), n1, (inner, n1i))
    allv += n1 + n1i
    allv += globs(15)
    n2 = [mk(n, (nsnames[1],)) for n in nm.many(24)]
    ns_block((nsnames[1],), n2)
    allv += n2
    for c, vs in classes.items():
        for v in vs:
            v.pos = pos
            pos += 1
            lines.append(f"int {c}::{v.name};")
    allv += globs(15)
    n3 = [mk(n, (nsnames[2],)) for n in nm.many(24)]
    ns_block((nsnames[2],), n3)
    allv += n3

    def qual(v):
        if v.cls:
            return f"{v.cls}::{v.name}"
        return "::".join(v.ns + (v.name,)) if v.ns else v.name
    lines.append("void touch_x2(int v)\n{\n" + "".join(f"    {qual(v)} = v;\n" for v in allv) + "}")
    lines.append("int read_x2(void)\n{\n    return 0" + "".join(f"\n        + {qual(v)}" for v in allv) + ";\n}")
    p.raw("\n".join(lines))
    p.extra = allv
    p.x2 = {"class": [v.name for vs in classes.values() for v in vs], "ns": [v.name for v in allv if v.ns]}
    return p


def scoped_order(p, ob, top_mask=0x3FF, ns_mask=0xFF, class_key="symbol", ns_key="name", member_key="plain",
                 tie="reverse"):
    """X2 model: a tree of tables. Global table (top_mask): globals (plain), class statics (class_key),
    namespaces (ns_key -> one block); a namespace table (ns_mask): members (member_key), nested namespaces."""
    sgn = -1 if tie == "reverse" else 1
    vs = [v for v in p.vars() if v.name in ob["vars"]]

    def entries(path, mask):
        out = []
        for v in vs:
            if getattr(v, "ns", ()) == path:
                if path:
                    k = v.name if member_key == "plain" else norm(ob["vars"][v.name]["sym"])
                else:
                    k = norm(ob["vars"][v.name]["sym"]) if (getattr(v, "cls", None) and class_key == "symbol") else v.name
                out.append((fold32(k) & mask, sgn * v.decl_pos, [v.name]))
        for q, qpos in p.ns_pos.items():
            if len(q) == len(path) + 1 and q[:len(path)] == path:
                k = q[-1] if ns_key == "name" else "::".join(q)
                out.append((fold32(k) & mask, sgn * qpos, entries(q, ns_mask)))
        flat = []
        for _b, _p, names in sorted(out, key=lambda e: (e[0], e[1])):
            flat += names
        return flat
    return entries((), top_mask)
    P.append(p)
    return P


def make_phase2(templates, seed=SEED + 1):
    """R3 collision probes: local statics whose decorated key collides with globals / each other.
    templates: {lang: symbol emitted for QZQtmpl in tiefunc} (decoration differs between compilers)."""
    rng = random.Random(seed)
    nm = Names(rng)
    P = []
    for lang, sym in templates.items():
        if not sym or "QZQtmpl" not in sym:
            continue
        pat = sym.replace("QZQtmpl", "{}")
        key_of = lambda n: pat.format(n) if lang == "cpp" else None  # noqa: E731
        if lang != "cpp":
            continue  # C local statics: key discovered separately (r3_c_*)
        globs = nm.many(10)
        tb = {bucket(g): g for g in globs}
        locs = []
        for s in nm.pool(80000):
            b = bucket(key_of(s))
            if b in tb and nm.ok(s) and len(locs) < 10:
                nm.take(s)
                locs.append((s, tb[b]))
        p = Probe(f"r3_{lang}_tie", lang, ["R3", "R2", "R9"], "local statics colliding with globals (decorated key)")
        half = len(locs) // 2
        for g in globs[:5]:
            p.file_var(V(g))
        p.func("tiefunc", [V(s, "int", static=True) for s, _ in locs])
        for g in globs[5:]:
            p.file_var(V(g))
        p.r3_pairs = locs
        P.append(p)
    return P


# ---------------------------------------------------------------------------------------------------------
# Observation: map probe variables to symbols
# ---------------------------------------------------------------------------------------------------------

def observe(probe, objpath):
    o = Coff(objpath.read_bytes(), objpath.name)
    syms = o.data_symbols()
    by_plain = {}
    for s in syms:
        by_plain.setdefault(plain(s["sym"]), []).append(s)
    obs = {}
    for v in probe.vars():
        cand = [s for s in by_plain.get(v.name, [])]
        if not cand and v.scope == "local":  # other spellings of local statics (Intel: 'name_1')
            rx = re.compile(r"^_?" + re.escape(v.name) + r"[_.$]\d+$")
            cand = [s for s in syms if rx.search(s["sym"])]
        if v.scope == "local" and len(cand) > 1:
            cand = [s for s in cand if v.func in s["sym"]] or cand
        if len(cand) == 1:
            obs[v.name] = cand[0]
        elif len(cand) > 1:
            obs[v.name] = dict(cand[0], ambiguous=[c["sym"] for c in cand])
    sections = {s["name"]: {k: s[k] for k in ("size", "align", "comdat")} for s in o.sections}
    # unmatched data symbols (e.g. anonymous local statics) are kept for diagnosis
    known = {id(x) for x in obs.values()}
    extra = [s for s in syms if id(s) not in known and plain(s["sym"]) not in {v.name for v in probe.vars()}]
    return {"vars": obs, "sections": sections, "unmatched_data_symbols": [s["sym"] for s in extra][:50]}


def section_order(probe, ob, secname):
    """Names of probe variables observed in sections called secname, in (section index, offset) order."""
    rows = [(s["secidx"], s["offset"], n) for n, s in ob["vars"].items() if s["section"] == secname]
    secidx = {r[0] for r in rows}
    return [n for _, _, n in sorted(rows)], len(secidx)


# ---------------------------------------------------------------------------------------------------------
# Models and checks
# ---------------------------------------------------------------------------------------------------------

def hashed_order(vs, keyf, hashf, tie="reverse", posattr="decl_pos"):
    sgn = -1 if tie == "reverse" else 1
    return [v.name for v in sorted(vs, key=lambda v: (hashf(keyf(v)), sgn * getattr(v, posattr)))]


def compare(name, observed, predicted, must_match):
    ok = observed == predicted
    d = {"model": name, "matches": ok}
    if not ok:
        i = next((k for k in range(min(len(observed), len(predicted))) if observed[k] != predicted[k]), None)
        d["first_difference"] = i
        if i is not None:
            d["observed_at"] = observed[i:i + 3]
            d["predicted_at"] = predicted[i:i + 3]
        if len(observed) != len(predicted):
            d["lengths"] = [len(observed), len(predicted)]
    d["role"] = "rule" if must_match else "control"
    return d


def perturb(lst):
    """Checker control: swap the first adjacent pair (a perturbed observation must be rejected)."""
    if len(lst) < 2:
        return None
    x = list(lst)
    x[0], x[1] = x[1], x[0]
    return x


def verdict(results):
    """results: list of compare dicts. PASS if all rule models match and all controls do not."""
    rule = [r for r in results if r["role"] == "rule"]
    ctl = [r for r in results if r["role"] == "control"]
    if not rule:
        return "NA"
    if not all(r["matches"] for r in rule):
        return "FAIL"
    if any(r["matches"] for r in ctl):
        return "INCONCLUSIVE"
    return "PASS"


def keyf_factory(ob, mode):
    """Key used for hashing a variable: 'plain' name, raw emitted 'symbol', 'symbol_noprefix'
    (emitted symbol without one leading '_'), or 'rule' (local statics: symbol, others: plain)."""
    def f(v):
        raw = ob["vars"][v.name]["sym"]
        s = norm(raw)
        if mode == "plain":
            return v.name
        if mode == "symbol":
            return s
        if mode == "raw":
            return raw
        if mode == "rule_raw":
            return raw if v.scope == "local" else v.name
        if mode == "symbol_noprefix":
            return s[1:] if s.startswith("_") else s
        if mode == "rule":
            return s if v.scope == "local" else v.name
        if mode == "rule_noprefix":
            return (s[1:] if s.startswith("_") else s) if v.scope == "local" else v.name
        raise ValueError(mode)
    return f


def in_bss_predicted(v, lang):
    """Rule-model section of a variable (R4, R5, R7)."""
    if v.const:
        return "const"
    if v.init == "value":
        return ".data"
    if v.init is None and lang == "c" and v.scope == "file" and not v.static:
        return "COMMON"
    return ".bss"


def bss_model(probe, ob, keymode="rule", hashname="vc_fold_0x3FF", tie="reverse", zero="tail_definition",
              posattr="decl_pos"):
    vs = [v for v in probe.vars() if v.name in ob["vars"] and in_bss_predicted(v, probe.lang) == ".bss"]
    un = [v for v in vs if v.init is None]
    zr = sorted([v for v in vs if v.init == "zero"], key=lambda v: v.pos)
    kf = keyf_factory(ob, keymode)
    hf = HASHES[hashname]
    if zero == "tail_definition":
        return hashed_order(un, kf, hf, tie, posattr) + [v.name for v in zr]
    if zero == "tail_declaration":
        return hashed_order(un, kf, hf, tie, posattr) + [v.name for v in sorted(zr, key=lambda v: v.decl_pos)]
    if zero == "tail_reverse":
        return hashed_order(un, kf, hf, tie, posattr) + [v.name for v in reversed(zr)]
    if zero == "hashed":
        return hashed_order(un + zr, kf, hf, tie, posattr)
    if zero == "head_definition":
        return [v.name for v in zr] + hashed_order(un, kf, hf, tie, posattr)
    raise ValueError(zero)


def bss_checks(probe, ob, controls):
    obs, nsec = section_order(probe, ob, ".bss")
    rule = bss_model(probe, ob)
    res = [compare("rule", obs, rule, True)]
    for c in controls:
        pred = bss_model(probe, ob, **c[1])
        if pred == rule:  # not discriminating on this probe (e.g. raw symbol == internal name): skip
            res.append({"model": c[0], "role": "control-skipped", "matches": True})
        else:
            res.append(compare(c[0], obs, pred, False))
    pert = perturb(obs)
    if pert is not None:
        res.append(compare("checker:perturbed_observation", pert, bss_model(probe, ob), False))
    return res, obs, nsec


HASH_CONTROLS = [(h, {"hashname": h}) for h in HASHES if h != "vc_fold_0x3FF"]
TIE_CONTROL = [("tie_forward_definition", {"tie": "forward"})]


def place(ty, end, model):
    """Offset at which a variable of type ty is placed after the running end offset, under a model.
    'vc6_c2_12' (VC6 C2 12.00, i.e. without the Processor Pack): scalars natural, arrays >= 4, structs
    natural; a struct of size <= 8 that would straddle a pow2ceil(size) block is moved by half a block.
    Every other model is a pure alignment model (align_of)."""
    if model == "vc6_c2_12":
        _b, _a, size, nat, kind, _f = TYPES[ty]
        al = max(nat, 4) if kind == "array" else nat
        o = (end + al - 1) // al * al
        if kind == "struct" and size <= 8:
            blk = nextpow2(size)
            if o % blk + size > blk:
                o += blk // 2
        return o
    a = align_of(ty, model)
    return (end + a - 1) // a * a


def check_alignment(probe, ob, secname, model):
    """Simulate placement from offset 0 in the observed order; returns (all offsets equal, mismatches, n)."""
    rows = sorted((s["offset"], n) for n, s in ob["vars"].items() if s["section"] == secname)
    vmap = {v.name: v for v in probe.vars()}
    cur = 0
    bad = []
    for off, n in rows:
        v = vmap[n]
        pred = place(v.ty, cur, model)
        if pred != off:
            bad.append({"var": n, "type": v.ty, "observed": off, "predicted": pred})
        cur = off + v.size
    return not bad, bad[:5], len(rows)


def nextpow2(n):
    p = 1
    while p < n:
        p *= 2
    return p


def align_of(ty, model):
    """Alignment models. 'vc' is the rule: max(natural alignment, min(4, next power of two >= size))."""
    _b, _a, size, nat, kind, _f = TYPES[ty]
    if model == "vc":
        return max(nat, min(4, nextpow2(size)))
    if model == "natural":            # control: plain C natural alignment
        return nat
    if model == "all4":               # control: everything at least 4-aligned
        return max(nat, 4)
    if model == "size_pow2_cap8":     # control: next power of two of the size, capped at 8
        return max(nat, min(8, nextpow2(size)))
    if model == "arrays4":            # control: scalars natural, every array/struct at least 4-aligned
        return nat if kind == "scalar" else max(nat, 4)
    if model == "vc42":               # alternative (VC4.2): 4 if size <= 4 else 8
        return 4 if size <= 4 else 8
    raise ValueError(model)


ALIGN_CONTROLS = ["natural", "all4", "size_pow2_cap8", "arrays4"]
ALIGN_ALTERNATIVES = ["vc6_c2_12", "vc42"]


# ---------------------------------------------------------------------------------------------------------
# Rule evaluation
# ---------------------------------------------------------------------------------------------------------

def nondecreasing(names, keyf, hashf):
    b = [hashf(keyf(n)) for n in names]
    return all(b[i] <= b[i + 1] for i in range(len(b) - 1))


def sub(probe, results, **extra):
    d = {"probe": probe, "results": results}
    d.update(extra)
    return d


def aggregate(subtests, note=""):
    """Rule models must match in every sub-test; each control must be rejected in at least one sub-test."""
    if not subtests:
        return {"verdict": "NA", "note": note or "no compiled probe", "subtests": []}
    rule_ok = all(r["matches"] for s in subtests for r in s["results"] if r["role"] == "rule")
    ctl = {}
    for s in subtests:
        for r in s["results"]:
            if r["role"] == "control":
                ctl.setdefault(r["model"], []).append(r["matches"])
    not_rejected = sorted(m for m, v in ctl.items() if all(v))
    verdict = "FAIL" if not rule_ok else ("INCONCLUSIVE" if not_rejected else "PASS")
    failing = [{"probe": s["probe"], **{k: v for k, v in r.items() if k not in ("role",)}}
               for s in subtests for r in s["results"] if r["role"] == "rule" and not r["matches"]]
    alt = {}
    for s_ in subtests:
        for r in s_["results"]:
            if r["role"] == "alternative":
                alt.setdefault(r["model"], []).append(r["matches"])
    alt = {m: f"{sum(v)}/{len(v)} sub-tests" for m, v in sorted(alt.items())}
    return {"verdict": verdict, "note": note, "alternatives": alt, "controls": {m: ("rejected" if not all(v) else "NOT REJECTED")
                                                          for m, v in sorted(ctl.items())},
            "controls_not_rejected": not_rejected, "rule_failures": failing[:10],
            "subtests": [{"probe": s["probe"], **{k: v for k, v in s.items() if k not in ("probe", "results")},
                          "results": s["results"]} for s in subtests]}


def ev_R1(P, O):
    subs = []
    for name in sorted(P):
        if not name.startswith("r1_") or O.get(name) is None:
            continue
        p, ob = P[name], O[name]
        obs, nsec = section_order(p, ob, ".bss")
        un = {v.name for v in p.vars() if v.init is None and in_bss_predicted(v, p.lang) == ".bss"}
        obs_h = [n for n in obs if n in un]
        res = [{"model": "rule:ascending vc_fold_0x3FF(plain name)", "role": "rule",
                "matches": nondecreasing(obs_h, lambda n: n, HASHES["vc_fold_0x3FF"]) and set(obs_h) == un}]
        for h in HASHES:
            if h != "vc_fold_0x3FF":
                res.append({"model": f"ascending {h}(plain name)", "role": "control",
                            "matches": nondecreasing(obs_h, lambda n: n, HASHES[h])})
        symf = lambda n: ob["vars"][n]["sym"]  # noqa: E731
        res.append({"model": "ascending vc_fold_0x3FF(emitted symbol)", "role": "control",
                    "matches": nondecreasing(obs_h, symf, HASHES["vc_fold_0x3FF"])})
        vm = {v.name: v for v in p.vars()}
        res.append({"model": "definition order", "role": "control", "matches": obs_h == sorted(obs_h, key=lambda n: vm[n].pos)})
        res.append({"model": "alphabetical", "role": "control", "matches": obs_h == sorted(obs_h)})
        b = [bucket(n) for n in obs_h]
        k = next((i for i in range(len(b) - 1) if b[i] != b[i + 1]), None)
        if k is not None:
            pert = list(obs_h)
            pert[k], pert[k + 1] = pert[k + 1], pert[k]
            res.append({"model": "checker:perturbed_observation", "role": "control",
                        "matches": nondecreasing(pert, lambda n: n, HASHES["vc_fold_0x3FF"])})
        subs.append(sub(name, res, variables=len(obs_h), bss_sections=nsec,
                        missing=sorted(un - set(obs_h))[:5]))
    return aggregate(subs, "uninitialised file-scope variables: bucket sequence ascending")


def tie_groups(p, ob, names):
    g = {}
    for n in names:
        g.setdefault(bucket(n), []).append(n)
    return {b: l for b, l in g.items() if len(l) > 1}


def ev_R2(P, O):
    subs = []
    for name in sorted(P):
        if not (name.startswith("r2_") or name == "r1_cpp_dense") or O.get(name) is None:
            continue
        p, ob = P[name], O[name]
        res, obs, nsec = bss_checks(p, ob, TIE_CONTROL + ([("tie_reverse_definition (not first declaration)",
                                                              {"posattr": "pos"})] if "extern" in name else []))
        # checker control: swap two members of one tie group
        groups = tie_groups(p, ob, obs)
        if groups:
            l = next(iter(groups.values()))
            pert = list(obs)
            i, j = pert.index(l[0]), pert.index(l[1])
            pert[i], pert[j] = pert[j], pert[i]
            res.append(compare("checker:swapped_tie_members", pert, bss_model(p, ob), False))
        subs.append(sub(name, res, tie_groups=len(groups), tied_variables=sum(len(l) for l in groups.values())))
    return aggregate(subs, "ties inside one bucket: reverse order of first declaration (symbol insertion)")


def ev_R3(P, O, lang):
    subs = []
    sample = None
    for name in sorted(P):
        if not name.startswith(f"r3_{lang}_") or name.endswith("_tmpl") or O.get(name) is None:
            continue
        p, ob = P[name], O[name]
        ctl = [("key plain name for local statics", {"keymode": "plain"}),
               ("key decorated symbol for every variable", {"keymode": "symbol"}),
               ("key raw emitted symbol for local statics (with '_' / '$S')", {"keymode": "rule_raw"})] + TIE_CONTROL
        res, obs, nsec = bss_checks(p, ob, ctl)
        locs = [v for v in p.vars() if v.scope == "local" and v.name in ob["vars"]]
        if locs and sample is None:
            sample = [ob["vars"][locs[0].name]["sym"], "key:", norm(ob["vars"][locs[0].name]["sym"])]
        subs.append(sub(name, res, local_statics=len(locs),
                        missing_local_statics=[v.name for v in p.vars() if v.scope == "local" and v.name not in ob["vars"]][:5]))
    a = aggregate(subs, f"{'C++' if lang == 'cpp' else 'C'} function-local statics hashed on the full emitted (decorated) symbol")
    a["sample_local_static_symbol"] = sample
    return a


def ev_R4(P, O):
    subs = []
    for name in sorted(P):
        if not (name.startswith(("r4_", "r6_", "x1_"))) or O.get(name) is None:
            continue
        p, ob = P[name], O[name]
        ctl = [("zero-initialised tail in first-declaration order", {"zero": "tail_declaration"}),
               ("zero-initialised hashed with the uninitialised", {"zero": "hashed"}),
               ("zero-initialised tail in reverse definition order", {"zero": "tail_reverse"}),
               ("zero-initialised before the hashed part", {"zero": "head_definition"})]
        res, obs, nsec = bss_checks(p, ob, ctl)
        zero = [v for v in p.vars() if v.init == "zero" and not v.const]
        wrong = {v.name: ob["vars"][v.name]["section"] for v in zero if v.name in ob["vars"] and ob["vars"][v.name]["section"] != ".bss"}
        res.append({"model": "rule:every non-const zero-initialised variable in .bss", "role": "rule", "matches": not wrong})
        dobs, _ = section_order(p, ob, ".data")
        dpred = [v.name for v in sorted((v for v in p.vars() if v.init in ("zero", "value") and not v.const
                                         and v.name in ob["vars"]), key=lambda v: v.pos)]
        bobs, _ = section_order(p, ob, ".bss")
        bpred = hashed_order([v for v in p.vars() if v.init is None and v.name in ob["vars"]
                              and in_bss_predicted(v, p.lang) == ".bss"], keyf_factory(ob, "rule"), HASHES["vc_fold_0x3FF"])
        res.append({"model": "zero-initialised in .data with the initialised, definition order (VC4.2-style)",
                    "role": "alternative", "matches": dobs == dpred and bobs == bpred})
        consts = [v for v in p.vars() if v.const and v.name in ob["vars"]]
        csec = {}
        for v in consts:
            csec.setdefault(ob["vars"][v.name]["section"], []).append((ob["vars"][v.name]["offset"], v.pos))
        const_info = {s: {"count": len(l), "definition_order": [q for _, q in sorted(l)] == sorted(q for _, q in l)} for s, l in csec.items()}
        kinds = sorted({(v.ty, v.scope) for v in zero})
        subs.append(sub(name, res, zero_initialised=len(zero), zero_not_in_bss=wrong, const_zero=const_info,
                        zero_kinds=len(kinds)))
    return aggregate(subs, "explicitly zero-initialised: .bss after all hashed variables, in definition order")


def data_order_checks(p, ob):
    obs, nsec = section_order(p, ob, ".data")
    vs = [v for v in p.vars() if v.init == "value" and not v.const and v.name in ob["vars"]]
    others = [n for n in obs if n not in {v.name for v in vs}]  # e.g. VC4.2 puts '= 0' here too (R4)
    obs = [n for n in obs if n not in others]
    vs_in = [v for v in vs if ob["vars"][v.name]["section"] == ".data"]
    pred = [v.name for v in sorted(vs, key=lambda v: v.pos)]
    kf = keyf_factory(ob, "rule")
    res = [compare("rule", obs, pred, True),
           compare("hash order (vc_fold_0x3FF)", obs, hashed_order(vs_in, kf, HASHES["vc_fold_0x3FF"]), False),
           compare("reverse definition order", obs, pred[::-1], False),
           *([compare("first-declaration order", obs, [v.name for v in sorted(vs, key=lambda v: v.decl_pos)], False)]
             if [v.name for v in sorted(vs, key=lambda v: v.decl_pos)] != pred else []),
           compare("alphabetical", obs, sorted(pred), False)]
    pert = perturb(obs)
    if pert:
        res.append(compare("checker:perturbed_observation", pert, pred, False))
    return res, len(vs), nsec


def ev_R5(P, O):
    subs = []
    for name in sorted(P):
        if not name.startswith(("r4_", "r5_", "r6_")) or O.get(name) is None:
            continue
        res, n, nsec = data_order_checks(P[name], O[name])
        if n < 2:
            continue
        subs.append(sub(name, res, initialised=n, data_sections=nsec))
    return aggregate(subs, "initialised (non-zero) data: .data in definition order")


def ev_R6(P, O):
    subs = []
    counts = {m: [0, 0, []] for m in ["vc"] + ALIGN_CONTROLS + ALIGN_ALTERNATIVES}
    for name in sorted(P):
        if not name.startswith(("r1_c_", "r1_cpp_0", "r1_cpp_1", "r1_cpp_2", "r1_cpp_3", "r4_", "r5_", "r6_", "x1_")) or O.get(name) is None:
            continue
        p, ob = P[name], O[name]
        for sec in (".bss", ".data"):
            ok, bad, n = check_alignment(p, ob, sec, "vc")
            if n < 2:
                continue
            res = [{"model": "rule:vc max(natural,min(4,pow2ceil(size)))", "role": "rule", "matches": ok,
                    **({"mismatch": bad} if bad else {})}]
            for m in counts:
                okm, badm, _ = check_alignment(p, ob, sec, m)
                c = counts[m]
                c[0] += n
                full = [x for x in check_alignment_all(p, ob, sec, m)]
                c[1] += len(full)
                c[2] += [dict(x, probe=f"{name}:{sec}") for x in full][:3 - len(c[2])] if len(c[2]) < 3 else []
                if m != "vc":
                    res.append({"model": f"align {m}", "role": "alternative" if m in ALIGN_ALTERNATIVES else "control",
                                "matches": okm})
            subs.append(sub(f"{name}:{sec}", res, variables=n))
    a = aggregate(subs, "offsets = running offset aligned to max(natural, min(4, next pow2 >= size)) (VC6 C2 13.00 / PP)")
    a["placements_mismatched_per_model"] = {m: f"{c[1]}/{c[0]}" for m, c in counts.items()}
    a["examples_per_model"] = {m: c[2] for m, c in counts.items() if c[1] and m in ["vc"] + ALIGN_ALTERNATIVES}
    best = min(counts, key=lambda m: counts[m][1]) if subs else None
    a["best_model"] = best and {"model": best, "mismatched": f"{counts[best][1]}/{counts[best][0]}"}
    return a


def check_alignment_all(probe, ob, secname, model):
    rows = sorted((s["offset"], n) for n, s in ob["vars"].items() if s["section"] == secname)
    vmap = {v.name: v for v in probe.vars()}
    cur, prev, bad = 0, None, []
    for off, n in rows:
        v = vmap[n]
        pred = place(v.ty, cur, model)
        if pred != off:
            bad.append({"var": n, "type": v.ty, "after": prev, "end_of_previous": cur, "observed": off, "predicted": pred})
        cur, prev = off + v.size, v.ty
    return bad


def ev_R7(P, O):
    subs = []
    for name in ("r7_c", "r7_cpp"):
        if O.get(name) is None:
            continue
        p, ob = P[name], O[name]
        vs = [v for v in p.vars() if v.name in ob["vars"]]
        got = {v.name: ob["vars"][v.name]["section"] for v in vs}
        pred = {v.name: in_bss_predicted(v, p.lang) for v in vs}
        size_ok = all(ob["vars"][v.name].get("size") == v.size for v in vs if got[v.name] == "COMMON")
        flip = {v.name: (".bss" if pred[v.name] == "COMMON" else "COMMON" if (v.scope == "file" and not v.static) else pred[v.name]) for v in vs}
        res = [{"model": "rule:C tentative -> COMMON(size), C++ / static -> .bss", "role": "rule",
                "matches": got == pred and size_ok and len(vs) == len(p.vars())},
               {"model": "other language's behaviour", "role": "control", "matches": got == flip}]
        subs.append(sub(name, res, sections=got if got != pred else "as predicted"))
    return aggregate(subs, "C tentative definitions are COMMON symbols (linker-allocated); C++ definitions are .bss")


R8_MODELS = {f"fold_mask_{(1 << k) - 1:#x}": (lambda k: lambda s: fold32(s) & ((1 << k) - 1))(k) for k in range(4, 17)}
R8_MODELS.update({"fold_full32": fold32, "no_fold_0x3FF": HASHES["no_fold_0x3FF"],
                  "fold_mod1021": lambda s: fold32(s) % 1021, "fold_mod1009": lambda s: fold32(s) % 1009,
                  "fold_mod2039": lambda s: fold32(s) % 2039, "fold_mod509": lambda s: fold32(s) % 509,
                  "h31_0x3FF": HASHES["h31_0x3FF"], "elf_0x3FF": HASHES["elf_0x3FF"]})


def ev_R8(P, O):
    subs = []
    matching = []
    if O.get("r8_cpp") is not None:
        p, ob = P["r8_cpp"], O["r8_cpp"]
        obs, nsec = section_order(p, ob, ".bss")
        un = [v for v in p.vars() if v.name in ob["vars"]]
        kf = keyf_factory(ob, "plain")
        res = []
        for m, f in R8_MODELS.items():
            pred = hashed_order(un, kf, f)
            ok = pred == obs
            res.append(compare(m, obs, pred, m == "fold_mask_0x3ff"))
            if ok:
                matching.append(m)
        subs.append(sub("r8_cpp", res, bit10_pairs=(len(p.vars()) - 120) // 2, random_names=120))
    a = aggregate(subs, "table size: only fold & 0x3FF (1024 buckets) reproduces bit-10-only pairs")
    a["matching_models"] = matching
    return a


def ev_X2(P, O):
    subs = []
    for name in sorted(P):
        if not name.startswith("x2_") or O.get(name) is None:
            continue
        p, ob = P[name], O[name]
        obs, nsec = section_order(p, ob, ".bss")
        res = [compare("rule", obs, scoped_order(p, ob), True)]
        for m, kw in [("namespace members in the global table (plain key)", {"ns_mask": 0x3FF, "ns_key": "none"}),
                      ("namespace table 0x3FF", {"ns_mask": 0x3FF}), ("namespace table 0x7F", {"ns_mask": 0x7F}),
                      ("namespace table 0x1FF", {"ns_mask": 0x1FF}),
                      ("class statics keyed by plain name", {"class_key": "plain"}),
                      ("namespace members keyed by symbol", {"member_key": "symbol"}),
                      ("tie forward", {"tie": "forward"})]:
            if kw.get("ns_key") == "none":
                pred = hashed_order([v for v in p.vars() if v.name in ob["vars"]],
                                    lambda v: norm(ob["vars"][v.name]["sym"]) if getattr(v, "cls", None) else v.name,
                                    HASHES["vc_fold_0x3FF"])
            else:
                pred = scoped_order(p, ob, **kw)
            res.append(compare(m, obs, pred, False))
        pert = perturb(obs)
        if pert:
            res.append(compare("checker:perturbed_observation", pert, scoped_order(p, ob), False))
        subs.append(sub(name, res, missing=[v.name for v in p.vars() if v.name not in ob["vars"]][:5],
                        class_symbols=[ob["vars"][n]["sym"] for n in p.x2["class"][:2] if n in ob["vars"]],
                        ns_symbols=[ob["vars"][n]["sym"] for n in p.x2["ns"][:2] if n in ob["vars"]]))
    return aggregate(subs, "exploratory: class statics hash on the decorated symbol (global table); a namespace is one "
                           "global-table entry keyed by its name, members follow ordered by fold & 0xFF")


def ev_X1(P, O):
    """Aggregates = {0}, double = 0.0 and const = 0: placement report (rule: same as R4; const -> report)."""
    out = {}
    for name in ("x1_c_agg", "x1_cpp_agg"):
        if O.get(name) is None:
            continue
        p, ob = P[name], O[name]
        res, obs, nsec = bss_checks(p, ob, [("zero-initialised hashed", {"zero": "hashed"})])
        consts = [v for v in p.vars() if v.const]
        csec = {v.name: (ob["vars"][v.name]["section"] if v.name in ob["vars"] else "not emitted") for v in consts}
        agg = {v.ty: ob["vars"][v.name]["section"] for v in p.vars() if v.init == "zero" and not v.const and v.name in ob["vars"]}
        out[name] = {"bss_model": verdict(res), "zero_types_section": agg,
                     "const_zero_sections": sorted(set(csec.values()))}
    return out


def infer_alignment(P, O):
    """Per type and section: alignments in {1,2,4,8,16} consistent with every observed placement
    (offset % a == 0 and align_up(previous end, a) == offset)."""
    cand = {}
    for name, ob in O.items():
        if ob is None or name.startswith(("x2_", "r1_cpp_dense", "r8_", "r2_", "r3_")):
            continue
        p = P[name]
        vm = {v.name: v for v in p.vars()}
        for sec in (".bss", ".data", ".rdata"):
            rows = sorted((s["offset"], n) for n, s in ob["vars"].items() if s["section"] == sec)
            end = 0
            for off, n in rows:
                v = vm[n]
                ok = {a for a in (1, 2, 4, 8, 16) if off % a == 0 and (end + a - 1) // a * a == off}
                key = f"{sec} {v.ty}"
                cand[key] = cand.get(key, {1, 2, 4, 8, 16}) & ok
                end = off + v.size
    return {k: sorted(v) for k, v in sorted(cand.items())}


def evaluate(P, O):
    r = {"R1": ev_R1(P, O), "R2": ev_R2(P, O), "R3": ev_R3(P, O, "cpp"), "R3c": ev_R3(P, O, "c"),
         "R4": ev_R4(P, O), "R5": ev_R5(P, O), "R6": ev_R6(P, O), "R7": ev_R7(P, O), "R8": ev_R8(P, O),
         "X2": ev_X2(P, O)}
    r["X1"] = ev_X1(P, O)
    r["X3_alignment_table"] = infer_alignment(P, O)
    return r


# ---------------------------------------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------------------------------------

def layout_signature(p, ob):
    rows = sorted([(s["section"], s["secidx"], s["offset"] if s["offset"] is not None else -1, n)
                   for n, s in ob["vars"].items()])
    return hashlib.sha1(json.dumps(rows).encode()).hexdigest(), rows


def write_sources(P, d):
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for p in P:
        f = d / f"{p.name}.{p.lang}"
        f.write_text(p.source(), newline="\n")
        out.append(f.resolve())
    return out


def run_toolchain(tc, flagsets, out):
    res = {"toolchain": tc["name"], "inventory": toolchain_inventory(tc), "note": tc.get("note", ""), "runs": {}}
    probes = make_probes()
    srcdir = out / "sources"
    for fl in flagsets:
        tag = re.sub(r"[^A-Za-z0-9]+", "_", fl).strip("_") or "default"
        wd = (out / "work" / tc["name"] / tag).resolve()
        if wd.exists():
            shutil.rmtree(wd)
        P = {p.name: p for p in probes}
        files = write_sources(probes, srcdir)
        comp = compile_batch(tc, fl, files, wd)
        O, errs = {}, {}
        for name, (obj, log) in comp.items():
            if obj is None:
                O[name] = None
                errs[name] = log
            else:
                try:
                    O[name] = observe(P[name], obj)
                except Exception as ex:  # malformed object
                    O[name], errs[name] = None, f"parse error: {ex}"
        # phase 2: decorated-key collisions need the compiler's own decoration (template probe)
        tmpl = {}
        for lang in ("cpp",):
            ob = O.get(f"r3_{lang}_tmpl")
            if ob and "QZQtmpl" in ob["vars"]:
                tmpl[lang] = norm(ob["vars"]["QZQtmpl"]["sym"])
        P2 = make_phase2(tmpl)
        if P2:
            files2 = write_sources(P2, out / "sources" / tc["name"])
            comp2 = compile_batch(tc, fl, files2, wd)
            for p in P2:
                P[p.name] = p
                obj, log = comp2[p.name]
                if obj is None:
                    O[p.name], errs[p.name] = None, log
                else:
                    O[p.name] = observe(p, obj)
        rules = evaluate(P, O) if any(O.values()) else {}
        sigs = {}
        layouts = {}
        for name, ob in O.items():
            if ob is not None:
                sigs[name], rows = layout_signature(P[name], ob)
                layouts[name] = rows if len(rows) <= 200 else rows[:50] + [["...", len(rows)]]
        res["runs"][fl] = {"compiled": sum(1 for v in O.values() if v is not None), "probes": len(O),
                           "compile_errors": errs, "rules": rules, "signatures": sigs, "layouts": layouts}
    # R9: identical layouts across flag sets?
    runs = [r for r in res["runs"].values() if r["signatures"]]
    if len(runs) >= 2:
        names = set.intersection(*[set(r["signatures"]) for r in runs])
        diff = sorted(n for n in names if len({r["signatures"][n] for r in runs}) > 1)
        verd = {fl: {k: v["verdict"] for k, v in r["rules"].items() if isinstance(v, dict) and "verdict" in v}
                for fl, r in res["runs"].items() if r["signatures"]}
        same_verdicts = len({json.dumps(v, sort_keys=True) for v in verd.values()}) == 1
        res["R9"] = {"verdict": "PASS" if not diff else "FAIL", "probes_compared": len(names),
                     "flagsets": [fl for fl, r in res["runs"].items() if r["signatures"]],
                     "probes_with_different_layout": diff, "rule_verdicts_identical": same_verdicts,
                     "note": "rule (R9): layouts of every probe identical across flag sets"}
    else:
        res["R9"] = {"verdict": "NA", "note": "fewer than two flag sets compiled"}
    return res


def cmd_run(a):
    tcs = load_toolchains(a.toolchains)
    out = Path(a.out).resolve()
    (out / "results").mkdir(parents=True, exist_ok=True)
    flagsets = a.flags or DEFAULT_FLAGSETS
    for fl in flagsets:
        bad = [t for t in fl.split() if not t.startswith(("/", "-"))]
        if bad:  # e.g. MSYS bash rewrote "/O2" into a path; use MSYS_NO_PATHCONV=1 or "-O2"
            raise SystemExit(f"flag set {fl!r}: tokens {bad} are not options")
    for tc in tcs:
        if a.only and tc["name"] not in a.only:
            continue
        if not a.only and tc.get("skip"):
            continue
        print(f"== {tc['name']}", flush=True)
        r = run_toolchain(tc, flagsets, out)
        (out / "results" / f"{tc['name']}.json").write_text(json.dumps(r, indent=1))
        for fl, run in r["runs"].items():
            line = " ".join(f"{k}={v['verdict']}" for k, v in run["rules"].items() if isinstance(v, dict) and "verdict" in v)
            print(f"   {fl:12} compiled {run['compiled']}/{run['probes']}  {line}")
            if run["compile_errors"]:
                k, v = next(iter(run["compile_errors"].items()))
                print(f"      e.g. {k}: {v[:300]}")
        print(f"   R9 {r['R9']['verdict']} {r['R9'].get('probes_with_different_layout', '')}")


def cell(rr):
    v = rr.get("verdict", "NA")
    if v == "FAIL":
        alts = [m for m, x in rr.get("alternatives", {}).items() if x.split("/")[0] == x.split("/")[1].split()[0]]
        if rr.get("best_model") and rr["best_model"]["model"] != "vc":
            v += f" (best: {rr['best_model']['model']} {rr['best_model']['mismatched']})"
        elif alts:
            v += f" (alt holds: {alts[0]})"
    return v


RULE_ORDER = ["R1", "R2", "R3", "R3c", "R4", "R5", "R6", "R7", "R8", "R9", "X2"]


def cmd_matrix(a):
    out = Path(a.out).resolve()
    rows = []
    for f in sorted((out / "results").glob("*.json")):
        r = json.loads(f.read_text())
        files = r["inventory"]["files"]
        ver = "; ".join(f"{k} {v.get('FileVersion') or v.get('fixed_file_version') or 'PE ' + v.get('pe_timestamp_utc', '?')[:10]}"
                        for k, v in files.items()
                        if not v.get("missing") and k.upper() not in ("MSPDB41.DLL", "MSPDB50.DLL", "MSPDB60.DLL", "MSVCRT40.DLL"))
        cells = []
        for rule in RULE_ORDER:
            if rule == "R9":
                cells.append(r["R9"]["verdict"])
                continue
            vs = {fl: cell(run["rules"].get(rule, {})) for fl, run in r["runs"].items()}
            u = set(vs.values())
            cells.append(u.pop() if len(u) == 1 else ", ".join(f"{v}({fl})" for fl, v in vs.items()))
        rows.append((r["toolchain"], ver, cells))
    print("| toolchain | versions | " + " | ".join(RULE_ORDER) + " |")
    print("|---|---|" + "---|" * len(RULE_ORDER))
    for n, ver, cells in rows:
        print(f"| {n} | {ver} | " + " | ".join(cells) + " |")


def cmd_versions(a):
    tcs = load_toolchains(a.toolchains)
    inv = [toolchain_inventory(tc) for tc in tcs if not a.only or tc["name"] in a.only]
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "toolchain_inventory.json").write_text(json.dumps(inv, indent=1))
    for t in inv:
        print(t["name"])
        for k, v in t["files"].items():
            if v.get("missing"):
                print(f"   {k:12} MISSING")
            else:
                print(f"   {k:12} {v.get('FileVersion', '-'):28} fixed {v.get('fixed_file_version', '-'):16} "
                      f"{v.get('pe_timestamp_utc', '')}  {v['sha256'][:16]}")


def cmd_selftest(a):
    ok = True
    # worked example of the hash, step by step
    name = "g_hWnd"
    h = 0
    print(f"bucket({name!r}):")
    for ch in name.encode():
        nh = ((h >> 4) + 4 * h + ch) & 0xFFFFFFFF
        print(f"   c={chr(ch)!r} ({ch:#04x}): h = ({h:#x} >> 4) + 4*{h:#x} + {ch:#x} = {nh:#010x}")
        h = nh
    f = (h ^ (h >> 16)) & 0xFFFFFFFF
    print(f"   fold = h ^ (h >> 16) = {f:#010x}; bucket = fold & 0x3FF = {f & 0x3FF}")
    for n, want in (("g_hWnd", 187), ("g_hInst", 79)):
        got = bucket(n)
        print(f"   check bucket({n}) = {got} (expected {want}) {'ok' if got == want else 'MISMATCH'}")
        ok &= got == want
    # checker controls: a perturbed observation must be rejected by every comparison helper
    obs = ["a", "b", "c"]
    ok &= compare("x", perturb(obs), obs, True)["matches"] is False
    ok &= verdict([{"role": "rule", "matches": True}, {"role": "control", "matches": True}]) == "INCONCLUSIVE"
    ok &= verdict([{"role": "rule", "matches": True}, {"role": "control", "matches": False}]) == "PASS"
    ok &= verdict([{"role": "rule", "matches": False}]) == "FAIL"
    # generated probes are deterministic
    s1 = hashlib.sha1("".join(p.source() for p in make_probes()).encode()).hexdigest()
    s2 = hashlib.sha1("".join(p.source() for p in make_probes()).encode()).hexdigest()
    print(f"probe set sha1 {s1} deterministic={s1 == s2}")
    ok &= s1 == s2
    # every engineered R8 pair really differs only in bit 10 within the low 16 bits
    p8 = [p for p in make_probes() if p.name == "r8_cpp"][0]
    vs = p8.vars()
    pairs = [(vs[i].name, vs[i + 1].name) for i in range(0, 16, 2)]
    pair_ok = all((fold32(x) ^ fold32(y)) & 0xFFFF == 0x400 for x, y in pairs)
    print(f"R8 bit-10 pairs: {len(pairs)} ok={pair_ok}")
    ok &= pair_ok
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["run", "matrix", "versions", "selftest"])
    ap.add_argument("--toolchains", default=str(HERE / "msvc_layout_toolchains.json"))
    ap.add_argument("--only", action="append")
    ap.add_argument("--flags", action="append")
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "msvc_layout"))
    a = ap.parse_args(argv)
    return {"run": cmd_run, "matrix": cmd_matrix, "versions": cmd_versions, "selftest": cmd_selftest}[a.command](a) or 0


if __name__ == "__main__":
    sys.exit(main())
