"""Validate the source changelog for a tagged release; leave manual builds alone."""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

VERSION = r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?"
RELEASE = re.compile(rf"({VERSION})\s+-\s+([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}})")
SECTION = re.compile(r"^ {0,3}##[ \t]+(.+?)[ \t]*$")
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")
LABEL = re.compile(r"^ {0,3}(?:#{3,6}(?:[ \t]|$)|\[[^\]]+\]:)")


def sections(text):
    result = []
    fence = None
    in_comment = False
    for number, original in enumerate(text.splitlines(), 1):
        if fence:
            boundary = FENCE.match(original)
            if boundary and boundary[1][0] == fence[0] and len(boundary[1]) >= len(fence) and not boundary[2].strip():
                fence = None
            elif result and original.strip():
                result[-1][2].append(original)
            continue
        remaining = original
        line = ""
        while remaining:
            if in_comment:
                _, end, remaining = remaining.partition("-->")
                if not end:
                    break
                in_comment = False
            else:
                before, start, remaining = remaining.partition("<!--")
                line += before
                in_comment = bool(start)
        boundary = FENCE.match(line)
        if boundary:
            fence = boundary[1]
            continue
        heading = SECTION.match(line)
        if heading:
            result.append((number, heading[1], []))
        elif result and line.strip():
            result[-1][2].append(line)
    return result


def validate(text, version):
    entries = sections(text)
    if not entries or entries[0][1] != "Unreleased":
        return "expected first section to be ## Unreleased"
    if entries[0][2]:
        return f"line {entries[0][0]}: Unreleased must be empty for a tagged release"
    if len(entries) < 2:
        return f"missing release section for {version}"
    line, heading, body = entries[1]
    match = RELEASE.fullmatch(heading)
    if not match:
        return f"line {line}: expected ## {version} - YYYY-MM-DD"
    found, date = match.groups()
    if found != version:
        return f"line {line}: found {found}, expected {version} from the package manifest"
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        return f"line {line}: release {version} needs a valid ISO date"
    if not any(not LABEL.match(note) for note in body):
        return f"line {line}: release {version} contains no notes"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="package.json with a version")
    parser.add_argument("changelog", type=Path)
    parser.add_argument("--mode", choices=("tag", "manual"), default="tag")
    args = parser.parse_args()
    if args.mode == "manual":
        print("manual build: tagged-release notes check skipped")
        return 0
    try:
        package = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        version = package.get("version") if isinstance(package, dict) else None
        if not isinstance(version, str) or not re.fullmatch(VERSION, version):
            raise ValueError("expected a release version in package.json")
        notes = args.changelog.read_text(encoding="utf-8-sig")
    except (OSError, ValueError) as exc:
        print(f"cannot validate release inputs: {exc}", file=sys.stderr)
        return 2
    problem = validate(notes, version)
    if problem:
        print(f"{args.changelog}: {problem}", file=sys.stderr)
        return 1
    print(f"{args.changelog}: notes ready for {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
