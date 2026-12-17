"""Does a change of the search solve more of the past? Functions of a project that became exact, searched again from the body they had before.

  python tools/probes/history.py make CASES FOLDER REPO COMMIT WCC386.EXE --flags="-zq -oaxt -s" --profile game --include src/include
  python tools/probes/history.py make CASES FOLDER REPO COMMIT - --any --tools TOOLS.json
  python tools/probes/history.py run CASES/cases.json [--seconds 60] [--half tune|test] [--only climb|population] [--out RESULT.json]
  python tools/probes/history.py show RESULT.json RESULT.json ...

make reads a local repository with git show and git archive only. It expects config/units.json with a status for each function, as
rayman_recon and lameduke_recon have it: {"units": {name: {"source", "profile", "functions": {name: {"status"}}}}}. Of a function that became
STRICT the body in the commit before is kept, if it still compiles in the file of COMMIT and has other code there. The target is what the
file of COMMIT compiles to, so no original is needed. CASES holds source of the project: keep it out of this repository.

--any needs no status: the latest earlier body of each function that compiles in the file of COMMIT to other code. It also finds tidying
that changed the code for the worse and back. --tools: {source: {"exe", "sha", "flags", "include"}} for a project with several compilers.
Folders in include are relative to the exported tree or absolute.

run: one process for each case, the same time for each. `tune` and `test` are fixed halves. Change the search while looking at one, and
measure once on the other. show compares runs on the cases that all of them have, and names what one solves and another does not.
"""
import argparse
import hashlib
import io
import json
import multiprocessing
import re
import subprocess
import sys
import tarfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from matchkit.compile import repairs_watcom, watcom                    # noqa: E402
from matchkit.compile.source import functions                          # noqa: E402
from matchkit.search import auto, driver                               # noqa: E402
from matchkit.search.csyntax import strip_comments                     # noqa: E402


def git(repo, *args):
    return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], capture_output=True, check=True).stdout


def status(repo, commit):
    """{(source, function): status}"""
    try:
        units = json.loads(git(repo, 'show', f'{commit}:config/units.json'))['units']
    except (subprocess.CalledProcessError, ValueError, KeyError):
        return {}
    return {(u.get('source'), f): (v.get('status') if isinstance(v, dict) else v) for u in units.values() if isinstance(u.get('functions'), dict)
            for f, v in u['functions'].items()}


def read(path):
    return path.read_bytes().decode('latin1').replace('\r\n', '\n')


def problem(case, cfg):
    cfg = {**cfg, **case.get('cfg', {})}
    path = Path(cfg['folder'])/'tree'/case['source']
    cc = watcom.Compiler(cfg['exe'], cfg['sha'], tuple(cfg['flags']), path.name,
                         (str(path.parent), *(str(Path(cfg['folder'])/'tree'/i) for i in cfg['include'])), str(Path(cfg['folder'])/'tmp'))
    source = read(path)
    return cc, source, [case['function']], watcom.compiled_target(cc, source, [case['function']]), cfg['frame']


def usable(job):
    """The first of these bodies that compiles to other code"""
    cases, cfg = job
    for case in cases:
        try:
            p = watcom.Functions(*problem(case, cfg))
            got = p.evaluate([case['before']]).get(case['before'])
            same = got and p.batch([case['before']])[0][case['function']].data == p.target[case['function']].data
        except (ValueError, OSError):
            continue
        if got and got.score and not same:                             # only another name of a function or global: a rename, not a mistake
            return {**case, 'score': got.score}
    return None


def flat(text):
    return re.sub(r'\s+', ' ', strip_comments(text)).strip()


def became_exact(repo, commit, folder, profiles):
    """[[case]] of the functions that a commit made STRICT, with the body of the commit before"""
    units, cases, before = json.loads((folder/'tree/config/units.json').read_text('utf-8'))['units'], {}, {}
    now = {u['source'] for u in units.values() if u.get('source', '').lower().endswith('.c') and (not profiles or u.get('profile') in profiles)}
    for c in git(repo, 'log', '--reverse', '--format=%h', commit, '--', 'config/units.json').decode().split():
        after = status(repo, c)
        for (source, f), s in after.items():
            if s == 'STRICT' and before.get((source, f), s) != s and source in now:
                old, new = git(repo, 'show', f'{c}^:{source}').decode('latin1').replace('\r\n', '\n'), read(folder/'tree'/source)
                x, y = functions(old).get(f), functions(new).get(f)
                if x and y and flat(old[slice(*x[1:])]) != flat(new[slice(*y[1:])]):
                    cases[source, f] = [dict(commit=c, source=source, function=f, before=old[slice(*x[1:])])]
        before = after
    return list(cases.values())


def earlier(repo, commit, folder, tools):
    """[[case]] of the functions that had another body before, the latest first"""
    out = []
    for path in sorted((folder/'tree/src').rglob('*.[cC]')):
        source = path.relative_to(folder/'tree').as_posix()
        if tools and source not in tools:
            continue
        new, cases = read(path), {}
        now = functions(new)
        for c in git(repo, 'log', '--format=%h', commit, '--', source).decode().split()[1:]:
            old = git(repo, 'show', f'{c}:{source}').decode('latin1').replace('\r\n', '\n')
            for f, x in functions(old).items():
                body = old[slice(*x[1:])]
                if f in now and flat(body) != flat(new[slice(*now[f][1:])]):
                    cases.setdefault(f, {}).setdefault(flat(body), dict(commit=c, source=source, function=f, before=body, cfg=tools.get(source, {})))
        out += [list(x.values()) for x in cases.values()]
    return out


