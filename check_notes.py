"""Check release notes inside the archive that will actually ship."""
import argparse
import datetime
import re
import sys
import tarfile
from pathlib import Path, PurePosixPath

LIMIT = 4 * 1024 * 1024
HEADING = re.compile(r"^ {0,3}##[ \t]+\[v?(\d+\.\d+\.\d+(?:[-+][\w.+-]+)?)\](.*)$")
LINK = re.compile(r"^ {0,3}\[(v?\d+\.\d+\.[^]\s]+|Unreleased)\]:\s*<?([^>\s]+)", re.I)
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")


def audit(text, expected):
    versions, references, findings = {}, {}, []
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        boundary = FENCE.match(line)
        if fence:
            if (boundary and boundary[1][0] == fence[0] and
                    len(boundary[1]) >= len(fence) and not boundary[2].strip()):
                fence = None
            continue
        if boundary:
            fence = boundary[1]
            continue
        heading = HEADING.match(line)
        if heading:
            version, suffix = heading.groups()
            if version in versions:
                findings.append(f"line {number}: duplicate release {version} (first on line {versions[version]})")
            else:
                versions[version] = number
            date = re.fullmatch(r"\s+-\s+(\d{4}-\d{2}-\d{2})(?:\s+\[YANKED\])?\s*", suffix)
            try:
                if not date:
                    raise ValueError
                datetime.date.fromisoformat(date[1])
            except ValueError:
                findings.append(f"line {number}: release {version} has no valid ISO date")
        link = LINK.match(line)
        if link:
            label, url = link.groups()
            key = label.lower().removeprefix("v")
            if key in references:
                findings.append(f"line {number}: duplicate reference {label} (first on line {references[key]})")
            else:
                references[key] = number
            _, separator, compare = url.partition("/compare/")
            left, dots, right = compare.split("?", 1)[0].split("#", 1)[0].partition("...")
            if separator and dots and left and left == right:
                findings.append(f"line {number}: {label} compares the same ref {left}")
    for version in dict.fromkeys(expected):
        if version not in versions:
            findings.append(f"required release {version} is missing")
    return findings


def read_packaged(path, member):
    with tarfile.open(path, "r|gz") as archive:
        match = None
        for entry in archive:
            if entry.name.removeprefix("./") != member:
                continue
            if match is not None:
                raise ValueError(f"ambiguous archive member: {member}")
            if not entry.isfile() or entry.size > LIMIT:
                raise ValueError(f"changelog must be a regular file under {LIMIT} bytes")
            with archive.extractfile(entry) as stream:
                match = stream.read(LIMIT + 1).decode("utf-8-sig")
        if match is None:
            raise ValueError(f"archive member not found: {member}")
        return match


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help=".crate or .tar.gz")
    parser.add_argument("--member", required=True, help="exact archive path, e.g. project-1.2.0/CHANGELOG.md")
    parser.add_argument("--require", action="append", required=True, help="required release version, repeatable")
    args = parser.parse_args()
    p = PurePosixPath(args.member)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        parser.error("--member must be a relative archive path")
    member = p.as_posix()
    try:
        notes = read_packaged(args.archive, member)
    except (OSError, ValueError, EOFError, tarfile.TarError) as exc:
        print(f"cannot read packaged changelog: {exc}", file=sys.stderr)
        return 2
    problems = audit(notes, args.require)
    for problem in problems:
        print(f"{member}: {problem}")
    if not problems:
        print(f"{member}: release notes contract satisfied")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())

