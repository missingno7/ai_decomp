import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from matchkit.unset import unset                                       # noqa: E402


class Unset(unittest.TestCase):
    def test_reads_before_a_write(self):
        for body, names in (
                ('{ int a;\n int b;\n b = a; }', {'a'}),
                ('{\n int a; int b; b = a; }', {'a'}),
                ('{\n int *p;\n *p = 1; }', {'p'}),
                ('{\n int *p;\n p[2] = 1; }', {'p'}),
                ('{\n int a;\n if (a == 1) f(); }', {'a'}),
                ('{\n int a;\n a += 1; }', {'a'}),
                ('{\n int a, b;\n a = 1;\n f(a, b); }', {'b'})):
            with self.subTest(body):
                self.assertEqual(unset(body), names)

    def test_correct_code(self):
        for body in ('{\n int a;\n a = 1; f(a); }', '{\n int a;\n scanf("a", &a); }', '{\n int a = 1;\n f(a); }',
                     '{\n struct P p;\n p.x = 1; }', '{\n int t[4];\n f(t); }', '{\n int a;\n /* a */ a = 2; }',
                     '{\n int n;\n for (; q; q = n) { n = q->next; } }', '{\n int unused;\n f(); }',
                     '{ int i, n; n = 3; for (i = 0; i < n; i++) f(i); return n; }',
                     '{\n int a;\n b = sizeof(a); }', '{\n int a;\n q->a = 1; a = 2; }'):
            with self.subTest(body):
                self.assertEqual(unset(body), set())

    def test_a_macro_may_assign_known_names_only(self):
        body = '{\n int a;\n GETVAL(a); }'
        self.assertEqual(unset(body, {'a'}), set())
        self.assertEqual(unset(body, {'b'}), {'a'})


if __name__ == '__main__':
    unittest.main()
