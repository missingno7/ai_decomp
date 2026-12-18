"""C++ that a function body of a Visual C++ project holds: the parser reads it and the edits leave what they do not understand whole."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from matchkit.search import auto, wild                                 # noqa: E402
from matchkit.search.csyntax import Parser                             # noqa: E402

TYPES = {'DDWORD': 'u32', 'DVector': None, 'CNode': None}
BODY = '''{
    DVector pos;
    DDWORD count;
    CNode *node = new CNode(owner, 3);
    char *text = new char[count + 1];
    count = CNode::Count(owner) + ::g_extra;
    for (DDWORD i = 0; i < count; ++i) {
        node->m_pList->Add(static_cast<CNode *>(owner->Get(i)), pos);
    }
    delete [] text;
    delete node;
    return count;
}'''


class Cpp(unittest.TestCase):
    def tree(self):
        return Parser(BODY, TYPES).block()

    def test_qualified_names_are_one_name(self):
        names = {n.op for n in self.tree().walk() if n.k == 'id'}
        self.assertIn('CNode::Count', names)
        self.assertIn('::g_extra', names)

    def test_delete_is_no_declaration(self):
        declared = [n.op for n in self.tree().walk() if n.k == 'decl']
        self.assertEqual(len(declared), 4)                             # pos, count, node, text
        self.assertFalse(any('delete' in d for d in declared))
        self.assertEqual([BODY[n.a:n.b] for n in self.tree().walk() if n.k == 'un' and n.op == 'delete'], ['delete [] text', 'delete node'])

    def test_new_and_a_declaration_in_for_stay_whole(self):
        raw = [BODY[n.a:n.b] for n in self.tree().walk() if n.k == 'raw']
        self.assertEqual(raw, ['new CNode(owner, 3)', 'new char[count + 1]', 'DDWORD i = 0'])

    def test_a_cpp_cast_is_a_cast(self):
        casts = [n.op for n in self.tree().walk() if n.k == 'cast']
        self.assertEqual(casts, ['static_cast<CNode *>'])

    def test_a_class_is_a_type_but_no_integer(self):
        text = auto.template(BODY, TYPES, True)
        self.assertIn('[[type_count=DDWORD~~', text)                   # other integer types for the integer
        self.assertNotIn('[[type_pos=', text)                          # and none for the class
        casts = {parts[0][2].split(')')[0] for kind, parts in wild.edits(BODY, TYPES) if kind == 'cast'}
        self.assertTrue(casts)
        self.assertFalse(any('DVector' in c or 'CNode' in c for c in casts))


if __name__ == '__main__':
    unittest.main()
