"""Check one version source and produce a local Keep a Changelog preview."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys

from governance import TEMPLATES, local, require, text, unique

CATEGORIES = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
NUMBER = r"(0|[1-9][0-9]*)"
IDENTIFIERS = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
SEMVER = re.compile(r"\.".join([NUMBER] * 3) + rf"(?:-({IDENTIFIERS}))?(?:\+{IDENTIFIERS})?")


def precedence(version):
    match = SEMVER.fullmatch(version)
    require(match, f"invalid SemVer: {version}")
    major, minor, patch, pre = match.groups()
    parts = []
    if pre:
        for item in pre.split("."):
            if item.isdigit():
                require(item == "0" or not item.startswith("0"), f"invalid prerelease: {pre}")
                parts.append((0, int(item)))
            else:
                parts.append((1, item))
    return int(major), int(minor), int(patch), pre is None, parts


def cargo_version(source, table):
    try:
        import tomllib
    except ImportError:
        # Python 3.10 supports conventional, single-line Cargo package versions.
        section = None
        values = []
        for raw in source.splitlines():
            line = raw.split("#", 1)[0].strip()
            require('"' * 3 not in line and "'" * 3 not in line, "multiline TOML requires Python 3.11+")
            if line.startswith("["):
                section = line
            elif section == f"[{table}]" and re.match(r"version\s*=", line):
                match = re.fullmatch(r"version\s*=\s*(['\"])([^'\"]+)\1", line)
                require(match, "expected literal Cargo version")
                values.append(match.group(2))
        require(len(values) == 1, f"expected one [{table}] version")
        return values[0]
    data = tomllib.loads(source)
    for key in table.split("."):
        require(isinstance(data, dict) and key in data, f"missing Cargo table: {table}")
        data = data[key]
    require(isinstance(data, dict), "invalid Cargo table")
    return data.get("version")


def read_version(root, name, table):
    path = local(root, name)
    source = path.read_text(encoding="utf-8-sig")
    if path.suffix == ".json":
        data = json.loads(source, object_pairs_hook=unique)
        require(isinstance(data, dict), "expected a JSON object")
        value = data.get("version")
    elif path.suffix == ".toml":
        value = cargo_version(source, table)
    else:
        value = source.strip()
    require(text(value), f"missing literal version in {name}")
    precedence(value)
    return value


def visible_lines(source):
    """Ignore comments outside code spans, keeping each list item on its own line."""
    comment = False
    for raw in source.splitlines():
        visible = []
        position = 0
        while position < len(raw):
            if comment:
                end = raw.find("-->", position)
                if end < 0:
                    break
                position = end + 3
                comment = False
                continue
            # Consume escaped punctuation in pairs before recognizing delimiters.
            # Preserve the Markdown spelling for preview and exact entry matching.
            token = re.search(r"\\[\\`<]|`+|<!--", raw[position:])
            if token is None:
                visible.append(raw[position:])
                break
            start = position + token.start()
            visible.append(raw[position:start])
            position += token.end()
            if token.group().startswith("\\"):
                visible.append(token.group())
                continue
            if token.group() == "<!--":
                comment = True
                continue
            closing = re.compile(r"(?<!`)" + token.group() + r"(?!`)").search(raw, position)
            if closing:
                position = closing.end()
            visible.append(raw[start:position])
        yield "".join(visible)
    require(not comment, "unclosed HTML comment")


def parse(source):
    sections = {}
    previous = None
    previous_date = None
    current = None
    category = None
    for line in visible_lines(source):
        line = line.strip()
        if line.startswith("## "):
            if not sections:
                require(line == "## [Unreleased]", "first section must be [Unreleased]")
                current = "Unreleased"
            else:
                heading = re.fullmatch(r"## \[([^\]]+)\] - ([0-9]{4}-[0-9]{2}-[0-9]{2})", line)
                require(heading, f"invalid release heading: {line}")
                current, stamp = heading.groups()
                key = precedence(current)
                released = date.fromisoformat(stamp)
                require(previous is None or key < previous, f"duplicate or out-of-order version: {current}")
                require(previous_date is None or released <= previous_date, f"out-of-order date: {stamp}")
                previous, previous_date = key, released
            sections[current] = {}
            category = None
        elif line.startswith("### "):
            category = line[4:]
            require(current and category in CATEGORIES and category not in sections[current],
                    f"invalid or duplicate category: {category}")
            sections[current][category] = []
        elif current and line and not re.fullmatch(r"\[[^\]]+\]:\s+.+", line):
            require(category and re.fullmatch(r"[-*+]\s+\S.*", line), f"expected categorized bullet: {line}")
            sections[current][category].append(line[2:].strip())
    require(sections, "missing [Unreleased]")
    for version, changes in sections.items():
        if version != "Unreleased":
            require(any(changes.values()), f"empty release: {version}")
    return sections


def verify(args, content, version):
    sections = parse(content)
    pending = sections.pop("Unreleased")
    latest = next(iter(sections), None)
    if args.phase == "release":
        require(latest == version, f"latest release {latest} must match source {version}")
        require(not any(pending.values()), "move pending changes into the release before preview")
        selected = sections[version]
    else:
        require(not latest or precedence(version) > precedence(latest), "development target must exceed latest release")
        selected = pending
    if args.impact == "visible":
        require(args.entry, "visible change needs --entry")
    for entry in args.entry:
        require(text(entry) and any(entry in items for items in selected.values()),
                f"missing changelog entry: {entry}")
    if args.impact == "internal":
        require(text(args.reason), "internal exemption needs --reason")
    if args.action == "preview":
        require(any(selected.values()), "empty preview")
        lines = [f"# {version} (preview)"]
        for category in CATEGORIES:
            if selected.get(category):
                lines.extend(["", f"## {category}", ""])
                lines.extend(f"- {item}" for item in selected[category])
        return "\n".join(lines)
    return json.dumps({"version": version, "phase": args.phase, "latest": latest,
                       "impact": args.impact, "reason": args.reason}, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "check", "preview"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--source", action="append", required=True)
    parser.add_argument("--cargo-table", choices=("package", "workspace.package"), default="package")
    parser.add_argument("--phase", choices=("development", "release"), default="development")
    parser.add_argument("--impact", choices=("visible", "internal"))
    parser.add_argument("--entry", action="append", default=[])
    parser.add_argument("--reason")
    args = parser.parse_args()
    try:
        require(len(args.source) == 1, "select exactly one --source")
        root = args.root.resolve(strict=True)
        version = read_version(root, args.source[0], args.cargo_table)
        path = local(root, "CHANGELOG.md")
        create = args.action == "init" and not path.exists()
        content = (TEMPLATES / path.name if create else path).read_text(encoding="utf-8-sig")
        result = verify(args, content, version)
        if create:
            with path.open("x", encoding="utf-8") as stream:
                stream.write(content)
        print(result)
    except (OSError, RuntimeError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
