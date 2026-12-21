"""Query the tooling registry: which tool, for which target, how proven, what was already tried.

  python registry.py families
  python registry.py find [TEXT] [--family F] [--status S] [--for compiler:msvc-5 format:coff ...]
  python registry.py show ID
  python registry.py tried [TEXT]          ideas that failed, were inconclusive or were overturned
  python registry.py backlog [REPO]        improvements that exist in one project and are missing in another
  python registry.py drift [REPO]          what reviewed repositories committed since their last review

The data is authored by hand in ../registry/*.toml. Nothing here writes, fetches, or runs a project's code.
--for takes target facts as DIMENSION:VALUE. An entry that does not name a dimension is independent of it.
A value may carry a version after a dash: `watcom` covers every Watcom, `watcom-10.6` only that release.
"""
import argparse
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve()
DATA = HERE.parent.parent / "registry"
REPOSITORY = HERE.parents[3]
SIBLINGS = HERE.parents[4]
DIMENSIONS = ("language", "arch", "format", "compiler")
STATUS = ("recommended", "validated", "experimental", "superseded")
OUTCOME = ("failed", "inconclusive", "void", "overturned")
TOOL_KEYS = {"id", "family", "status", "what", "refs", "external", "tests", "evidence", "limits",
             "control", "combine", "by", *DIMENSIONS}
TRIED_KEYS = {"id", "idea", "scope", "result", "outcome", "refs", "external", "retry_if"}
BACKLOG_KEYS = {"id", "what", "source", "missing_in", "checked", "risk"}
REPO_KEYS = {"name", "reviewed", "date", "state", "target", "tooling", "note", "at"}
REF = re.compile(r"^([A-Za-z0-9_]+)@([0-9a-f]{7,40}):(\S+)$")
SHARED = re.compile(r"^(matchkit|tests|tools)/\S+$")                  # a file of the repository that holds this skill
EXTERNAL = re.compile(r"^https://github\.com/[^/]+/[^/]+/(blob|tree)/[0-9a-f]{40}(/\S*)?$")


def load(data=DATA):
    out = {}
    for name in ("tools", "tried", "backlog", "repos"):
        with open(data / f"{name}.toml", "rb") as f:
            out[name] = tomllib.load(f).get(name, [])
    return out


def problems(reg):
    """Schema errors. Whether the pins resolve is checked by tools/check_skill.py."""
    errors, seen = [], set()

    def need(kind, row, allowed, required):
        label = f"{kind} {row.get('id') or row.get('name') or row}"
        errors.extend(f"{label}: unknown field {k!r}" for k in row if k not in allowed)
        errors.extend(f"{label}: missing {k!r}" for k in required if not row.get(k))
        key = (kind, row.get("id") or row.get("name"))
        if key in seen:
            errors.append(f"{label}: duplicate id")
        seen.add(key)
        for ref in [*row.get("refs", []), *row.get("tests", []), *([row["source"]] if "source" in row else [])]:
            if SHARED.match(ref):
                if (REPOSITORY / "matchkit").exists() and not (REPOSITORY / ref).exists():
                    errors.append(f"{label}: {ref} does not exist")
            elif not REF.match(ref) and not (kind == "backlog" and EXTERNAL.match(ref)):
                errors.append(f"{label}: {ref!r} is neither repo@commit:path nor a shared file")
        for url in row.get("external", []):
            if not EXTERNAL.match(url):
                errors.append(f"{label}: {url!r} is not a GitHub link pinned to a full commit")
        if kind in ("tool", "tried") and not (row.get("refs") or row.get("external")):
            errors.append(f"{label}: needs 'refs' or 'external'")
        return label

    for row in reg["tools"]:
        label = need("tool", row, TOOL_KEYS, ("id", "family", "status", "what", "limits", "control"))
        if row.get("status") not in STATUS:
            errors.append(f"{label}: status must be one of {', '.join(STATUS)}")
        if row.get("status") == "superseded" and not row.get("by"):
            errors.append(f"{label}: superseded needs 'by'")
        if row.get("status") == "recommended" and not (row.get("evidence") and row.get("tests")):
            errors.append(f"{label}: recommended needs 'evidence' and 'tests'")
    ids = {row.get("id") for row in reg["tools"]}
    for row in reg["tools"]:
        if row.get("by") and row["by"] not in ids:
            errors.append(f"tool {row['id']}: 'by' names unknown tool {row['by']!r}")
    for row in reg["tried"]:
        label = need("tried", row, TRIED_KEYS, ("id", "idea", "scope", "result", "outcome"))
        if row.get("outcome") not in OUTCOME:
            errors.append(f"{label}: outcome must be one of {', '.join(OUTCOME)}")
    for row in reg["backlog"]:
        need("backlog", row, BACKLOG_KEYS, ("id", "what", "source", "missing_in", "checked"))
    for row in reg["repos"]:
        need("repo", row, REPO_KEYS, ("name", "reviewed", "date", "state", "target"))
    return errors


def fit(row, facts):
    """0 fits, 1 another version of the same family, 2 needs a port."""
    worst = 0
    for dimension, value in facts:
        have = row.get(dimension, [])
        if not have:
            continue
        if any(value == h or value.startswith(h + "-") or h.startswith(value + "-") for h in have):
            continue
        family = value.split("-")[0]
        worst = max(worst, 1 if any(h.split("-")[0] == family for h in have) else 2)
    return worst


