"""Find equal search keys that hide different results in existing JSON Lines logs.

Supply paths to fields using dots between object keys. Groups reuse the original
line numbers. This diagnostic never ranks results or awards a match.
"""
import argparse
import json
import sys
from contextlib import nullcontext


def field(record, path):
    value = record
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise ValueError(f"missing field {path}")
        value = value[part]
    if value is None:
        raise ValueError(f"null field {path}")
    return value


def key(value):
    # Preserve list order and distinguish booleans from integers.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def audit(lines, by, compare, where=None):
    """Return conflicts and counts. Keep one example per distinct result."""
    groups = {}
    selected = excluded = 0
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
            if where and field(row, where[0]) != where[1]:
                excluded += 1
                continue
            group = key([field(row, name) for name in by])
            result = key([field(row, name) for name in compare])
        except ValueError as exc:
            raise ValueError(f"line {number}: {exc}") from exc
        selected += 1
        groups.setdefault(group, {}).setdefault(result, number)
    if not selected:
        raise ValueError("no records selected")

    conflicts = []
    for outcomes in groups.values():
        if len(outcomes) < 2:
            continue
        columns = zip(*(json.loads(value) for value in outcomes))
        changed = [name for name, values in zip(compare, columns)
                   if len({key(value) for value in values}) > 1]
        conflicts.append({"example_lines": list(outcomes.values()), "different": changed})
    return {"selected": selected, "excluded": excluded, "groups": len(groups),
            "conflicts": conflicts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", help="UTF-8 JSON Lines file, or - for stdin")
    parser.add_argument("--by", nargs="+", required=True, help="context, target and search key fields")
    parser.add_argument("--compare", nargs="+", required=True, help="independent outcome fields")
    parser.add_argument("--where", nargs=2, metavar=("FIELD", "STRING"),
                        help="include only records with this string value")
    args = parser.parse_args()
    try:
        with (nullcontext(sys.stdin) if args.log == "-" else
              open(args.log, encoding="utf-8-sig")) as lines:
            report = audit(lines, args.by, args.compare, args.where)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
