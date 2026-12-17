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
    "domains": [], "generated_blocks": [], "lifecycle": {},
}
LIFECYCLE_RETENTIONS = ("retain", "temporary", "needs-verification")
DEFAULT_LIFECYCLE_STATUSES = (
    "draft", "proposed", "accepted", "in-progress",
    "implemented", "superseded", "deprecated",
)
DEFAULT_TERMINAL_STATUSES = ("implemented", "superseded", "deprecated")
DEFAULT_INDEX_FILES = ("README.md", "index.md")
LIFECYCLE_KEYS = {
    "domain", "directory", "default_retention",
    "statuses", "terminal_statuses", "index_files", "rules",
}
def _build_meta_line_re(labels):
    return re.compile(
        rf"^ {{0,3}}(?:"
        rf"[-*]\s+(?:(?:{labels})\s*[:：]|\*\*(?:{labels})\*\*\s*[:：]|\*\*(?:{labels})\s*[:：]\*\*)"
        rf"|\*\*(?:{labels})\*\*\s*[:：]"
        rf"|\*\*(?:{labels})\s*[:：]\*\*"
        rf")\s*(?P<val>.*)$",
        re.IGNORECASE,
    )


LIFECYCLE_STATUS_LINE_RE = _build_meta_line_re(r"实现状态|状态|Implementation\s+Status|Status")
LIFECYCLE_RETENTION_LINE_RE = _build_meta_line_re(r"保留策略|Retention\s+Policy|Retention")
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


def resolve_lifecycle_directory(config):
    lifecycle = config.get("lifecycle") or {}
    if not lifecycle:
        return None
    if "directory" in lifecycle:
        return lifecycle["directory"]
    domain_name = lifecycle["domain"]
    for domain in config.get("domains", []):
        if domain["name"] == domain_name and "directory" in domain:
            return domain["directory"]
    return None


def validate_lifecycle(config):
    lifecycle = config["lifecycle"]
    if not isinstance(lifecycle, dict):
        raise ValueError("lifecycle must be an object")
    if not lifecycle:
        return
    if set(lifecycle) - LIFECYCLE_KEYS:
        raise ValueError("lifecycle contains unknown keys")
    if ("domain" in lifecycle) == ("directory" in lifecycle):
        raise ValueError("lifecycle must specify exactly one of domain or directory")
    if "domain" in lifecycle:
        name = lifecycle["domain"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError("lifecycle.domain must be a non-empty string")
        scope_dir = resolve_lifecycle_directory(config)
        if scope_dir is None:
            raise ValueError(f"lifecycle.domain must name a directory domain: {name!r}")
    else:
        scope_dir = lifecycle["directory"]
        if not safe_relative(scope_dir) or "\0" in scope_dir or ignored(scope_dir, config):
            raise ValueError(f"invalid or excluded lifecycle directory: {scope_dir!r}")

    default_retention = lifecycle.get("default_retention", "retain")
    if not isinstance(default_retention, str) or default_retention not in LIFECYCLE_RETENTIONS:
        raise ValueError(f"invalid lifecycle.default_retention: {default_retention!r}")

    statuses = lifecycle.get("statuses", list(DEFAULT_LIFECYCLE_STATUSES))
    if (not isinstance(statuses, list) or not statuses
            or not all(isinstance(s, str) and bool(s) and s == s.strip() and not any(ch.isspace() for ch in s) for s in statuses)
            or len(set(statuses)) != len(statuses)):
        raise ValueError("lifecycle.statuses must be a non-empty list of unique non-whitespace strings")

    if "terminal_statuses" in lifecycle:
        terminals = lifecycle["terminal_statuses"]
        if (not isinstance(terminals, list)
                or not all(isinstance(s, str) and s in statuses for s in terminals)
                or len(set(terminals)) != len(terminals)):
            raise ValueError("lifecycle.terminal_statuses must be unique values from lifecycle.statuses")

    if "index_files" in lifecycle:
        index_files = lifecycle["index_files"]
        if (not isinstance(index_files, list)
                or not all(isinstance(name, str) and bool(name) and name == name.strip()
                           and "/" not in name and "\\" not in name and "\0" not in name
                           and name not in (".", "..") for name in index_files)
                or len(set(index_files)) != len(index_files)):
            raise ValueError("lifecycle.index_files must be a list of unique filenames")

    rules = lifecycle.get("rules", [])
    if not isinstance(rules, list):
        raise ValueError("lifecycle.rules must be a list")
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"match", "retention"}:
            raise ValueError("each lifecycle rule needs match and retention")
        pattern, retention = rule["match"], rule["retention"]
        if (not safe_relative(pattern) or "\0" in pattern or ignored(pattern, config)
                or not pattern.startswith(scope_dir + "/")):
            raise ValueError(f"invalid or out-of-scope lifecycle rule match: {pattern!r}")
        if not isinstance(retention, str) or retention not in LIFECYCLE_RETENTIONS:
            raise ValueError(f"invalid lifecycle rule retention: {retention!r}")


