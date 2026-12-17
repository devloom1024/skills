#!/usr/bin/env python3
"""Read-only documentation checks; Python 3.10+, standard library only."""
import argparse
import fnmatch
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from urllib.parse import unquote


EXCLUDED = {
    ".git", ".cache", "node_modules", "vendor", ".venv", "venv",
    "__pycache__", "dist", "build", "target", "coverage", ".generated",
}
# Agent Notes and installed Skill packages (.<host>/skills) have their own templates, lifecycles, and validators.
EXCLUDED_PATHS = {
    ".agents/notes",
    ".agents/skills",
    ".agent/skills",
    ".claude/skills",
    ".codex/skills",
    ".cursor/skills",
    ".gemini/skills",
    ".github/skills",
    ".opencode/skills",
    ".windsurf/skills",
}
SKILL_INSTALL_DIR_RE = re.compile(r"\.[A-Za-z0-9_-]+/skills\Z")
DEFAULTS = {
    "required_files": ["AGENTS.md", "docs/AGENTS.md"], "exclude": [], "budgets": {},
    "domains": [], "generated_blocks": [],
}
MARKDOWN = (".md", ".markdown")
PLACEHOLDER_RE = re.compile(
    r"\{\{[^{}\n]+\}\}"
    r"|待填写"
    r"|^\s*(?:[-*+>]|\d+\.)?\s*(?:TODO|TBD)(?:\b|$)"
    r"|\b(?:TODO|TBD)\s*[:(]"
    r"|\[\s*(?:TODO|TBD)[^\]]*\]"
    r"|\|\s*(?:TODO|TBD)\s*\|"
)


def safe_relative(value):
    """Accept only nonempty project-relative paths without parent traversal."""
    return (isinstance(value, str) and bool(value.strip()) and value != "."
            and str(PurePosixPath(value)) == value and "\\" not in value
            and not PurePosixPath(value).is_absolute() and ".." not in PurePosixPath(value).parts
            and not re.match(r"^[A-Za-z]:", value))


def _matches_exclude(candidate, pattern):
    if fnmatch.fnmatchcase(candidate, pattern):
        return True
    if pattern.endswith("/**"):
        return fnmatch.fnmatchcase(candidate, pattern.removesuffix("/**"))
    return False


def validate_ownership(config):
    if not isinstance(config["domains"], list) or not isinstance(config["generated_blocks"], list):
        raise ValueError("domains and generated_blocks must be lists")
    names, sources = set(), set()
    directories, files = set(), set()
    for domain in config["domains"]:
        if not isinstance(domain, dict) or set(domain) not in ({"name", "directory"}, {"name", "file"}):
            raise ValueError("each domain needs a name and either directory or file")
        name = domain["name"]
        if not isinstance(name, str) or not name.strip() or name != name.strip() or name in names:
            raise ValueError(f"invalid or duplicate domain name: {name!r}")
        names.add(name)
        path = domain.get("directory", domain.get("file"))
        if not safe_relative(path) or "\0" in path or ignored(path, config):
            raise ValueError(f"invalid or excluded domain path: {path!r}")
        target = PurePosixPath(path)
        if any(target.is_relative_to(other) or other.is_relative_to(target) for other in directories | files):
            raise ValueError(f"overlapping domain paths at {path}")
        if "directory" in domain:
            directories.add(target)
        else:
            files.add(target)
            if target.suffix.lower() not in MARKDOWN:
                sources.add(name)

    for block in config["generated_blocks"]:
        if not isinstance(block, dict) or set(block) != {"source", "page", "start", "end"}:
            raise ValueError("each generated block needs source, page, start and end")
        if not isinstance(block["source"], str) or block["source"] not in sources:
            raise ValueError("generated block source must name a non-Markdown file domain")
        page = block["page"]
        if (not safe_relative(page) or "\0" in page or PurePosixPath(page).suffix.lower() not in MARKDOWN
                or ignored(page, config)):
            raise ValueError(f"invalid or excluded Markdown page: {page!r}")
        target = PurePosixPath(page)
        if target not in files and directories.isdisjoint(target.parents):
            raise ValueError(f"expected a mapped, non-excluded Markdown page: {page!r}")
        for marker in (block["start"], block["end"]):
            if not isinstance(marker, str) or not marker.strip() or marker.splitlines() != [marker]:
                raise ValueError("generated block markers must be nonempty single lines")
        if block["start"] == block["end"]:
            raise ValueError("generated block markers must be distinct")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate configuration key: {key}")
        result[key] = value
    return result


