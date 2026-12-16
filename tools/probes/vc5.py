"""Three measurements on Visual C++ 5.0 that the skill cites. Synthetic source, no game files.

  python tools/probes/vc5.py batching [--root C:\\tools\\msvc5_sp3]   does a batched candidate compile like a solo one?
  python tools/probes/vc5.py tail     [--root C:\\tools\\msvc5_sp3]   does code behind a function change it? what does a large file cost?
  python tools/probes/vc5.py bss      [--root C:\\tools\\msvc5_rtm]   does the name hash predict .bss order?

batching compares four ways to compile 60 candidates that differ only in their name:
  solo   the complete file with one candidate (the reference)
  copies all candidates as renamed functions in one file
  files  60 complete files in one cl run
  pch    60 files in one cl run against a precompiled prefix
Before using a batch in a project, repeat this with its own accepted functions, headers and flags.
"""
import argparse
import os
import random
import re
import struct
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

COUNT = 60
PREFIX = """
typedef struct Node { struct Node *next; int id; float x,y,z; short kind; unsigned char flags, pad; int val[8]; } Node;
extern int g_count, g_total, g_mode; extern float g_scale; extern short g_tab[64];
extern int ext1(int a,int b); extern void ext2(Node *n,int *out); extern float ext3(float a,float b,Node *n);
"""
BODIES = {
    "walk": "int NAME(Node *p,int key,int lim){ int i,best=-1,sum=0,k; Node *q=p,*hit=0; for(i=0;q&&i<lim;i++,q=q->next){"
            " k=q->val[i&7]+g_tab[i&63]; if(q->id==key&&k>best){best=k;hit=q;} sum+=k*q->kind; }"
            " if(hit){ g_total+=sum; ext1(hit->id,best);} return sum+best; }",
    "spill": "int NAME(Node *n,int a,int b,int c,int d){ int e=a*b,f=c-d,g=a^d,h=b+c,i,j=0,k=n->id,l=n->val[0],m=n->val[1];"
             " int out[4]; for(i=0;i<g_count;i++){ out[i&3]=e+f; j+=ext1(e+i,g); h-=j*k; e+=l; f^=m; g+=h; ext2(n,out);"
             " k+=out[i&3]; l-=a; m+=b*c; } return e+f+g+h+j+k+l+m; }",
    "float": "float NAME(Node *n,float a,float b){ float r=0,s=1,t,u=a*b; int i; for(i=0;i<8;i++){ t=n->x*a+n->y*b+n->z*u;"
             " if(t>g_scale){ r+=t*s; s*=0.5f; } else { r-=ext3(t,s,n); u+=a; } n=n->next; } n->x=r; n->y=s*u; return r+s; }",
    "common": "void NAME(Node *n,int i,int j){ int a=g_tab[i]*g_tab[j],b=g_tab[j]*g_count,c=g_tab[i]+g_count;"
              " n->val[i&7]=a+b; n->val[j&7]=b+c; g_total=a-c; g_mode=c+b*a; n->x=(float)(a+g_total);"
              " if(g_tab[i]*g_tab[j]>g_count+c) ext1(g_tab[i],g_tab[j]); n->next->val[i&7]=n->val[i&7]+n->val[j&7]; }",
}


class Compiler:
    def __init__(self, root):
        root, system = Path(root), os.environ["SystemRoot"]
        self.cl = root / "VC" / "BIN" / "CL.EXE"
        self.env = {"SystemRoot": system, "INCLUDE": str(root / "VC" / "INCLUDE"), "LIB": str(root / "VC" / "LIB"),
                    "PATH": os.pathsep.join(map(str, (root/"VC"/"BIN", root/"SHAREDIDE"/"BIN", Path(system)/"system32")))}

    def run(self, cwd, files, *flags):
        start = time.perf_counter()
        r = subprocess.run([str(self.cl), "/nologo", "/c", "/O2", "/Gy", *flags, *files], cwd=cwd, capture_output=True,
                           text=True, errors="replace", stdin=subprocess.DEVNULL, env=dict(self.env, TEMP=str(cwd), TMP=str(cwd)))
        if r.returncode:
            raise SystemExit(r.stdout[-1500:] + r.stderr)
        return time.perf_counter() - start


def coff(path):
    """[(section name, bytes, relocations)] with a leading None, and {index: (name, value, section, type)}."""
    d = path.read_bytes()
    _, n, _, at, count, opt, _ = struct.unpack_from("<HHIIIHH", d)
    strings = at + count*18

    def name(b):
        return d[strings+struct.unpack("<I", b[4:])[0]:].split(b"\0", 1)[0].decode() if b[:4] == b"\0"*4 else b.rstrip(b"\0").decode()

    sections, symbols, i = [None], {}, 0
    for k in range(n):
        h = struct.unpack_from("<8sIIIIIIHHI", d, 20+opt+k*40)
        sections.append((h[0].rstrip(b"\0").decode(), d[h[4]:h[4]+h[3]] if h[4] else b"",
                         [struct.unpack_from("<IIH", d, h[5]+r*10) for r in range(h[7])]))
    while i < count:
        raw, value, section, kind, _, aux = struct.unpack_from("<8sIhHBB", d, at+i*18)
        symbols[i] = (name(raw), value, section, kind)
        i += 1 + aux
    return sections, symbols


def candidates(path):
    """Code and named relocations of every candidate, its own name removed."""
    sections, symbols = coff(path)
    out = {}
    for name, value, section, kind in symbols.values():
        me = re.search(r"fn_\d+", name)
        if me and section > 0 and kind == 0x20:
            _, code, relocs = sections[section]
            names = []
            for offset, index, type_ in relocs:
                t = symbols[index]
                label = f"local {t[1]}" if t[0].startswith("$") and t[2] == section else "data" if t[0].startswith("$") else t[0]
                names.append((offset, type_, "self" if me[0] in label else label))
            out[me[0]] = code, tuple(names)
    return [out[k] for k in sorted(out)]