def _extract_meta_token(raw_val):
    value = raw_val.strip()
    if not value:
        return ""
    if value.startswith("`"):
        end = value.find("`", 1)
        if end > 1:
            return value[1:end].strip()
    return re.split(r"[\s（(,，;；。、|]|(?:\.(?:\s|$))", value, maxsplit=1)[0].strip()


def _normalize_retention(value):
    return "needs-verification" if value == "待核实" else value


def _strip_frontmatter_scalar(raw_val):
    value = raw_val.strip()
    if not value:
        return ""
    if value[0] == '"':
        out, idx, length = [], 1, len(value)
        while idx < length:
            ch = value[idx]
            if ch == "\\" and idx + 1 < length:
                out.append(value[idx + 1])
                idx += 2
                continue
            if ch == '"':
                tail = value[idx + 1:]
                if not tail.strip() or (tail[0] in (" ", "\t") and tail.lstrip().startswith("#")):
                    return "".join(out).strip()
                return value
            out.append(ch)
            idx += 1
        return value
    if value[0] == "'":
        out, idx, length = [], 1, len(value)
        while idx < length:
            ch = value[idx]
            if ch == "'":
                if idx + 1 < length and value[idx + 1] == "'":
                    out.append("'")
                    idx += 2
                    continue
                tail = value[idx + 1:]
                if not tail.strip() or (tail[0] in (" ", "\t") and tail.lstrip().startswith("#")):
                    return "".join(out).strip()
                return value
            out.append(ch)
            idx += 1
        return value
    if value.startswith("#"):
        return ""
    return re.split(r"\s+#", value, maxsplit=1)[0].strip()


def parse_lifecycle_metadata(source):
    """Parse optional status and retention declarations from frontmatter and top-of-doc metadata."""
    lines = source.splitlines()
    statuses, retentions = [], []
    body_start = 0

    if lines and lines[0].strip() == "---":
        close_idx = None
        for idx in range(1, len(lines)):
            if lines[idx].strip() in ("---", "..."):
                close_idx = idx
                break
        if close_idx is not None and close_idx > 1:
            fm_lines = lines[1:close_idx]
            has_kv = any(":" in line and not line.lstrip().startswith("#") for line in fm_lines)
            looks_yaml = has_kv and all(
                not line.strip() or line.lstrip().startswith("#") or ":" in line or line[0].isspace() or line.lstrip().startswith("-")
                for line in fm_lines
            )
            if looks_yaml:
                for offset, line in enumerate(fm_lines, 2):
                    if not line.strip() or line.lstrip().startswith("#") or line[0].isspace():
                        continue
                    key, sep, rest = line.partition(":")
                    if not sep:
                        continue
                    key = key.strip()
                    val = _strip_frontmatter_scalar(rest)
                    if key in ("status", "implementation_status"):
                        statuses.append((offset, val, "frontmatter"))
                    elif key in ("retention", "retention_policy"):
                        retentions.append((offset, _normalize_retention(val), "frontmatter"))
                body_start = close_idx + 1

    body_lines = prose("\n".join(lines[body_start:]), mask_inline=False).splitlines()
    for offset, line in enumerate(body_lines):
        lineno = body_start + offset + 1
        if re.match(r"^ {0,3}#{2,6}\s+", line):
            break
        if not line.strip():
            continue
        status_match = LIFECYCLE_STATUS_LINE_RE.match(line)
        if status_match:
            statuses.append((lineno, _extract_meta_token(status_match.group("val")), "metadata"))
            continue
        retention_match = LIFECYCLE_RETENTION_LINE_RE.match(line)
        if retention_match:
            retentions.append((lineno, _normalize_retention(_extract_meta_token(retention_match.group("val"))), "metadata"))

    return statuses, retentions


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
    validate_lifecycle(config)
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