def load_config(root, filename):
    config = dict(DEFAULTS)
    if filename:
        path = Path(filename)
        if not path.is_absolute():
            path = root / path
        supplied = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        if not isinstance(supplied, dict) or set(supplied) - set(DEFAULTS):
            raise ValueError("configuration must be an object with known keys only")
        config.update(supplied)
    for key in ("required_files", "exclude"):
        if not isinstance(config[key], list) or not all(safe_relative(v) for v in config[key]):
            raise ValueError(f"{key} must contain project-relative paths or patterns")
    if not isinstance(config["budgets"], dict):
        raise ValueError("budgets must be an object")
    for path, item in config["budgets"].items():
        if (not safe_relative(path) or PurePosixPath(path).suffix.lower() not in MARKDOWN
                or not isinstance(item, dict) or set(item) != {"max", "metric"}
                or type(item["max"]) is not int or item["max"] < 1
                or item["metric"] not in ("words", "mixed")):
            raise ValueError("budget needs a canonical relative Markdown file, positive integer max, and words/mixed metric")
    for path in config["required_files"] + list(config["budgets"]):
        if ignored(path, config):
            raise ValueError(f"required or budgeted file is excluded: {path}")
    validate_ownership(config)
    return config


def ignored(relative, config):
    parts = PurePosixPath(relative).parts
    ancestors = ["/".join(parts[:end]) for end in range(1, len(parts) + 1)]
    return (
        any(part in EXCLUDED for part in parts)
        or any(path in EXCLUDED_PATHS or SKILL_INSTALL_DIR_RE.fullmatch(path) for path in ancestors)
        or any(_matches_exclude(candidate, pattern) for pattern in config["exclude"] for candidate in ancestors)
    )


def directory_link(path):
    """Do not walk directory symlinks or Windows reparse points (including junctions)."""
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0)
                                            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _leading_columns(line):
    col, idx = 0, 0
    while idx < len(line):
        if line[idx] == " ":
            col += 1
        elif line[idx] == "\t":
            col += 4 - (col % 4)
        else:
            break
        idx += 1
    return col, line[idx:]


def _mask_inline_and_comments(line, in_comment):
    out, idx, length = [], 0, len(line)
    while idx < length:
        if in_comment:
            end = line.find("-->", idx)
            if end < 0:
                break
            idx = end + 3
            in_comment = False
            continue
        next_comment = line.find("<!--", idx)
        next_tick = line.find("`", idx)
        if next_comment < 0 and next_tick < 0:
            out.append(line[idx:])
            break
        if next_comment >= 0 and (next_tick < 0 or next_comment < next_tick):
            out.append(line[idx:next_comment])
            in_comment = True
            idx = next_comment + 4
            continue
        out.append(line[idx:next_tick])
        tick_end = next_tick
        while tick_end < length and line[tick_end] == "`":
            tick_end += 1
        tick_len = tick_end - next_tick
        close = re.search(rf"(?<!`)`{{{tick_len}}}(?!`)", line[tick_end:])
        if close:
            idx = tick_end + close.end()
        else:
            out.append(line[next_tick:tick_end])
            idx = tick_end
    return "".join(out), in_comment


def prose(source):
    """Mask code blocks, inline code, and HTML comments while preserving source line numbers."""
    result, fence = [], None
    in_comment = False
    in_indented_code, code_base_indent = False, 0
    prev_blank = True
    list_stack = []
    for line in source.splitlines():
        col, rest = _leading_columns(line)
        base_indent = list_stack[-1][1] if list_stack else 0
        if fence:
            fence_char, fence_len = fence
            if col <= base_indent + 3 and re.match(rf"^{fence_char}{{{fence_len},}}[ \t]*$", rest):
                fence = None
            result.append("")
            continue
        if in_comment:
            masked, in_comment = _mask_inline_and_comments(line, True)
            result.append(masked)
            if masked.strip():
                prev_blank = False
            continue
        if not rest:
            prev_blank = True
            result.append("")
            continue
        if in_indented_code:
            if col >= code_base_indent + 4:
                result.append("")
                continue
            in_indented_code = False

        is_thematic_break = bool(re.match(r"^([-*_])(?:[ \t]*\1){2,}[ \t]*$", rest))
        list_match = None if is_thematic_break else re.match(r"^([-*+]|\d{1,9}[.)])([ \t]+|$)", rest)
        max_marker_indent = (list_stack[-1][1] + 3) if list_stack else 3
        if list_match and col <= max_marker_indent:
            while list_stack and col < list_stack[-1][0]:
                list_stack.pop()
            if list_stack and col == list_stack[-1][0]:
                list_stack.pop()
            marker_text, sep_spaces = list_match[1], list_match[2]
            space_cols = 1 if not sep_spaces else sum(4 if c == "\t" else 1 for c in sep_spaces)
            list_stack.append((col, col + len(marker_text) + min(space_cols, 4)))
            base_indent = list_stack[-1][1]
        else:
            while list_stack and col < list_stack[-1][1]:
                list_stack.pop()
            base_indent = list_stack[-1][1] if list_stack else 0
            if prev_blank and col >= base_indent + 4:
                in_indented_code = True
                code_base_indent = base_indent
                result.append("")
                continue

        fence_match = re.match(r"^(`{3,}|~{3,})(.*)$", rest) if col <= base_indent + 3 else None
        if fence_match and not (fence_match[1][0] == "`" and "`" in fence_match[2]):
            fence = (fence_match[1][0], len(fence_match[1]))
            prev_blank = False
            result.append("")
            continue

        prev_blank = False
        masked, in_comment = _mask_inline_and_comments(line, False)
        result.append(masked)
    return "\n".join(result)


