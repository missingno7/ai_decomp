"""Check the matching-decompilation skill: frontmatter, local links and pinned evidence refs.

Usage: python tools/check_skill.py [--no-evidence]

Evidence references have the form ``repo@commit:path`` (or ``repo@commit`` for a pin). Each is
resolved read-only with ``git cat-file`` in the sibling repository ``../repo``. Repositories that
are not present locally are reported as skipped, not as failures.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
PATH_RE = re.compile(r"`((?:\.\./)?(?:references|compilers)/[A-Za-z0-9_./-]+\.md)`")
REF_RE = re.compile(r"\b([A-Za-z0-9_]+)@([0-9a-f]{7,40})(?::([^\s`)|,;]+))?")
SKILL_BODY_LINES = 500


def frontmatter(text):
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---\n", 4)
    if end < 0:
        return None, text
    fields = {}
    for line in text[4:end].splitlines():
        if line.strip() and not line.startswith((" ", "\t")):
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields, text[end + 5:]


def check_frontmatter(skill_dir, errors):
    skill_md = skill_dir / "SKILL.md"
    fields, body = frontmatter(skill_md.read_text(encoding="utf-8"))
    if fields is None:
        errors.append(f"{skill_md}: missing YAML frontmatter")
        return
    for key in fields:
        if key not in ALLOWED_KEYS:
            errors.append(f"{skill_md}: unexpected frontmatter key {key!r}")
    name, desc = fields.get("name", ""), fields.get("description", "")
    if name != skill_dir.name or not NAME_RE.match(name) or len(name) > 64:
        errors.append(f"{skill_md}: name {name!r} must match directory and be lowercase-hyphenated")
    if not desc or len(desc) > 1024:
        errors.append(f"{skill_md}: description must be 1..1024 characters (is {len(desc)})")
    if body.count("\n") > SKILL_BODY_LINES:
        errors.append(f"{skill_md}: body exceeds {SKILL_BODY_LINES} lines")


def check_links(md, skill_dir, errors):
    text = md.read_text(encoding="utf-8")
    targets = [t for t in LINK_RE.findall(text) if "://" not in t]
    targets += PATH_RE.findall(text)
    for target in targets:
        candidates = [md.parent / target, skill_dir / target, skill_dir / "references" / target]
        if not any(c.exists() for c in candidates):
            errors.append(f"{md.relative_to(ROOT)}: broken reference {target}")


def check_evidence(md, cache, errors, skipped):
    for repo, commit, path in REF_RE.findall(md.read_text(encoding="utf-8")):
        repo_dir = ROOT.parent / repo
        if not (repo_dir / ".git").exists():
            skipped.add(repo)
            continue
        obj = f"{commit}:{path}" if path else f"{commit}^{{commit}}"
        if obj not in cache:
            env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
            result = subprocess.run(["git", "-C", str(repo_dir), "cat-file", "-e", obj],
                                    capture_output=True, env=env)
            cache[obj] = result.returncode == 0
        if not cache[obj]:
            errors.append(f"{md.relative_to(ROOT)}: unresolved evidence {repo}@{obj}")


def main(argv):
    errors, skipped, cache = [], set(), {}
    skill_dirs = [p.parent for p in SKILLS.glob("*/SKILL.md")]
    if not skill_dirs:
        errors.append("no skills/*/SKILL.md found")
    for skill_dir in skill_dirs:
        check_frontmatter(skill_dir, errors)
        for md in sorted(skill_dir.rglob("*.md")):
            check_links(md, skill_dir, errors)
            if "--no-evidence" not in argv:
                check_evidence(md, cache, errors, skipped)
    for error in errors:
        print("ERROR", error)
    if skipped:
        print("skipped (repository not present locally):", ", ".join(sorted(skipped)))
    print(f"{len(skill_dirs)} skill(s), {len(cache)} evidence object(s) checked, {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