def _mask_inline_and_comments(line, in_comment, *, mask_inline=True):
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
            if not mask_inline:
                out.append(line[next_tick:tick_end + close.end()])
            idx = tick_end + close.end()
        else:
            out.append(line[next_tick:tick_end])
            idx = tick_end
    return "".join(out), in_comment


def prose(source, *, mask_inline=True):
    """Mask code blocks, HTML comments, and optionally inline code while preserving source line numbers."""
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
                prev_blank = True
            result.append("")
            continue
        if in_comment:
            masked, in_comment = _mask_inline_and_comments(line, True, mask_inline=mask_inline)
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
        masked, in_comment = _mask_inline_and_comments(line, False, mask_inline=mask_inline)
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
        self.lifecycle_sources = {}
        self.lifecycle_report = None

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

    def check_lifecycle(self):
        lifecycle = self.config.get("lifecycle") or {}
        if not lifecycle:
            return
        scope_dir = resolve_lifecycle_directory(self.config)
        default_retention = lifecycle.get("default_retention", "retain")
        allowed_statuses = list(lifecycle.get("statuses", DEFAULT_LIFECYCLE_STATUSES))
        terminal_statuses = set(
            lifecycle.get("terminal_statuses", [s for s in DEFAULT_TERMINAL_STATUSES if s in allowed_statuses])
        )
        index_files = set(lifecycle.get("index_files", DEFAULT_INDEX_FILES))
        rules = lifecycle.get("rules", [])

        members = sorted(page for page in self.checked if page.startswith(scope_dir + "/"))
        if "directory" in lifecycle and not members:
            self.add("lifecycle-directory", "No Markdown checked under lifecycle directory", scope_dir)

        documents = []
        for relative in members:
            source = self.lifecycle_sources.get(relative, "")
            statuses, retentions = parse_lifecycle_metadata(source)
            if PurePosixPath(relative).name in index_files and not statuses and not retentions:
                continue

            matched_rules = [rule for rule in rules if _matches_exclude(relative, rule["match"])]
            rule_retentions = sorted({rule["retention"] for rule in matched_rules})

            status_values = [val for _, val, _ in statuses]
            retention_values = [val for _, val, _ in retentions]
            distinct_statuses = sorted(set(status_values))
            distinct_retentions = sorted(set(retention_values))

            conflicts = []
            if len(distinct_statuses) > 1:
                conflicts.append((statuses[-1][0], f"Conflicting implementation status declarations {distinct_statuses}; retain in place and mark as needs-verification"))
            invalid_statuses = [val for val in distinct_statuses if val not in allowed_statuses]
            if invalid_statuses:
                bad_line = next(line for line, val, _ in statuses if val in invalid_statuses)
                conflicts.append((bad_line, f"Unrecognized implementation status {invalid_statuses}; retain in place and mark as needs-verification"))
            if len(distinct_retentions) > 1:
                conflicts.append((retentions[-1][0], f"Conflicting retention policy declarations {distinct_retentions}; retain in place and mark as needs-verification"))
            invalid_retentions = [val for val in distinct_retentions if val not in LIFECYCLE_RETENTIONS]
            if invalid_retentions:
                bad_line = next(line for line, val, _ in retentions if val in invalid_retentions)
                conflicts.append((bad_line, f"Unrecognized retention policy {invalid_retentions}; retain in place and mark as needs-verification"))
            if len(rule_retentions) > 1:
                conflicts.append((0, f"Conflicting project lifecycle rules {rule_retentions}; retain in place and mark as needs-verification"))
            if len(distinct_retentions) == 1 and len(rule_retentions) == 1 and distinct_retentions[0] != rule_retentions[0]:
                conflicts.append((
                    retentions[0][0],
                    f"Document retention {distinct_retentions[0]!r} conflicts with project rule {rule_retentions[0]!r}; retain in place and mark as needs-verification",
                ))

            if conflicts:
                for line_no, msg in conflicts:
                    self.add("lifecycle-conflict", msg, relative, line_no, severity="error")
                documents.append({
                    "path": relative,
                    "status": distinct_statuses[0] if len(distinct_statuses) == 1 else None,
                    "retention": "needs-verification",
                    "retention_source": "conflict",
                    "disposition": "retain-needs-verification",
                    "conflict": True,
                })
                continue

            doc_status = distinct_statuses[0] if distinct_statuses else None
            doc_retention = distinct_retentions[0] if distinct_retentions else None
            rule_retention = rule_retentions[0] if rule_retentions else None

            if doc_retention is not None:
                effective_retention = doc_retention
                retention_source = "document+rule" if rule_retention is not None else "document"
            elif rule_retention is not None:
                effective_retention = rule_retention
                retention_source = "rule"
            else:
                effective_retention = default_retention
                retention_source = "default"

            if effective_retention == "needs-verification":
                self.add(
                    "lifecycle-unclassified",
                    "Design document is marked needs-verification; retain in place until classification is confirmed",
                    relative,
                    retentions[0][0] if retentions else 0,
                    severity="warning",
                )
                disposition = "retain-needs-verification"
            elif doc_status is None:
                self.add(
                    "lifecycle-unclassified",
                    "Design document lacks an implementation status declaration; retain in place and mark as needs-verification",
                    relative,
                    0,
                    severity="warning",
                )
                disposition = "retain-needs-verification"
            elif effective_retention == "retain":
                disposition = "retain"
            else:
                if doc_status in terminal_statuses:
                    self.add(
                        "lifecycle-cleanup-candidate",
                        f"Temporary design document has terminal status {doc_status!r}; retain until valid info is handed off, references are repaired, and cleanup is explicitly authorized",
                        relative,
                        statuses[0][0] if statuses else 0,
                        severity="warning",
                    )
                    disposition = "cleanup-candidate"
                else:
                    disposition = "retain-active-temporary"

            documents.append({
                "path": relative,
                "status": doc_status,
                "retention": effective_retention,
                "retention_source": retention_source,
                "disposition": disposition,
                "conflict": False,
            })

        self.lifecycle_report = {
            "directory": scope_dir,
            "default_retention": default_retention,
            "documents": documents,
        }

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
        scope_dir = resolve_lifecycle_directory(self.config)
        if scope_dir and relative.startswith(scope_dir + "/"):
            self.lifecycle_sources[relative] = source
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
        self.check_lifecycle()
        for page in sorted({block["page"] for block in self.config.get("generated_blocks", [])} - self.checked):
            self.add("generated-page", "Generated page was not checked", page)
        for relative in sorted(set(self.config["required_files"]) | set(self.config["budgets"])):
            if relative not in self.checked and (self.root / relative).is_file():
                self.add("unscanned-file", "Explicitly required/budgeted file was not checked; inspect file type and directory links", relative)
        if self.count == 0:
            self.add("empty-corpus", "No readable Markdown files were checked")
        return self.report(), 2 if self.operational else (1 if any(f["severity"] == "error" for f in self.findings) else 0)

    def report(self):
        result = {
            "scope": {
                "root": str(self.root),
                "files_checked": self.count,
                "required_files": self.config["required_files"],
                "exclude": self.config["exclude"],
                "default_excluded_directories": sorted(EXCLUDED),
                "default_excluded_paths": sorted(EXCLUDED_PATHS),
                "budgeted_files": sorted(self.config["budgets"]),
                **{key: self.config[key] for key in ("domains", "generated_blocks", "lifecycle") if self.config.get(key)},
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
        if self.lifecycle_report is not None:
            result["lifecycle"] = self.lifecycle_report
        return result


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
