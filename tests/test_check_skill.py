import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("check_skill", ROOT / "tools" / "check_skill.py")
check_skill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_skill)


class CheckSkillTest(unittest.TestCase):
    def test_repository_skill_has_valid_structure(self):
        self.assertEqual(check_skill.main(["--no-evidence"]), 0)

    def test_frontmatter_errors_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "Bad_Name"
            skill.mkdir()
            (skill / "SKILL.md").write_text("---\nname: Bad_Name\nextra: x\n---\nbody\n", encoding="utf-8")
            errors = []
            check_skill.check_frontmatter(skill, errors)
            self.assertTrue(any("unexpected frontmatter key" in e for e in errors))
            self.assertTrue(any("lowercase-hyphenated" in e for e in errors))
            self.assertTrue(any("description" in e for e in errors))

    def test_evidence_reference_pattern(self):
        refs = check_skill.REF_RE.findall("see `kegg_recon@2f0a659:docs/freeze.md` and `gp_recon@d685a5c`")
        self.assertEqual(refs, [("kegg_recon", "2f0a659", "docs/freeze.md"), ("gp_recon", "d685a5c", "")])


if __name__ == "__main__":
    unittest.main()
