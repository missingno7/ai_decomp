"""Is a project's copy of matchkit the one that was tested? For the project's own test suite:

    from matchkit.integrity import changed
    assert not changed()

tools/share.py in ai_decomp writes SOURCE.json next to the copied files. Change a shared file there, not in the copy.
"""
import hashlib
import json
from pathlib import Path


def digest(path):
    """Line ends do not count, because a checkout may convert them."""
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def changed(folder=Path(__file__).parent):
    """Files that were edited, added or lost since they were copied."""
    folder = Path(folder)
    want = json.loads((folder/'SOURCE.json').read_text('utf-8'))['files']
    have = {p.relative_to(folder).as_posix(): digest(p) for p in folder.rglob('*.py')}
    return sorted(k for k in want.keys() | have.keys() if want.get(k) != have.get(k))
