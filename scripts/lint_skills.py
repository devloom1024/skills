#!/usr/bin/env python3
"""Repository lint and regression test suite for Devloom Skills (Python 3.10+, stdlib only)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
ALLOWED_FRONTMATTER_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}

# Construct forbidden patterns dynamically so this file itself contains no literal leak tokens.
FORBIDDEN_PATTERNS = [
    (re.compile(r"\b" + "DSH" + r"\b"), "internal benchmark acronym leak"),
    (re.compile("尚未进行" + "行为评估"), "draft evaluation disclaimer in runtime prompt"),
    (re.compile("不自动" + "触发"), "mixed-language scheduler phrase"),
    (re.compile("/" + "Users/"), "hardcoded macOS user path"),
    (re.compile("/" + "Volumes/"), "hardcoded volume path"),
]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_docs = load_module("check_docs", SKILLS_DIR / "project-docs/scripts/check_docs.py")
check_workflow = load_module("check_workflow", SKILLS_DIR / "project-workflow/scripts/check_workflow.py")


def slugify_heading(heading_text: str) -> str:
    text = heading_text.strip().lower()
    text = re.sub(r"[`*_~]", "", text)
    text = re.sub(r"[^\w\s\u4e00-\u9fff-]", "", text)
    return re.sub(r"\s", "-", text)


def parse_frontmatter(text: str, path: Path) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise AssertionError(f"{path}: missing opening YAML frontmatter '---'")
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        raise AssertionError(f"{path}: missing closing YAML frontmatter '---'")
    fm_lines = lines[1:end]
    body = "\n".join(lines[end + 1:])
    result: dict[str, str] = {}
    idx = 0
    while idx < len(fm_lines):
        line = fm_lines[idx]
        if not line.strip():
            idx += 1
            continue
        key, sep, rest = line.partition(":")
        if not sep:
            raise AssertionError(f"{path}: invalid frontmatter line: {line!r}")
        key = key.strip()
        if key in result:
            raise AssertionError(f"{path}: duplicate frontmatter key: {key!r}")
        if key not in ALLOWED_FRONTMATTER_KEYS:
            raise AssertionError(f"{path}: unsupported frontmatter key: {key!r}")
        rest = rest.strip()
        if rest in (">-", ">", ">+", "|", "|-", "|+"):
            folded = []
            idx += 1
            while idx < len(fm_lines) and (fm_lines[idx].startswith("  ") or not fm_lines[idx].strip()):
                folded.append(fm_lines[idx].strip())
                idx += 1
            joiner = " " if rest.startswith(">") else "\n"
            result[key] = joiner.join(part for part in folded if part).strip()
        else:
            if (rest.startswith('"') and rest.endswith('"')) or (rest.startswith("'") and rest.endswith("'")):
                parsed = check_workflow._parse_scalar(rest, idx + 2)
                if not isinstance(parsed, str):
                    raise AssertionError(f"{path}: frontmatter {key!r} must be a string")
                result[key] = parsed
            else:
                result[key] = rest
            idx += 1
    return result, body


def lint_skill_packages(errors: list[str]) -> None:
    skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not skill_dirs:
        errors.append("No skill directories found under skills/")
        return
    for skill_dir in skill_dirs:
        name = skill_dir.name
        skill_md = skill_dir / "SKILL.md"
        openai_yaml = skill_dir / "agents/openai.yaml"
        if not skill_md.is_file():
            errors.append(f"{skill_dir}: missing SKILL.md")
            continue
        if not openai_yaml.is_file():
            errors.append(f"{skill_dir}: missing agents/openai.yaml")
            continue

        raw = skill_md.read_text(encoding="utf-8")
        line_count = len(raw.splitlines())
        if line_count > 120:
            errors.append(f"{skill_md.relative_to(ROOT)}: {line_count} lines exceeds 120-line entrypoint ceiling")
        try:
            fm, _ = parse_frontmatter(raw, skill_md)
        except AssertionError as exc:
            errors.append(str(exc))
            continue

        if fm.get("name") != name:
            errors.append(f"{skill_md.relative_to(ROOT)}: frontmatter name {fm.get('name')!r} != {name!r}")
        desc = fm.get("description", "")
        if not desc.startswith("Use when "):
            errors.append(f"{skill_md.relative_to(ROOT)}: description should start with 'Use when '")
        if "Do not use " not in desc:
            errors.append(f"{skill_md.relative_to(ROOT)}: description should state negative scope with 'Do not use ...'")
        if CJK_RE.search(desc):
            errors.append(f"{skill_md.relative_to(ROOT)}: description contains CJK characters; keep frontmatter description in English")

        try:
            agent_cfg = check_workflow.load_yaml(openai_yaml.read_text(encoding="utf-8"), force_stdlib=True)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{openai_yaml.relative_to(ROOT)}: YAML parse failed: {exc}")
            continue
        iface = agent_cfg.get("interface") if isinstance(agent_cfg, dict) else None
        if not isinstance(iface, dict):
            errors.append(f"{openai_yaml.relative_to(ROOT)}: missing 'interface' mapping")
            continue
        for field in ("display_name", "short_description", "default_prompt"):
            val = iface.get(field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{openai_yaml.relative_to(ROOT)}: missing non-empty interface.{field}")
        prompt = iface.get("default_prompt", "")
        if f"${name}" not in prompt:
            errors.append(f"{openai_yaml.relative_to(ROOT)}: default_prompt must reference ${name}")

        # Verify 1-hop progressive disclosure and <=2-level reference directory depth.
        skill_prose = check_docs.prose(raw)
        direct_targets: set[Path] = set()
        for _, target, unresolved in check_docs.links(skill_prose):
            if unresolved or not target or target.startswith(("#", "//")) or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            local_part = unquote(target.partition("#")[0])
            if local_part:
                direct_targets.add((skill_md.parent / local_part).resolve())

        refs_dir = skill_dir / "references"
        if refs_dir.is_dir():
            for ref_file in sorted(refs_dir.rglob("*")):
                if not ref_file.is_file():
                    continue
                rel_ref = ref_file.relative_to(refs_dir)
                if len(rel_ref.parts) > 2:
                    errors.append(f"{ref_file.relative_to(ROOT)}: reference path depth {len(rel_ref.parts)} exceeds 2-level limit")
                if ref_file.suffix.lower() == ".md" and ref_file.resolve() not in direct_targets:
                    errors.append(f"{ref_file.relative_to(ROOT)}: not reachable in 1 hop from {skill_md.relative_to(ROOT)}")

        tpl_dir = skill_dir / "assets/templates"
        if tpl_dir.is_dir():
            for tpl_file in sorted(tpl_dir.rglob("*.md")):
                if tpl_file.resolve() not in direct_targets:
                    errors.append(f"{tpl_file.relative_to(ROOT)}: template not linked in 1 hop from {skill_md.relative_to(ROOT)}")


def lint_forbidden_tokens_and_links(errors: list[str]) -> None:
    excluded_parts = {".git", ".cache", "__pycache__", ".venv"}
    all_files = sorted(
        p for p in ROOT.rglob("*")
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & excluded_parts)
    )
    md_files = [p for p in all_files if p.suffix.lower() == ".md"]

    headings_index: dict[Path, set[str]] = {}
    for md in md_files:
        slugs: set[str] = set()
        in_fence = False
        for line in md.read_text(encoding="utf-8").splitlines():
            if re.match(r"^ {0,3}(`{3,}|~{3,})", line):
                in_fence = not in_fence
                continue
            if not in_fence:
                m = re.match(r"^#{1,6}\s+(.*)$", line)
                if m:
                    raw_h = m.group(1).strip()
                    slugs.add(slugify_heading(raw_h))
                    slugs.add(raw_h)
        headings_index[md.resolve()] = slugs

    for path in all_files:
        rel = path.relative_to(ROOT)
        if rel.as_posix() == "scripts/lint_skills.py":
            continue
        text = path.read_text(encoding="utf-8")
        for regex, reason in FORBIDDEN_PATTERNS:
            for lineno, line in enumerate(text.splitlines(), 1):
                if regex.search(line):
                    errors.append(f"{rel}:{lineno}: forbidden pattern ({reason})")

    for md in md_files:
        rel = md.relative_to(ROOT)
        prose_text = check_docs.prose(md.read_text(encoding="utf-8"))
        for lineno, target, unresolved in check_docs.links(prose_text):
            if unresolved:
                errors.append(f"{rel}:{lineno}: unresolved reference link [{unresolved}]")
                continue
            if not target or target.startswith(("//",)) or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            path_part, _, frag = target.partition("#")
            local_part = unquote(path_part)
            frag = unquote(frag)
            resolved = md.resolve() if not local_part else (md.parent / local_part).resolve()
            if not resolved.is_relative_to(ROOT):
                errors.append(f"{rel}:{lineno}: link escapes repository root: {target}")
            elif not resolved.exists():
                errors.append(f"{rel}:{lineno}: broken local link: {target}")
            elif frag and resolved in headings_index:
                slugs = headings_index[resolved]
                if slugify_heading(frag) not in slugs and frag not in slugs:
                    errors.append(f"{rel}:{lineno}: broken heading anchor #{frag} in {target}")


def test_check_docs(errors: list[str]) -> None:
    # 1. Self-check on this repository (excluding intentional {{...}} template files).
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tmp_cfg:
        json.dump(
            {
                "required_files": ["AGENTS.md", "README.md"],
                "exclude": ["skills/*/assets/templates/**"],
                "budgets": {"AGENTS.md": {"metric": "mixed", "max": 2000}},
            },
            tmp_cfg,
        )
        cfg_path = Path(tmp_cfg.name)
    try:
        cfg = check_docs.load_config(ROOT, str(cfg_path))
        report, code = check_docs.Audit(ROOT, cfg).run()
        if code != 0 or report["findings"]:
            errors.append(f"check_docs self-audit failed: code={code}, findings={report['findings']}")
    finally:
        cfg_path.unlink(missing_ok=True)

    # 2. Isolated synthetic repo tests for removesuffix, .agents/skills exclusion, and placeholder precision.
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp).resolve()
        (repo / "AGENTS.md").write_text("# Root Rules\n\nSee [docs](docs/AGENTS.md). Do not leave TODO comments in code.\n", encoding="utf-8")
        (repo / "docs").mkdir()
        (repo / "docs/AGENTS.md").write_text("# Docs Rules\n\n不写设计记录、TODO 或远端评论。\n", encoding="utf-8")
        (repo / "docs/keep.md").write_text("# Keep\n\nValid prose.\n", encoding="utf-8")
        (repo / "docs/skip.draft.md").write_text("# Draft\n\n{{unfilled}}\n", encoding="utf-8")
        # Installed skill templates inside .<host>/skills must be excluded by default across hosts!
        for host_skill_dir in (
            ".agents/skills/project-docs/assets/templates",
            ".gemini/skills/project-docs/assets/templates",
            ".github/skills/project-docs/assets/templates",
            ".cline/skills/project-docs/assets/templates",
        ):
            tpl = repo / host_skill_dir
            tpl.mkdir(parents=True)
            (tpl / "root-agents.md").write_text("# {{项目名}}\n\n待填写\n", encoding="utf-8")
        (repo / "docs/doc-rules.json").write_text(
            json.dumps({
                "required_files": ["AGENTS.md", "docs/AGENTS.md"],
                "exclude": ["docs/*.draft.md"],
                "budgets": {"AGENTS.md": {"metric": "mixed", "max": 200}},
            }),
            encoding="utf-8",
        )
        cfg = check_docs.load_config(repo, "docs/doc-rules.json")
        report, code = check_docs.Audit(repo, cfg).run()
        if code != 0:
            errors.append(f"check_docs synthetic clean test failed: {report['findings']}")
        if report["scope"]["files_checked"] != 3:
            errors.append(f"check_docs wildcard file exclude pruned directory! Expected 3 files checked, got {report['scope']['files_checked']}")

        # Verify actual draft markers, nested-list links/placeholders, and inline `<!--` edge cases.
        (repo / "docs/bad.md").write_text(
            "# Bad\n\n"
            "- TODO fix auth\n"
            "TODO: fill details\n"
            "| Col | TBD |\n"
            "[TBD]\n"
            "{{name}}\n"
            "1. Step one:\n"
            "    - Nested item with [missing](nope.md) and {{nested_tpl}}\n"
            "Inline `<!--` token.\n"
            "Between inline tokens [missing2](nope2.md) and待填写.\n"
            "Inline `-->` token.\n\n"
            "    // Genuine indented code block\n"
            "    const ignored = \"{{in_code}}\";\n"
            "    // [ignored](nope3.md)\n",
            encoding="utf-8",
        )
        report2, code2 = check_docs.Audit(repo, cfg).run()
        placeholder_lines = [f["line"] for f in report2["findings"] if f["code"] == "placeholder" and f["path"] == "docs/bad.md"]
        broken_link_lines = [f["line"] for f in report2["findings"] if f["code"] == "local-link" and f["path"] == "docs/bad.md"]
        if code2 != 1 or placeholder_lines != [3, 4, 5, 6, 7, 9, 11] or broken_link_lines != [9, 11]:
            errors.append(
                f"check_docs nested-list/comment-order mismatch: code={code2}, "
                f"placeholders={placeholder_lines}, links={broken_link_lines}"
            )


def test_check_workflow(errors: list[str]) -> None:
    sample = SKILLS_DIR / "project-workflow/assets/workflows/quality-maintenance.yml"
    raw = sample.read_text(encoding="utf-8")

    # 1. Force stdlib parser path explicitly.
    try:
        parsed_std = check_workflow.load_yaml(raw, force_stdlib=True)
        steps, skills = check_workflow.validate(parsed_std)
        if steps != ["simplify", "review", "remediate", "recheck", "docs"]:
            errors.append(f"quality-maintenance.yml unexpected steps: {steps}")
        if skills != ["code-simplification", "code-review", "project-docs"]:
            errors.append(f"quality-maintenance.yml unexpected skills: {skills}")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"check_workflow stdlib validation of quality-maintenance.yml failed: {exc}")

    # 2. Subprocess CLI check (--json).
    proc = subprocess.run(
        [sys.executable, str(SKILLS_DIR / "project-workflow/scripts/check_workflow.py"), str(sample), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        errors.append(f"check_workflow CLI exited with {proc.returncode}: {proc.stdout} {proc.stderr}")
    else:
        payload = json.loads(proc.stdout)
        if not payload.get("valid"):
            errors.append(f"check_workflow CLI reported invalid: {payload}")

    # 3. Positive tests: `not`, `context: isolated`, apostrophes, indentless sequences,
    #    multi-line JSON/flow, and literal block `---` / `...` / `\t`.
    valid_cases = {
        "not_and_isolated": """
