"""Give a project its own copy of matchkit, pinned to a commit of this repository.

  python tools/share.py copy  D:\\Prog\\some_recon\\tools       writes tools/matchkit and tools/matchkit/SOURCE.json
  python tools/share.py check D:\\Prog\\some_recon\\tools       edited since the copy? older than this repository?

Only committed files are copied. An edited copy is never overwritten: bring the edit here first.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from matchkit.integrity import changed, digest                         # noqa: E402


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True, check=True).stdout.strip()


def files(root):
    kit = root/'matchkit'
    return {p.relative_to(kit).as_posix(): p for p in sorted(kit.rglob('*.py'))}


def check(target, root=ROOT):
    """(problems, notes)"""
    if not (target/'SOURCE.json').is_file():
        return [f'{target} has no SOURCE.json'], []
    edited = changed(target)
    source = json.loads((target/'SOURCE.json').read_text('utf-8'))
    newer = sorted(k for k in source['files'].keys() | files(root).keys()
                   if source['files'].get(k) != (digest(files(root)[k]) if k in files(root) else None))
    return [f'edited in the copy: {x}' for x in edited], [f'differs here since {source["commit"][:7]}: {x}' for x in newer]


def copy(target, root=ROOT):
    if git(root, 'status', '--porcelain', '--', 'matchkit'):
        raise SystemExit('matchkit has uncommitted changes, so the copy could not name its source')
    if target.exists():
        edited, _ = check(target, root)
        if edited:
            raise SystemExit('\n'.join(edited))
        shutil.rmtree(target)
    for name, p in files(root).items():
        (target/name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target/name)
    (target/'SOURCE.json').write_text(json.dumps(
        {'from': 'ai_decomp', 'commit': git(root, 'log', '-1', '--format=%H', '--', 'matchkit'),
         'files': {name: digest(p) for name, p in files(root).items()}}, indent=1)+'\n', 'utf-8')


def main(argv):
    if len(argv) != 2 or argv[0] not in ('copy', 'check') or not Path(argv[1]).is_dir():
        raise SystemExit(__doc__)
    target = Path(argv[1])/'matchkit'
    if target.resolve() == ROOT/'matchkit':
        raise SystemExit('this is the original')
    if argv[0] == 'copy':
        copy(target)
    bad, notes = check(target)
    print('\n'.join([*bad, *notes]) or f'{target} is complete and current')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
