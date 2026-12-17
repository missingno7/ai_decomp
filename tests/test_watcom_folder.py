"""The compiler's work folder: headers are copied once for each process, nothing else stays in it."""
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from matchkit.compile import watcom                                    # noqa: E402

# stands for the compiler: the object is what it sees, the listing is a file that a careless run would leave for the next one
STUB = "import os,sys; s=open(sys.argv[1]).read(); open('a.err','w').write('E' if s=='bad' else ''); " \
       "s=='bad' and sys.exit(1); open('o.obj','w').write(s+open('h.h').read()+str(sorted(os.listdir('.'))))"


class Folder(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.TemporaryDirectory()
        self.addCleanup(self.top.cleanup)
        self.addCleanup(watcom.clear)
        self.include = Path(self.top.name)/'include'
        self.include.mkdir()
        (self.include/'h.h').write_text('H1')
        self.scratch = Path(self.top.name)/'scratch'
        self.cc = watcom.Compiler(sys.executable, '', ('-I', '-c', STUB), 'a.c', (str(self.include),), str(self.scratch))

    def test_one_folder_for_all_runs(self):
        one, _ = self.cc('x')
        (self.include/'h.h').write_text('H2')                          # a project that changes under a search does not change its versions
        two, _ = self.cc('x')
        self.assertEqual(one, two)
        self.assertIn(b'H1', one)
        self.assertEqual(len(list(self.scratch.iterdir())), 1)

    def test_a_failed_run_leaves_nothing(self):
        good, _ = self.cc('x')
        data, log = self.cc('bad')
        self.assertIsNone(data)                                        # not the object of the run before
        self.assertEqual(log, 'E')
        self.assertEqual(self.cc('x'), (good, ''))

    def test_folders_of_stopped_workers_go(self):
        left = self.scratch/'wabcdefgh'
        left.mkdir(parents=True)
        (left/'.used').write_text('')
        other = self.scratch/'wneighbor'                               # not ours
        other.mkdir()
        self.cc('x')
        self.assertFalse(left.exists())
        self.assertTrue(other.exists())

    def test_a_folder_in_use_stays(self):
        self.cc('x')
        work = self.cc.folder()[0]
        watcom.FOLDERS[0] = watcom.FOLDERS.pop(self.cc.place())   # as if another process had it
        self.cc('x')
        self.assertTrue((work/'h.h').exists())

    def test_threads_do_not_meet(self):
        with ThreadPoolExecutor(6) as pool:
            got = list(pool.map(lambda i: self.cc(f'<{i}>')[0], range(30)))
        self.assertEqual([g and g.split(b'>')[0] for g in got], [b'<%d' % i for i in range(30)])


if __name__ == '__main__':
    unittest.main()