def destination(raw):
    raw = raw.strip()
    if raw.startswith("<"):
        end = raw.find(">")
        return raw[1:end] if end >= 0 else raw[1:]
    return re.split(r"\s", raw, maxsplit=1)[0] if raw else ""


def links(text):
    """Yield (line, destination, unresolved-reference) for the documented subset."""
    definitions = {}
    for line in text.splitlines():
        match = re.match(r"^ {0,3}\[([^\]]+)\]:\s*(.*)$", line)
        if match:
            definitions[" ".join(match[1].split()).casefold()] = destination(match[2])
    for number, line in enumerate(text.splitlines(), 1):
        if re.match(r"^ {0,3}\[[^\]]+\]:", line):
            continue
        cursor = 0
        while True:
            match = re.search(r"!?\[([^\]\n]*)\](\(|\[([^\]]*)\])?", line[cursor:])
            if not match:
                break
            end = cursor + match.end()
            if match[2] == "(":
                start, depth, angle = end, 1, False
                while end < len(line) and depth:
                    char = line[end]
                    if char == "\\":
                        end += 2
                        continue
                    if char == "<":
                        angle = True
                    elif char == ">":
                        angle = False
                    elif not angle and char == "(":
                        depth += 1
                    elif not angle and char == ")":
                        depth -= 1
                    end += 1
                if depth == 0:
                    yield number, destination(line[start:end - 1]), None
            else:
                key = " ".join((match[3] or match[1]).split()).casefold()
                if key in definitions:
                    yield number, definitions[key], None
                elif match[2] is not None:
                    yield number, "", key
            cursor = end


