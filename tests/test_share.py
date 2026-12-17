import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('share', ROOT/'tools/share.py')
share = importlib.util.module_from_spec(spec)
spec.loader.exec_module(share)


class Share(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root, self.target = Path(self.tmp.name)/'kit', Path(self.tmp.name)/'project/tools/matchkit'
        (self.root/'matchkit/x').mkdir(parents=True)
        (self.root/'matchkit/a.py').write_bytes(b'a = 1\n')
        (self.root/'matchkit/x/b.py').write_bytes(b'b = 1\n')
        self.git('init', '-q')
        self.commit()

    def git(self, *args):
        subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-c', 'core.autocrlf=false',
                        *args], check=True, capture_output=True)

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'x')

    def test_copy_then_update(self):
        share.copy(self.target, self.root)
        self.assertEqual(share.check(self.target, self.root), ([], []))
        (self.root/'matchkit/a.py').write_bytes(b'a = 2\n')
        with self.assertRaisesRegex(SystemExit, 'uncommitted'):
            share.copy(self.target, self.root)
        self.commit()
        bad, notes = share.check(self.target, self.root)
        self.assertEqual((bad, len(notes)), ([], 1))
        share.copy(self.target, self.root)
        self.assertEqual((self.target/'a.py').read_bytes(), b'a = 2\n')

    def test_an_edited_copy_is_seen_and_kept(self):
        share.copy(self.target, self.root)
        (self.target/'a.py').write_bytes(b'a = 1\r\n')                 # line ends only
        self.assertEqual(share.changed(self.target), [])
        (self.target/'a.py').write_bytes(b'a = 3\n')
        (self.target/'new.py').write_bytes(b'')
        (self.target/'x/b.py').unlink()
        self.assertEqual(share.changed(self.target), ['a.py', 'new.py', 'x/b.py'])
        with self.assertRaisesRegex(SystemExit, 'edited in the copy'):
            share.copy(self.target, self.root)
        self.assertEqual((self.target/'a.py').read_bytes(), b'a = 3\n')


if __name__ == '__main__':
    unittest.main()
