"""The rules of docs/shared-tooling.md that keep matchkit usable in more than one project."""
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT/'matchkit'
ALLOWED = {'problem': set(), 'unset': set(), 'integrity': set(), 'search': {'problem', 'search'}, 'x86': {'x86'}, 'formats': {'formats'},
           'compile': {'problem', 'unset', 'x86', 'formats', 'compile'}, 'solve': {'search', 'compile', 'x86'}}
OUTSIDE = {'capstone'}


def imports(path):
    """(parts of matchkit, other modules) that a file imports."""
    inside, outside = set(), set()
    package = path.relative_to(KIT).parts[:-1]
    for node in ast.walk(ast.parse(path.read_text('utf-8'))):
        if isinstance(node, ast.Import):
            outside |= {a.name.split('.')[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level:
            base = list(package[:len(package)-node.level+1])+(node.module.split('.') if node.module else [])
            inside |= {base[0]} if base else {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            outside.add(node.module.split('.')[0])
    return inside, outside


class Rules(unittest.TestCase):
    def test_imports(self):
        files = [p for p in KIT.rglob('*.py') if p.read_text('utf-8').strip() and p.parent != KIT or p.name in ('problem.py', 'unset.py', 'integrity.py', 'solve.py')]
        self.assertGreater(len(files), 6)
        for p in files:
            part = p.relative_to(KIT).parts[0].removesuffix('.py')
            inside, outside = imports(p)
            self.assertLessEqual(inside, ALLOWED[part], p)
            self.assertLessEqual(outside, OUTSIDE | set(sys.stdlib_module_names) | {'__future__'}, p)

    def test_no_project_in_the_code(self):
        """Names of projects belong in the provenance line of the docstring only."""
        for p in KIT.rglob('*.py'):
            tree = ast.parse(p.read_text('utf-8'))
            names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
                    {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 60}
            self.assertFalse([n for n in names if any(x in n.lower() for x in ('mdk', 'rayman', 'lameduke', 'd:/', 'c:/'))], p)


if __name__ == '__main__':
    unittest.main()