def make(a):
    folder = Path(a.paths[0]).resolve()
    repo, commit, exe = a.paths[1:4]
    tarfile.open(fileobj=io.BytesIO(git(repo, 'archive', commit, 'src', 'config'))).extractall(folder/'tree', filter='data')
    cfg = dict(folder=str(folder), exe=exe, sha=hashlib.sha256(Path(exe).read_bytes()).hexdigest() if exe != '-' else '', flags=a.flags.split(),
               include=a.include, frame=a.frame, types=dict(x.split('=') for x in a.types.split(',') if x),
               alike=[x.split('=') for x in a.alike.split(',') if x], commit=commit)
    tools = json.loads(Path(a.tools).read_text('utf-8')) if a.tools else {}
    cases = earlier(repo, commit, folder, tools) if a.any else became_exact(repo, commit, folder, a.profile)
    with multiprocessing.Pool(a.jobs) as pool:
        rows = [r for r in pool.map(usable, [(c, cfg) for c in cases], chunksize=1) if r]
    (folder/'cases.json').write_text(json.dumps(dict(config=cfg, cases=rows)), 'utf-8')
    print(f'{len(cases)} past fixes, {len(rows)} usable')


def solve(job):
    case, cfg, seconds, only = job
    cfg = {**cfg, **case.get('cfg', {})}

    def write(text, full):
        return auto.template(text, cfg['types'], full, cfg['alike'])
    try:
        watcom.Functions.table = repairs_watcom.TABLE
        args, body, common = problem(case, cfg), case['before'], dict(minutes=seconds/60, jobs=1)
        if only == 'climb':
            r = driver.climb(watcom.Functions, args, body, lambda t: write(t, True), types=cfg['types'], **common)
        elif only == 'population':
            r = driver.run(watcom.Functions, args, write(body, False), first=True, start=True, patience=4000, starts=99, settings=dict(sweep=False), **common)
        else:
            r = driver.relay(watcom.Functions, args, body, write, types=cfg['types'], **common)
        return dict(function=case['function'], source=case['source'], solved=bool(r.exact), score=r.best[0][0].score if r.best else None, versions=r.versions,
                    seconds=round(r.seconds, 1), rounds=r.rounds, text=(r.exact[0][0] if r.exact else r.best[0][2] if r.best else ''))
    except ValueError as error:
        return dict(function=case['function'], source=case['source'], solved=False, score=None, versions=0, seconds=0, text='', error=str(error)[:200])


def half(case):
    return 'tune' if zlib.crc32(case['function'].encode()) % 2 else 'test'


def run(a):
    data = json.loads(Path(a.paths[0]).read_text('utf-8'))
    cases = [c for c in data['cases'] if a.half in ('', half(c))][:a.most or None]
    with multiprocessing.Pool(a.jobs, maxtasksperchild=1) as pool:
        rows = pool.map(solve, [(c, data['config'], a.seconds, a.only) for c in cases], chunksize=1)
    if a.out:
        Path(a.out).write_text(json.dumps(rows), 'utf-8')
    compare({'this run': rows})


def compare(runs):
    runs = {n: {r['function']: r for r in rows} for n, rows in runs.items()}
    names = set.intersection(*(set(r) for r in runs.values()))
    solved = {n: {f for f in names if r[f]['solved']} for n, r in runs.items()}
    common = set.intersection(*solved.values())
    print(f'{len(names)} cases, {len(common)} solved by every run')
    for n, r in runs.items():
        v = sorted(r[f]['versions'] for f in common)
        print(f'{n:24} solved {len(solved[n]):4} ({len(solved[n])/max(1, len(names)):.0%}), median versions on the common ones {v[len(v)//2] if v else 0}'
              + (f', only here: {", ".join(sorted(solved[n]-set().union(*(s for m, s in solved.items() if m != n)))[:12])}' if len(runs) > 1 else ''))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', choices=('make', 'run', 'show'))
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--flags', default='')
    ap.add_argument('--profile', action='append')
    ap.add_argument('--include', action='append', default=[])
    ap.add_argument('--types', default='', help='s16=s16,byte=u8')
    ap.add_argument('--alike', default='', help='abs=iabs=ABS,max=MAX')
    ap.add_argument('--frame', default='ebp', choices=('ebp', 'esp'))
    ap.add_argument('--seconds', type=float, default=60)
    ap.add_argument('--half', default='', choices=('', 'tune', 'test'))
    ap.add_argument('--most', type=int, default=0)
    ap.add_argument('--only', default='', choices=('', 'climb', 'population'), help='one half of the usual process')
    ap.add_argument('--any', action='store_true', help='every function with an earlier body that gave other code')
    ap.add_argument('--tools', default='', help='compiler and flags of each source')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.mode == 'show':
        return compare({Path(p).stem: json.loads(Path(p).read_text('utf-8')) for p in a.paths})
    (make if a.mode == 'make' else run)(a)


if __name__ == '__main__':
    main()
