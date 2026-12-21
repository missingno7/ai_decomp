"""In which order do Borland's 16-bit C compilers place uninitialised globals? Synthetic names, no game files.

  python tools/probes/borland.py bss [--tools C:\\tools] [--runner C:\\tools\\nmlgcdos\\msdos.exe] [--seeds 8]

Each release compiles modules of about 60 random names as C and as C++, and every model is held against the object.
A release passes when its own model predicts all modules and all other models fail on all of them.
"""
import argparse
import os
import random
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RELEASES = {
    "tc20": ("turboc-2.00-full", "TCC.EXE"), "tcpp10": ("borland-turbo-c++-1.00", "TCC.EXE"),
    "bc20": ("borland-c++-2.0/files/BIN", "BCC.EXE"), "bc30": ("borland-c++-3.0/files/BIN", "BCC.EXE"),
    "tc30": ("turbo-c++-3.0/files/BIN", "TCC.EXE"), "bc31": ("borland-c++-3.1/files/BIN", "BCC.EXE"),
}
# release, language -> (model, segment)
EXPECTED = {
    ("tc20", "C"): ("hash-tc20", "_BSS"), ("tcpp10", "C"): ("hash-tcpp10", "_BSS"), ("tcpp10", "CPP"): ("declared", "_BSS"),
    ("bc20", "C"): ("hash-bc20", "_BSS"), ("bc20", "CPP"): ("declared", "_BSS"),
    ("bc30", "C"): ("reversed", "_BSS"), ("bc30", "CPP"): ("declared", "_DATA"),
    ("tc30", "C"): ("reversed", "_BSS"), ("tc30", "CPP"): ("declared", "_DATA"),
    ("bc31", "C"): ("reversed", "_BSS"), ("bc31", "CPP"): ("declared", "_BSS"),
}
LETTERS = "abcdefghijklmnopqrstuvwxyz_ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def two_ends(name, extra):
    """TC++ 1.00 and BC++ 2.0: first two characters, last but one, length. BC++ 2.0 counts the closing NUL."""
    if len(name) == 1:
        return ord(name)
    return (ord(name[0]) + 256 * ord(name[1]) + 8 * ord(name[-2]) + 64 * (len(name) + extra)) % 1024


MODELS = {
    "declared": lambda names: list(names),
    "reversed": lambda names: names[::-1],
    "hash-tc20": lambda names: sorted(names, key=lambda n: (ord(n[0]) + 4 * ord(n[-1]) + 32 * len(n)) % 1024),
    "hash-tcpp10": lambda names: sorted(names, key=lambda n: two_ends(n, 0)),
    "hash-bc20": lambda names: sorted(names, key=lambda n: two_ends(n, 1)),
}


def random_names(seed, count=60):
    rng, names = random.Random(seed), set()
    while len(names) < count:
        names.add("".join(rng.choice(LETTERS) for _ in range(rng.choice((1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 24, 28)))))
    names = sorted(names - {"_", "do", "if", "asm", "far", "for", "int", "new", "try"})
    rng.shuffle(names)
    return names


def publics(data):
    """name -> (segment name, offset) of an OMF object."""
    found, segments, lnames, at = {}, [""], [""], 0
    while at < len(data):
        kind, length = data[at], struct.unpack_from("<H", data, at + 1)[0]
        body, at = data[at + 3:at + 2 + length], at + 3 + length
        if kind == 0x96:
            i = 0
            while i < len(body):
                lnames.append(body[i + 1:i + 1 + body[i]].decode("latin1"))
                i += 1 + body[i]
        elif kind == 0x98:
            segments.append(lnames[body[3]])
        elif kind == 0x90 and body[1]:
            i = 2
            while i < len(body):
                name = body[i + 1:i + 1 + body[i]].decode("latin1")
                i += 1 + body[i]
                found[name] = segments[body[1]], struct.unpack_from("<H", body, i)[0]
                i += 3
    return found


def placed(tools, runner, release, language, names):
    """(names in address order, segment) as the compiler placed them."""
    folder, exe = RELEASES[release]
    compiler = next(p for p in sorted((Path(tools) / folder).rglob("*")) if p.name.upper() == exe)
    # The 3.x compilers do not find their DPMI files from a directory of more than 66 characters.
    with tempfile.TemporaryDirectory(prefix="bh", dir=os.environ.get("BORLAND_WORK")) as work:
        for part in compiler.parent.iterdir():
            if part.name.upper() == exe or part.name.upper().startswith("DPMI"):
                (Path(work) / part.name).write_bytes(part.read_bytes())
        source = "".join(f"int {n};\r\n" for n in names) + "void zzmain(void){}\r\n"
        (Path(work) / f"P.{language}").write_bytes(source.encode())
        run = subprocess.run([runner, exe, "-c", "-ms", f"P.{language}"], cwd=work, capture_output=True, timeout=60,
                             env={**os.environ, "PATH": ".", "TEMP": ".", "TMP": "."})
        obj = Path(work) / "P.OBJ"
        if not obj.exists():
            raise SystemExit(f"{release} {language}: no object in {work}\n{run.stdout[-400:].decode('cp437')}")
        found = {n[1:]: where for n, where in publics(obj.read_bytes()).items() if n[1:] in names}
    if len(found) != len(names) or len({s for s, _ in found.values()}) != 1:
        raise SystemExit(f"{release} {language}: {len(found)} of {len(names)} names, in {({s for s, _ in found.values()})}")
    return sorted(found, key=lambda n: found[n][1]), next(iter(found.values()))[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["bss"])
    ap.add_argument("--tools", default=r"C:\tools")
    ap.add_argument("--runner", default=r"C:\tools\nmlgcdos\msdos.exe")
    ap.add_argument("--seeds", type=int, default=8)
    a = ap.parse_args()

    def one(case):
        (release, language), seed = case
        names = random_names(seed)
        order, segment = placed(a.tools, a.runner, release, language, names)
        return {m for m, predict in MODELS.items() if predict(names) == order}, segment

    bad = 0
    with ThreadPoolExecutor(6) as pool:
        runs = {key: [pool.submit(one, (key, seed)) for seed in range(a.seeds)] for key in EXPECTED}
        for (release, language), futures in runs.items():
            results = [f.result() for f in futures]
            model, segment = EXPECTED[release, language]
            good = sum(r == ({model}, segment) for r in results)
            bad += good != len(results)
            print(f"{release:7} {language:4} {good} of {len(results)} modules: {segment}, {model}, all other models refused")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