def matches(row, text):
    if not text:
        return True
    hay = " ".join(str(v) for v in row.values()).lower()
    return all(word in hay for word in text.lower().split())


def line(row):
    scope = " ".join(f"{d}:{','.join(row[d])}" for d in DIMENSIONS if row.get(d)) or "independent"
    return f"{row['id']}  [{row['status']}]  {row['family']}  ({scope})\n    {row['what']}"


def detail(row):
    return "\n".join(f"{k}: " + ("\n  ".join(["", *v]) if isinstance(v, list) else str(v)) for k, v in row.items())


def git(repo, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return r.stdout if r.returncode == 0 else None


def drift(reg, only, root):
    """Commits since the last review, and the pinned or new tool files they touched."""
    quiet = True
    pinned = {}
    for row in [*reg["tools"], *reg["tried"]]:
        for ref in [*row.get("refs", []), *row.get("tests", [])]:
            if SHARED.match(ref):
                continue
            repo, _, path = REF.match(ref).groups()
            pinned.setdefault(repo, {}).setdefault(path, set()).add(row["id"])
    for repo in reg["repos"]:
        name, rev, tip = repo["name"], repo["reviewed"], repo.get("at", "HEAD")
        if only and name != only:
            continue
        where = root / name
        if not (where / ".git").exists():
            print(f"{name}: not present locally")
            quiet = False
            continue
        log = git(where, "log", "--format=%h %cs %s", f"{rev}..{tip}")
        if log is None:
            print(f"{name}: {rev} or {tip} is not in this checkout")
            quiet = False
            continue
        commits = log.splitlines()
        if not commits:
            if only:
                print(f"{name}: nothing new since {rev}")
                quiet = False
            continue
        changed = [l.split("\t") for l in (git(where, "diff", "--name-status", "--no-renames", rev, tip) or "").splitlines()]
        tools = [(s, p) for s, p in changed if p.endswith((".py", ".ps1")) or p.startswith("docs/") or "handoff" in p.lower()]
        touched = [(s, p) for s, p in changed if p in pinned.get(name, {})]
        quiet = False
        print(f"{name}: {len(commits)} commits since {rev} ({repo['date']}), "
              f"{len(touched)} registry files changed, {len(tools)} tool or doc files changed")
        for s, p in touched:
            print(f"  {s} {p}  <- {', '.join(sorted(pinned[name][p]))}")
        if only:
            for s, p in tools:
                if (s, p) not in touched:
                    print(f"  {s} {p}")
            for c in commits:
                print("  ", c)
    if quiet:
        print("no new commits in any repository since its last review")


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("families", "find", "show", "tried", "backlog", "drift", "check"))
    parser.add_argument("text", nargs="*")
    parser.add_argument("--family")
    parser.add_argument("--status", choices=STATUS)
    parser.add_argument("--for", dest="facts", nargs="+", default=[], metavar="DIM:VALUE")
    parser.add_argument("--root", type=Path, default=SIBLINGS, help="directory that holds the sibling repositories")
    args = parser.parse_args(argv)
    facts = [tuple(f.split(":", 1)) for f in args.facts]
    if any(len(f) != 2 or f[0] not in DIMENSIONS for f in facts):
        parser.error("--for takes " + ", ".join(d + ":VALUE" for d in DIMENSIONS))
    reg, text = load(), " ".join(args.text)
    if args.command == "check":
        errors = problems(reg)
        print("\n".join(errors) or ", ".join(f"{len(v)} {k}" for k, v in reg.items()))
        return 1 if errors else 0
    if args.command == "families":
        count = {}
        for row in reg["tools"]:
            count.setdefault(row["family"], []).append(row)
        for family, rows in sorted(count.items()):
            best = [r["id"] for r in rows if r["status"] == "recommended"]
            print(f"{family}: {len(rows)} entries" + (f", start with {', '.join(best)}" if best else ", no recommendation yet"))
        return 0
    if args.command == "show":
        rows = [r for k in ("tools", "tried", "backlog") for r in reg[k] if r["id"] == text]
        print("\n\n".join(detail(r) for r in rows) or f"no entry {text!r}")
        return 0 if rows else 1
    if args.command == "drift":
        drift(reg, text, args.root)
        return 0
    if args.command == "tried":
        rows = [r for r in reg["tried"] if matches(r, text)]
        for r in rows:
            print(f"{r['id']}  [{r['outcome']}]  {r['idea']}\n    scope: {r['scope']}\n    result: {r['result']}"
                  + (f"\n    retry if: {r['retry_if']}" if r.get("retry_if") else ""))
        return 0 if rows else 1
    if args.command == "backlog":
        rows = [r for r in reg["backlog"] if not text or text in r["missing_in"] or matches(r, text)]
        for r in rows:
            print(f"{r['id']}  -> {', '.join(r['missing_in'])}\n    {r['what']}\n    from {r['source']} ({r['checked']})")
        return 0 if rows else 1
    rows = [r for r in reg["tools"] if matches(r, text) and (not args.family or r["family"] == args.family)
            and (not args.status or r["status"] == args.status)]
    rows.sort(key=lambda r: (fit(r, facts), STATUS.index(r["status"]), r["family"], r["id"]))
    heading = {0: "Fits the stated target", 1: "Other version of the same toolchain or format: re-validate", 2: "Needs a port"}
    last = None
    for r in rows:
        level = fit(r, facts)
        if facts and level != last:
            print(f"== {heading[level]}")
            last = level
        print(line(r))
    return 0 if rows else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