def batching(compiler, work):
    print(f"{'':30}equal to solo of {COUNT} (candidates/s)")
    for ext in ("c", "cpp"):
        for header in ("", "#include <windows.h>\n"):
            for label, body in BODIES.items():
                others = "\n".join(b.replace("NAME", "other_"+k) for k, b in BODIES.items() if k != label)
                prefix = header + PREFIX + others + "\n"
                one = [body.replace("NAME", f"fn_{i:03}") + "\n" for i in range(COUNT)]

                def write(name, text):
                    (work/name).write_text(text)
                    return name

                compiler.run(work, [write(f"solo.{ext}", prefix+one[0])])
                want = candidates(work/"solo.obj")[0]
                spent = {"copies": compiler.run(work, [write(f"copies.{ext}", prefix+"".join(one))])}
                got = {"copies": candidates(work/"copies.obj")}
                write("prefix.h", prefix)
                compiler.run(work, [write(f"make.{ext}", '#include "prefix.h"\n')], "/Ycprefix.h", "/Fpprefix.pch")
                for mode, text, flags in (("files", prefix, ()), ("pch", '#include "prefix.h"\n', ("/Yuprefix.h", "/Fpprefix.pch"))):
                    spent[mode] = compiler.run(work, [write(f"{mode}{i:03}.{ext}", text+s) for i, s in enumerate(one)], *flags)
                    got[mode] = [candidates(work/f"{mode}{i:03}.obj")[0] for i in range(COUNT)]
                print(f"{ext:4}{'windows.h' if header else 'no header':12}{label:10}", "   ".join(
                    f"{m} {sum(g == want for g in got[m]):2} ({COUNT/spent[m]:4.0f})" for m in got), flush=True)
    for header in ("", "#include <windows.h>\n"):
        for jobs in (1, 8, 16):
            def go(j):
                d = work/f"job{j}"
                d.mkdir(exist_ok=True)
                names = [f"q{i:03}.cpp" for i in range(COUNT)]
                for i, n in enumerate(names):
                    (d/n).write_text(header+PREFIX+BODIES["float"].replace("NAME", f"fn_{i:03}"))
                compiler.run(d, names)
            start = time.perf_counter()
            with ThreadPoolExecutor(jobs) as pool:
                list(pool.map(go, range(jobs)))
            print(f"files mode, {jobs:2} cl processes, {'windows.h' if header else 'no header'}: "
                  f"{COUNT*jobs/(time.perf_counter()-start):.0f} candidates/s", flush=True)


def tail(compiler, work):
    late = "\nextern int tail_{0}; struct Tail{0} {{ int a, b; float c; }}; int use_{0}(struct Tail{0} *t){{ return t->a*tail_{0} + t->b; }}\n"
    equal = total = 0
    for ext in ("c", "cpp"):
        for header in ("", "#include <windows.h>\n"):
            for label, body in BODIES.items():
                def solo(after):
                    (work/f"tail.{ext}").write_text(header + PREFIX + body.replace("NAME", "fn_000") + "\n" + after)
                    compiler.run(work, [f"tail.{ext}"])
                    return candidates(work/"tail.obj")[0]
                want = solo("")
                after = ["".join(late.format(i) for i in range(n)) for n in (1, 2, 3, 5, 8, 13, 21, 34, 55, 89)]
                after += ["".join(b.replace("NAME", f"late{i}_{k}")+"\n" for i in range(n) for k, b in BODIES.items()) for n in (1, 4, 12)]
                equal += sum(solo(a) == want for a in after)
                total += len(after)
    print(f"{equal} of {total} functions unchanged by code behind them")
    for copies in (5, 25, 100):
        rest = "".join(b.replace("NAME", f"p{i}_{k}")+"\n" for i in range(copies) for k, b in BODIES.items())
        for header in ("", "#include <windows.h>\n"):
            names = [f"size{i}.cpp" for i in range(12)]
            for i, n in enumerate(names):
                (work/n).write_text(header+PREFIX+rest+BODIES["walk"].replace("NAME", f"fn_{i:03}")+"\n")
            print(f"{len(rest)//1000:4} KB of code before it, {'windows.h' if header else 'no header'}: {compiler.run(work, names)/12:.3f} s per file")


def bucket(name):
    h = 0
    for c in name.encode():
        h = ((h >> 4) + 4*h + c) & 0xffffffff
    return (h ^ (h >> 16)) & 0x3ff


def bss(compiler, work):
    draw, good, files = random.Random(7), 0, 20
    for _ in range(files):
        names = sorted({"".join(draw.choice("abcdefghijklmnopqrstuvwxyz_") for _ in range(draw.randint(3, 14)))+"q" for _ in range(40)})
        draw.shuffle(names)
        (work/"bss.cpp").write_text('extern "C" {\n'+"".join(f"int {n};\n" for n in names)+"}\nint use(void){return "+"+".join(names)+";}\n")
        compiler.run(work, ["bss.cpp"])
        place = {s[0][1:]: s[1] for s in coff(work/"bss.obj")[1].values() if s[0][1:] in names and s[2] > 0}
        order = [bucket(n) for n in sorted(place, key=place.get)]
        good += len(order) == len(names) and order == sorted(order)
    print(f"{good} of {files} C++ objects hold about 40 random names each in ascending hash order")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("probe", choices=("batching", "tail", "bss"))
    p.add_argument("--root", default=r"C:\tools\msvc5_sp3")
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        {"batching": batching, "tail": tail, "bss": bss}[a.probe](Compiler(a.root), Path(tmp))


if __name__ == "__main__":
    main()
