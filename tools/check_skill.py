"""Check the matching-decompilation skill: frontmatter, local links, registry and pinned evidence refs.

Usage: python tools/check_skill.py [--no-evidence | --review [TOPIC]]

Evidence references have the form ``repo@commit:path`` (or ``repo@commit`` for a pin). Each is
resolved read-only with ``git cat-file`` in the sibling repository ``../repo``. Missing siblings
are reported separately. Review compares file content against committed local HEADs.
A difference is a prompt for investigation. Pinned revisions are never updated automatically.
"""
import argparse
from collections import defaultdict
import importlib.util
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
REF_RE = re.compile(r"\b([A-Za-z0-9_]+)@([0-9a-f]{7,40})(?::([^\s`)|,;\"]+))?")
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


def check_registry(skill_dir, errors):
    """Run the registry's own schema check. Return its files, whose refs are then checked like any other."""
    script, data = skill_dir / "scripts" / "registry.py", skill_dir / "registry"
    if not data.is_dir():
        return []
    spec = importlib.util.spec_from_file_location("registry", script)
    registry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(registry)
    try:
        errors.extend(registry.problems(registry.load(data)))
    except (OSError, ValueError) as e:
        errors.append(f"{data}: {e}")
    return sorted(data.glob("*.toml"))


def git(repo, *args, data=None):
    """Only inspect local objects, even for a partial clone."""
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    return subprocess.run(["git", "-C", str(repo), *args], input=data, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env)


def review_evidence(refs, errors, skipped, review=False, parent=None):
    """Resolve each (repository, revision, path) once. A changed file prompts review only."""
    parent = ROOT.parent if parent is None else parent
    checked = 0
    compared = 0
    changes = []
    for repo, pins in sorted(refs.items()):
        directory = parent / repo
        if not (directory / ".git").exists():
            skipped.add(repo)
            continue
        objects = {f"{rev}^{{commit}}" for rev, path in pins}
        objects.update(f"{rev}:{path}" for rev, path in pins if path)
        if review:
            objects.add("HEAD^{commit}")
            objects.update("HEAD:" + path for rev, path in pins if path)
        ordered = sorted(objects)
        result = git(directory, "cat-file", "--batch-check", data="\n".join(ordered) + "\n")
        rows = result.stdout.splitlines()
        if result.returncode or len(rows) != len(ordered):
            errors.append(f"{repo}: could not read Git objects ({result.stderr.strip()})")
            continue
        # --batch-check reports missing or ambiguous objects as '<expression> missing', etc.
        found = {}
        for expression, row in zip(ordered, rows):
            fields = row.split()
            if len(fields) == 3 and fields[1] in ("commit", "blob", "tree") and fields[2].isdigit():
                found[expression] = fields[0]
        head = found.get("HEAD^{commit}")
        if review and not head:
            errors.append(f"{repo}: cannot resolve HEAD")
        ancestry = {}
        for (rev, path), locations in sorted(pins.items()):
            commit = found.get(f"{rev}^{{commit}}")
            pinned = found.get(f"{rev}:{path}") if path else commit
            label = f"{repo}@{rev}" + (f":{path}" if path else "")
            if not commit or not pinned:
                errors.append(f"{', '.join(sorted(locations))}: unresolved evidence {label}")
                continue
            checked += 1
            if not (review and head and path):
                continue
            compared += 1
            current = found.get("HEAD:" + path)
            if current == pinned:
                continue
            if commit not in ancestry:
                ancestry[commit] = git(directory, "merge-base", "--is-ancestor", commit, head).returncode
            status = ancestry[commit]
            if status not in (0, 1):
                errors.append(f"{label}: cannot check ancestry")
                continue
            reason = "changed" if current else "absent"
            if status == 1:
                reason += ", pin outside HEAD history"
            changes.append(f"{reason}: {label} vs {head[:12]} ({', '.join(sorted(locations))})")
    if review:
        for line in changes:
            print(line)
        print(f"{compared} pinned paths compared to local HEADs, {len(changes)} differences for review")
    return checked


def matching_sections(text, query):
    """Search the authored guide directly so there is no second index to maintain."""
    pattern = re.compile(r"(?<![a-z0-9])" + re.escape(query) + r"(?![a-z0-9])", re.I)
    return [s.strip() for s in re.split(r"(?m)(?=^## )", text)
            if s.startswith("## ") and pattern.search(s)]


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--no-evidence", action="store_true", help="check the skill without siblings")
    mode.add_argument("--review", nargs="?", const="", metavar="TOPIC",
                      help="compare pinned paths to local HEADs, optionally within one reuse topic")
    args = parser.parse_args(argv)
    errors, skipped = [], set()
    refs = defaultdict(lambda: defaultdict(set))
    skill_dirs = [p.parent for p in SKILLS.glob("*/SKILL.md")]
    if not skill_dirs:
        errors.append("no skills/*/SKILL.md found")
    matched = False
    for skill_dir in skill_dirs:
        check_frontmatter(skill_dir, errors)
        for md in [*sorted(skill_dir.rglob("*.md")), *check_registry(skill_dir, errors)]:
            if md.suffix == ".md":
                check_links(md, skill_dir, errors)
            if args.no_evidence:
                continue
            text = md.read_text(encoding="utf-8")
            if args.review:
                if md != skill_dir / "references" / "reuse.md":
                    continue
                text = "\n\n".join(matching_sections(text, args.review))
                if text:
                    matched = True
                    print(text, "\n")
            for repo, rev, path in REF_RE.findall(text):
                refs[repo][rev, path].add(str(md.relative_to(skill_dir)))
    if args.review and not matched:
        errors.append(f"no reuse topic matches {args.review!r}. See references/reuse.md")
    checked = review_evidence(refs, errors, skipped, review=args.review is not None)
    for error in errors:
        print("ERROR", error)
    if skipped:
        print("skipped (repository not present locally):", ", ".join(sorted(skipped)))
    print(f"{len(skill_dirs)} skill(s), {checked} evidence reference(s) checked, {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