def count_units(text, metric):
    cjk = r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]"
    if metric == "words":
        return len(text.split())
    return len(re.findall(cjk, text)) + len(re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", re.sub(cjk, " ", text)))


class Audit:
    def __init__(self, root, config):
        self.root, self.config = root, config
        self.findings, self.count, self.operational = [], 0, False
        self.checked = set()

    def add(self, code, message, path="", line=0, severity="error"):
        self.findings.append(dict(severity=severity, code=code, path=path, line=line, message=message))

    def inside(self, path):
        try:
            return path.resolve().is_relative_to(self.root)
        except (OSError, RuntimeError):
            return False

    def check_domains(self):
        # stat follows file symlinks and distinguishes independent case variants.
        owners = {}
        for domain in self.config.get("domains", []):
            if "directory" in domain:
                directory = domain["directory"]
                members = sorted(page for page in self.checked if page.startswith(directory + "/"))
                if not members:
                    self.add("domain-directory", "No Markdown checked under mapped directory", directory)
            else:
                relative = domain["file"]
                path = self.root / relative
                if not self.inside(path) or not path.is_file() or path.resolve() != path:
                    self.add("domain-file", "Expected a regular project file without symlinks", relative)
                    continue
                if path.suffix.lower() in MARKDOWN and relative not in self.checked:
                    self.add("domain-file", "Mapped Markdown was not checked", relative)
                members = [relative]

            for relative in members:
                try:
                    info = (self.root / relative).stat()
                except OSError as error:
                    self.operational = True
                    self.add("read-error", str(error), relative)
                    continue
                identity = (info.st_dev, info.st_ino)
                name = domain["name"]
                owner, original = owners.setdefault(identity, (name, relative))
                if owner != name:
                    self.add("domain-alias", f"Domain {name!r} shares a file with {owner!r}: {original}", relative)

    def check_blocks(self, relative, source):
        blocks = [block for block in self.config["generated_blocks"] if block["page"] == relative]
        if not blocks:
            return
        if (self.root / relative).is_symlink():
            self.add("generated-page", "Generated page must not be a symlink", relative)
            return
        lines = source.splitlines()
        spans = []
        for block in blocks:
            start, end = block["start"], block["end"]
            if lines.count(start) != 1 or lines.count(end) != 1 or lines.index(start) >= lines.index(end):
                self.add("generated-markers", f"Expected one ordered pair {start!r} ... {end!r}", relative)
                continue
            first, last = lines.index(start), lines.index(end)
            if any(first <= right and last >= left for left, right in spans):
                self.add("generated-overlap", "Generated blocks must be disjoint", relative, first + 1)
            spans.append((first, last))

    def check_file(self, path):
        relative = path.relative_to(self.root).as_posix()
        if not self.inside(path):
            self.add("outside-root", "File or symlink resolves outside the project", relative)
            return
        try:
            source = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as error:
            self.operational = True
            self.add("read-error", str(error), relative)
            return
        self.count += 1
        self.checked.add(relative)
        if self.config.get("generated_blocks"):
            self.check_blocks(relative, source)
        budget = self.config["budgets"].get(relative)
        if budget:
            count = count_units(source, budget["metric"])
            if count > budget["max"]:
                self.add("budget", f"{count} {budget['metric']} units exceeds {budget['max']}; relocate, condense, or justify a new ceiling", relative)
        text = prose(source)
        for number, line in enumerate(text.splitlines(), 1):
            if PLACEHOLDER_RE.search(line):
                self.add("placeholder", "Resolve the draft marker or move an actual deferred task to its owner", relative, number)
        for line, target, unresolved in links(text):
            if unresolved:
                self.add("reference-link", f"Undefined reference: {unresolved}", relative, line)
                continue
            if not target or target.startswith(("#", "//")) or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            local = unquote(re.split(r"[?#]", target, maxsplit=1)[0])
            local = re.sub(r"\\([() ])", r"\1", local)
            resolved = self.root / local.lstrip("/") if local.startswith("/") else path.parent / local
            if not self.inside(resolved):
                self.add("outside-root", f"Link escapes project: {target}", relative, line)
            elif not resolved.exists():
                self.add("local-link", f"Missing local target: {target}", relative, line)

    def run(self):
        for relative in self.config["required_files"]:
            path = self.root / relative
            if not path.is_file():
                self.add("required-file", "Required file is missing", relative)
        for relative in self.config["budgets"]:
            if not (self.root / relative).is_file():
                self.add("budget-file", "Budgeted file is missing", relative)

        def walk_error(error):
            self.operational = True
            self.add("read-error", str(error))

        for folder, directories, files in os.walk(self.root, followlinks=False, onerror=walk_error):
            base = Path(folder)
            kept = []
            for directory in sorted(directories):
                path = base / directory
                if ignored(path.relative_to(self.root).as_posix(), self.config):
                    continue
                try:
                    if not directory_link(path):
                        kept.append(directory)
                except OSError as error:
                    walk_error(error)
            directories[:] = kept
            for name in sorted(files):
                path = base / name
                if path.suffix.lower() in MARKDOWN and not ignored(path.relative_to(self.root).as_posix(), self.config):
                    self.check_file(path)
        self.check_domains()
        for page in sorted({block["page"] for block in self.config.get("generated_blocks", [])} - self.checked):
            self.add("generated-page", "Generated page was not checked", page)
        for relative in sorted(set(self.config["required_files"]) | set(self.config["budgets"])):
            if relative not in self.checked and (self.root / relative).is_file():
                self.add("unscanned-file", "Explicitly required/budgeted file was not checked; inspect file type and directory links", relative)
        if self.count == 0:
            self.add("empty-corpus", "No readable Markdown files were checked")
        return self.report(), 2 if self.operational else (1 if any(f["severity"] == "error" for f in self.findings) else 0)

    def report(self):
        return {
            "scope": {
                "root": str(self.root),
                "files_checked": self.count,
                "required_files": self.config["required_files"],
                "exclude": self.config["exclude"],
                "default_excluded_directories": sorted(EXCLUDED),
                "default_excluded_paths": sorted(EXCLUDED_PATHS),
                "budgeted_files": sorted(self.config["budgets"]),
                **{key: self.config[key] for key in ("domains", "generated_blocks") if self.config.get(key)},
                "notes_validation": False,
                "semantic_validation": False,
                "anchor_validation": False,
                "external_links": False,
            },
            "findings": self.findings,
            "summary": {
                "errors": sum(f["severity"] == "error" for f in self.findings),
                "warnings": sum(f["severity"] == "warning" for f in self.findings),
            },
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("--config")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    try:
        if not root.is_dir():
            raise ValueError("project root must be an existing directory")
        config = load_config(root, args.config)
    except (OSError, UnicodeError, ValueError) as error:
        audit = Audit(root, DEFAULTS)
        audit.add("configuration", str(error))
        report, code = audit.report(), 2
    else:
        report, code = Audit(root, config).run()
    if args.json:
        print(json.dumps(report, ensure_ascii=True, indent=2))
    else:
        for finding in report["findings"]:
            print(f"{finding['severity']}: {finding['path']}:{finding['line']} [{finding['code']}] {finding['message']}")
        print(f"Checked {report['scope']['files_checked']} Markdown files; "
              f"{report['summary']['errors']} errors, {report['summary']['warnings']} warnings. "
              "Semantics, anchors, external URLs, and executed commands require separate verification.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
