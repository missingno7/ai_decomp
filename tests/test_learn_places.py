"""The wrong places of a draft, without a compiler: which statements, which answer, which names."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'tools'/'learn'))
try:
    import places
    from matchkit.search.csyntax import Parser
except ImportError:                                                    # capstone is not installed
    places = None

BODY = '''{
    int a;
    a = first();
    if (a > 2) {
        one(a);
        two(a);
    }
    last(a);
}'''


@unittest.skipUnless(places, 'needs capstone')
class Places(unittest.TestCase):
    def where(self, lines, wide=0):
        a, b = places.statements(BODY, Parser(BODY).block(), lines, wide)
        return BODY[a:b]

    def test_the_fewest_statements_that_hold_the_lines(self):
        self.assertEqual(self.where({4}), 'one(a);')
        self.assertEqual(self.where({4, 5}), 'one(a);\n        two(a);')
        self.assertTrue(self.where({3}).startswith('if (a > 2)'))      # the line of a condition is its whole statement
        self.assertTrue(self.where({2, 4}).startswith('a = first();') and self.where({2, 4}).endswith('}'))
        self.assertEqual(self.where({7}, wide=1), 'if (a > 2) {\n        one(a);\n        two(a);\n    }\n    last(a);')   # one neighbour more

    def test_the_answer_is_what_the_right_text_has_there(self):
        right = BODY.replace('one(a);', 'one(a + 1);\n        more();')
        a = BODY.index('one(a);')
        self.assertEqual(places.answer(BODY, right, dict(a=a, b=a+7)), 'one(a + 1);\n        more();')
        a = BODY.index('last(a);')                                     # the texts differ elsewhere: nothing to learn at this place
        self.assertIsNone(places.answer(BODY, right, dict(a=a, b=a+8)))

    def test_the_prompt_marks_the_place(self):
        a = BODY.index('two(a);')
        text = places.prompt('void f(void)', BODY, dict(a=a, b=a+7, asm=[' mov eax,1', '-call one_', '+call two_']))
        self.assertIn('<<<two(a);>>>', text)
        self.assertTrue(text.startswith('void f(void)\n{') and text.endswith('###\n mov eax,1\n-call one_\n+call two_\n###\n'))

    def test_locals_take_the_names_of_the_right_text(self):
        draft = '{ int x, y; x = first(); y = x + 1; use(y); }'
        right = '{ int count, next; count = first(); next = count + 1; use(next); }'
        self.assertEqual(places.history.renamed(draft, right, ()), right)
        self.assertEqual(places.history.renamed('{ f(g); }', right, ()), '{ f(g); }')


if __name__ == '__main__':
    unittest.main()