version: 1
name: check-not
steps:
  - id: first
    context: isolated
    skills:
      - name: code-review
        instruction: Review diff.
  - id: second
    when:
      not:
        step: first
        field: has_unresolved
        equals: true
    skills:
      - name: project-docs
        instruction: Check docs.
""",
        "indentless_and_apostrophes": """---
version: 1 # \tcomment
name: demo
description: Review user's uncommitted changes
steps:
- id: first
  skills:
  - name: code-review
    instruction: |
      Don't modify user's git index.
      ---
      ...
      col1\tcol2
...
""",
        "pretty_json": json.dumps(
            {
                "version": 1,
                "name": "json-demo",
                "steps": [
                    {
                        "id": "s1",
                        "skills": [{"name": "code-review", "instruction": "Review user's diff."}],
                    },
                    {
                        "id": "s2",
                        "when": {"step": "s1", "field": "changed", "equals": False},
                        "skills": [{"name": "project-docs", "instruction": "Sync docs."}],
                    },
                ],
            },
            indent=2,
        ),
    }
    for label, valid_src in valid_cases.items():
        try:
            parsed = check_workflow.load_yaml(valid_src, force_stdlib=True)
            check_workflow.validate(parsed)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"check_workflow rejected valid {label}: {exc}")

    # Also verify quoted frontmatter unwrapping in parse_frontmatter.
    fm, _ = parse_frontmatter(
        '---\nname: "demo-skill"\ndescription: "Use when testing. Do not use otherwise."\n---\n# Title\n',
        Path("SKILL.md"),
    )
    if fm.get("name") != "demo-skill":
        errors.append(f"parse_frontmatter failed to unwrap quotes: {fm}")

    invalid_cases = [
        ("duplicate key", "version: 1\nversion: 1\nname: a\nsteps:\n  - id: s\n    skills:\n      - name: x\n        instruction: y\n"),
        ("yaml11 yes bool", "version: 1\nname: a\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: y\n  - id: s2\n    when: {step: s1, field: changed, equals: yes}\n    skills:\n      - name: x\n        instruction: y\n"),
        ("invalid context", "version: 1\nname: a\nsteps:\n  - id: s1\n    context: parallel\n    skills:\n      - name: x\n        instruction: y\n"),
        ("anchor alias", "version: 1\nname: a\nsteps:\n  - id: &ref s1\n    skills:\n      - name: x\n        instruction: y\n"),
        ("forward step ref", "version: 1\nname: a\nsteps:\n  - id: s1\n    when: {step: s2, field: changed, equals: true}\n    skills:\n      - name: x\n        instruction: y\n  - id: s2\n    skills:\n      - name: x\n        instruction: y\n"),
        ("tab indentation", "version: 1\nname: a\nsteps:\n\t- id: s1\n\t  skills:\n\t    - name: x\n\t      instruction: y\n"),
        ("multi doc after block", "version: 1\nname: a\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: |\n          ok\n---\nversion: 1\n"),
        ("trailing after quote", "version: 1\nname: \"a\" trailing\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: y\n"),
        ("two flows on one line", "{version: 1} {name: a}\n"),
    ]
    for label, bad_yaml in invalid_cases:
        try:
            check_workflow.validate(check_workflow.load_yaml(bad_yaml, force_stdlib=True))
        except check_workflow.InvalidWorkflow:
            pass
        except Exception as exc:  # noqa: BLE001
            errors.append(f"check_workflow {label}: raised unexpected exception {type(exc).__name__}: {exc}")
        else:
            errors.append(f"check_workflow {label}: expected InvalidWorkflow but passed!")


def main() -> int:
    errors: list[str] = []
    lint_skill_packages(errors)
    lint_forbidden_tokens_and_links(errors)
    test_check_docs(errors)
    test_check_workflow(errors)

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"FAILED: {len(errors)} issue(s) found.", file=sys.stderr)
        return 1

    print("OK: All 4 skills, frontmatter, openai.yaml files, links/anchors, leak guards, and validator unit tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
