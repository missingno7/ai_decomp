"""Does a change of the search solve more of the past? Functions of a project that became exact, searched again from the body they had before.

  python tools/probes/history.py make CASES FOLDER REPO COMMIT WCC386.EXE --flags="-zq -oaxt -s" --profile game --include src/include
  python tools/probes/history.py run CASES/cases.json [--seconds 60] [--half tune|test] [--settings '{"blamed": false}'] [--out RESULT.json]
  python tools/probes/history.py show RESULT.json RESULT.json ...

make reads a local repository with git show and git archive only. It expects config/units.json with a status for each function, as
rayman_recon and lameduke_recon have it: {"units": {name: {"source", "profile", "functions": {name: {"status"}}}}}. Of a function that became
STRICT the body in the commit before is kept, if it still compiles in the file of COMMIT and has other code there. The target is what the
file of COMMIT compiles to, so no original is needed. CASES holds source of the project: keep it out of this repository.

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
    path = Path(cfg['folder'])/'tree'/case['source']
    cc = watcom.Compiler(cfg['exe'], cfg['sha'], tuple(cfg['flags']), path.name,
                         (str(path.parent), *(str(Path(cfg['folder'])/'tree'/i) for i in cfg['include'])), str(Path(cfg['folder'])/'tmp'))
    source = read(path)
    return cc, source, [case['function']], watcom.compiled_target(cc, source, [case['function']]), cfg['frame']


def usable(job):
    case, cfg = job
    try:
        p = watcom.Functions(*problem(case, cfg))
        got = p.evaluate([case['before']]).get(case['before'])
        return {**case, 'score': got.score} if got and got.score else None
    except ValueError:
        return None


def make(a):
    folder, exe = Path(a.paths[0]).resolve(), a.paths[3]
    repo, commit = a.paths[1:3]
    tarfile.open(fileobj=io.BytesIO(git(repo, 'archive', commit, 'src', 'config'))).extractall(folder/'tree', filter='data')
    cfg = dict(folder=str(folder), exe=exe, sha=hashlib.sha256(Path(exe).read_bytes()).hexdigest(), flags=a.flags.split(), include=a.include, frame=a.frame,
               types=dict(x.split('=') for x in a.types.split(',') if x), alike=[x.split('=') for x in a.alike.split(',') if x], commit=commit)
    units = json.loads((folder/'tree/config/units.json').read_text('utf-8'))['units']
    now = {u['source'] for u in units.values() if u.get('source', '').lower().endswith('.c') and (not a.profile or u.get('profile') in a.profile)}
    commits, cases, before = git(repo, 'log', '--reverse', '--format=%h', commit, '--', 'config/units.json').decode().split(), {}, {}

    def flat(text):
        return re.sub(r'\s+', ' ', strip_comments(text))
    for c in commits:
        after = status(repo, c)
        for (source, f), s in after.items():
            if s == 'STRICT' and before.get((source, f), s) != s and source in now:
                old, new = git(repo, 'show', f'{c}^:{source}').decode('latin1').replace('\r\n', '\n'), read(folder/'tree'/source)
                x, y = functions(old).get(f), functions(new).get(f)
                if x and y and flat(old[slice(*x[1:])]) != flat(new[slice(*y[1:])]):
                    cases[source, f] = dict(commit=c, source=source, function=f, before=old[slice(*x[1:])])
        before = after
    with multiprocessing.Pool(a.jobs) as pool:
        rows = [r for r in pool.map(usable, [(c, cfg) for c in cases.values()], chunksize=1) if r]
    (folder/'cases.json').write_text(json.dumps(dict(config=cfg, cases=rows)), 'utf-8')
    print(f'{len(cases)} past fixes, {len(rows)} usable')


def solve(job):
    case, cfg, seconds, settings, full, table = job
    try:
        watcom.Functions.table = repairs_watcom.TABLE if table else None
        args, text = problem(case, cfg), auto.template(case['before'], cfg['types'], full, cfg['alike'])
        r = driver.run(watcom.Functions, args, text, minutes=seconds/60, jobs=1, first=True, start=True, patience=4000, starts=99, settings=settings)
        return dict(function=case['function'], solved=bool(r.exact), score=r.best[0][0].score if r.best else None, versions=r.versions,
                    seconds=round(r.seconds, 1), text=(r.exact[0][0] if r.exact else ''))
    except ValueError as error:
        return dict(function=case['function'], solved=False, score=None, versions=0, seconds=0, text='', error=str(error)[:200])


def half(case):
    return 'tune' if zlib.crc32(case['function'].encode()) % 2 else 'test'


def run(a):
    data = json.loads(Path(a.paths[0]).read_text('utf-8'))
    cases = [c for c in data['cases'] if a.half in ('', half(c))][:a.most or None]
    with multiprocessing.Pool(a.jobs, maxtasksperchild=1) as pool:
        rows = pool.map(solve, [(c, data['config'], a.seconds, json.loads(a.settings), not a.small, not a.no_table) for c in cases], chunksize=1)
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
    ap.add_argument('--settings', default='{}')
    ap.add_argument('--small', action='store_true', help='the smaller template')
    ap.add_argument('--no-table', action='store_true', help='without the learned order')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.mode == 'show':
        return compare({Path(p).stem: json.loads(Path(p).read_text('utf-8')) for p in a.paths})
    (make if a.mode == 'make' else run)(a)


if __name__ == '__main__':
    main()
