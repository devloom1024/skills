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
generate_workflow_skills = load_module(
    "generate_workflow_skills",
    SKILLS_DIR / "project-workflow/scripts/generate_workflow_skills.py",
)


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


def lint_skill_packages(errors: list[str]) -> int:
    skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not skill_dirs:
        errors.append("No skill directories found under skills/")
        return 0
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

        wf_dir = skill_dir / "assets/workflows"
        if wf_dir.is_dir():
            if "--list-workflows" not in raw:
                errors.append(
                    f"{skill_md.relative_to(ROOT)}: skill with assets/workflows must document --list-workflows discovery"
                )
            for wf_file in sorted(
                p for p in wf_dir.rglob("*")
                if p.is_file() and p.suffix.lower() in (".yml", ".yaml")
            ):
                parsed_wf = check_workflow.read_yaml_file(wf_file, "workflow")
                if parsed_wf.get("name") != wf_file.stem:
                    errors.append(
                        f"{wf_file.relative_to(ROOT)}: workflow name {parsed_wf.get('name')!r} must match filename stem {wf_file.stem!r}"
                    )

    readme_path = ROOT / "README.md"
    if readme_path.is_file():
        readme_text = readme_path.read_text(encoding="utf-8")
        for skill_dir in skill_dirs:
            expected_link = f"skills/{skill_dir.name}/SKILL.md"
            if expected_link not in readme_text:
                errors.append(f"README.md: missing link to {expected_link}")

    return len(skill_dirs)


def escapes_skill_package(md_path: Path, local_part: str, owner_skill: Path) -> bool:
    """Return True if a relative markdown link traverses above owner_skill at any step."""
    if not local_part:
        return False
    normalized = local_part.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[a-zA-Z]:", normalized):
        return True
    rel_dir = md_path.parent.resolve().relative_to(owner_skill.resolve())
    depth = len(rel_dir.parts)
    for part in normalized.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            depth -= 1
            if depth < 0:
                return True
        else:
            depth += 1
    resolved = (md_path.parent / local_part).resolve()
    return not resolved.is_relative_to(owner_skill.resolve())


def lint_forbidden_tokens_and_links(errors: list[str], root: Path = ROOT) -> None:
    root_resolved = root.resolve()
    skills_root = (root_resolved / "skills").resolve()
    excluded_parts = {".git", ".cache", "__pycache__", ".venv", ".DS_Store"}
    all_files = sorted(
        p for p in root_resolved.rglob("*")
        if p.is_file() and not (set(p.relative_to(root_resolved).parts) & excluded_parts)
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
        rel = path.relative_to(root_resolved)
        if rel.as_posix() == "scripts/lint_skills.py":
            continue
        text = path.read_text(encoding="utf-8")
        for regex, reason in FORBIDDEN_PATTERNS:
            for lineno, line in enumerate(text.splitlines(), 1):
                if regex.search(line):
                    errors.append(f"{rel}:{lineno}: forbidden pattern ({reason})")

    for md in md_files:
        rel = md.relative_to(root_resolved)
        md_resolved = md.resolve()
        owner_skill: Path | None = None
        if md_resolved.is_relative_to(skills_root):
            rel_to_skills = md_resolved.relative_to(skills_root)
            if rel_to_skills.parts:
                owner_skill = skills_root / rel_to_skills.parts[0]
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
            escaped_skill = owner_skill is not None and escapes_skill_package(md_resolved, local_part, owner_skill)
            if escaped_skill:
                errors.append(
                    f"{rel}:{lineno}: cross-skill or package-escaping link violates standalone isolation: {target}"
                )
            resolved = md_resolved if not local_part else (md_resolved.parent / local_part).resolve()
            if not resolved.is_relative_to(root_resolved):
                errors.append(f"{rel}:{lineno}: link escapes repository root: {target}")
            elif not resolved.exists():
                errors.append(f"{rel}:{lineno}: broken local link: {target}")
            elif frag and resolved in headings_index:
                slugs = headings_index[resolved]
                if slugify_heading(frag) not in slugs and frag not in slugs:
                    errors.append(f"{rel}:{lineno}: broken heading anchor #{frag} in {target}")


def test_cross_skill_isolation(errors: list[str]) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp).resolve()
        (repo / "README.md").write_text("# Root\n", encoding="utf-8")
        a_refs = repo / "skills/skill-a/references"
        b_dir = repo / "skills/skill-b"
        a_refs.mkdir(parents=True)
        b_dir.mkdir(parents=True)
        (a_refs / "guide.md").write_text("# Guide\n\n## Section\n", encoding="utf-8")
        (b_dir / "SKILL.md").write_text("# B\n", encoding="utf-8")
        (repo / "skills/skill-a/SKILL.md").write_text(
            "# A\n\n"
            "[ok](references/guide.md#section)\n"
            "[cross](../skill-b/SKILL.md)\n"
            "[broken-cross](../skill-b/missing.md)\n"
            "[roundtrip](../skill-a/references/guide.md)\n"
            "[root-escape](../../README.md)\n",
            encoding="utf-8",
        )
        found: list[str] = []
        lint_forbidden_tokens_and_links(found, root=repo)
        isolation_lines = sorted(
            err for err in found if "cross-skill or package-escaping link" in err
        )
        expected_targets = [
            "../skill-b/SKILL.md",
            "../skill-b/missing.md",
            "../skill-a/references/guide.md",
            "../../README.md",
        ]
        if len(isolation_lines) != len(expected_targets) or not all(
            any(t in err for err in isolation_lines) for t in expected_targets
        ):
            errors.append(
                f"test_cross_skill_isolation mismatch: expected {expected_targets}, got {found}"
            )
        if any("references/guide.md#section" in err for err in found):
            errors.append(f"test_cross_skill_isolation false positive on valid intra-skill link: {found}")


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


def test_doc_domains(errors: list[str]) -> None:
    template = SKILLS_DIR / "project-docs/assets/templates/doc-rules.json"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / "AGENTS.md").write_text("# Rules", encoding="utf-8")
        (root / "docs").mkdir()
        (root / "docs/AGENTS.md").write_text("# Docs", encoding="utf-8")
        report, code = check_docs.Audit(root, check_docs.load_config(root, None)).run()
        if code or "domains" in report["scope"] or report["scope"]["files_checked"] != 2:
            errors.append(f"unexpected default document audit: {report}")

        cfg = check_docs.load_config(root, template)
        for directory in ("design", "behavior", "status", "evidence", "decisions"):
            folder = root / "handbook" / directory
            folder.mkdir(parents=True)
            (folder / "index.md").write_text("# Content", encoding="utf-8")
        (root / "handbook/index.md").write_text("# Guide", encoding="utf-8")
        (root / "handbook/plan.md").write_text("# Plan", encoding="utf-8")
        (root / "data").mkdir()
        source = root / "data/tasks.yaml"
        source.write_text("tasks: []", encoding="utf-8")
        page = root / "handbook/status/index.md"
        page.write_text("# Status\n<!-- tasks -->\nNone\n<!-- /tasks -->", encoding="utf-8")
        report, code = check_docs.Audit(root, cfg).run()
        if code or report["scope"].get("generated_blocks") != cfg["generated_blocks"]:
            errors.append(f"custom domain example failed: {report}")

        block = cfg["generated_blocks"][0]
        invalid = [
            {"domains": {}}, {"domains": [{"name": "x", "file": "../x"}]},
            {"domains": cfg["domains"] + [{"name": "design", "file": "other.md"}]},
            {"domains": cfg["domains"] + [{"name": "nested", "file": block["page"]}]},
            {"domains": cfg["domains"] + [{"name": "alias", "file": "data/tasks.yaml"}]},
            {"exclude": ["data/**"]}, {"exclude": [block["page"]]},
            {"generated_blocks": [{**block, "page": "other.md"}]},
            {"generated_blocks": [{**block, "source": "missing"}]},
            {"generated_blocks": [{**block, "source": "roadmap"}]},
            {"generated_blocks": [{**block, "end": block["start"]}]},
            {"generated_blocks": [{**block, "typo": True}]},
        ]
        rules = root / "rules.json"
        for override in invalid:
            rules.write_text(json.dumps({**cfg, **override}), encoding="utf-8")
            try:
                check_docs.load_config(root, rules)
            except ValueError:
                continue
            errors.append(f"invalid document mapping accepted: {override}")

        source.unlink()
        page.write_text("<!-- tasks -->\n[bad](absent.md)\nTODO: fill\n<!-- /tasks -->", encoding="utf-8")
        report, code = check_docs.Audit(root, {**cfg, "generated_blocks": [block, block]}).run()
        expected = {"domain-file", "generated-overlap", "local-link", "placeholder"}
        if code != 1 or {item["code"] for item in report["findings"]} != expected:
            errors.append(f"generated content checks lost: {report}")
        page.write_text("<!-- /tasks -->\n<!-- tasks -->", encoding="utf-8")
        report, code = check_docs.Audit(root, cfg).run()
        if code != 1 or not any(item["code"] == "generated-markers" for item in report["findings"]):
            errors.append(f"reversed generated markers accepted: {report}")


def test_domain_aliases(errors: list[str]) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        first = root / "book/status.md"
        alias = root / "other/second.md"
        first.parent.mkdir()
        alias.parent.mkdir()
        first.write_text("# Status", encoding="utf-8")
        book = {"name": "status", "directory": "book"}
        other = {"name": "other", "directory": "other"}
        explicit = {"name": "page", "file": "book/status.md"}

        def check(domains, expected):
            rules = root / "rules.json"
            rules.write_text(json.dumps({"required_files": [], "domains": domains}), encoding="utf-8")
            report, code = check_docs.Audit(root, check_docs.load_config(root, rules)).run()
            actual = [item["code"] for item in report["findings"]]
            if code != int(bool(expected)) or actual != expected:
                errors.append(f"domain ownership {domains}: expected {expected}, got {code}, {actual}")

        alias.symlink_to(first)
        check([book, other], ["domain-alias"])
        check([other, explicit], ["domain-alias"])
        alias.unlink()
        alias.hardlink_to(first)
        check([book, other], ["domain-alias"])
        check([explicit, other], ["domain-alias"])
        check([explicit, {"name": "second", "file": "other/second.md"}], ["domain-alias"])
        alias.unlink()
        alias.write_bytes(first.read_bytes())
        check([book, other], [])
        lower = root / "plan.yaml"
        upper = root / "PLAN.yaml"
        lower.write_text("tasks: []", encoding="utf-8")
        if not upper.exists():
            upper.write_bytes(lower.read_bytes())
        check([{"name": "one", "file": lower.name}, {"name": "two", "file": upper.name}],
              ["domain-alias"] if upper.samefile(lower) else [])


def test_linked_workflows(errors: list[str]) -> None:
    scripts = SKILLS_DIR / "project-workflow/scripts"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        folder = root / ".agents/workflows"
        folder.mkdir(parents=True)
        output = root / ".agents/skills"
        manual = output / "manual/SKILL.md"
        manual.parent.mkdir(parents=True)
        manual.write_text("# Manual", encoding="utf-8")
        target = root / "flows/external.yml"
        target.parent.mkdir()
        workflow = "version: 2\nname: {}\nsteps:\n  - id: audit\n    skills:\n      - name: code-review\n        instruction: Check.\n"
        target.write_text(workflow.format("external"), encoding="utf-8")
        link = folder / "linked.yml"
        link.symlink_to("../../flows/external.yml")

        def cli(script, expected, *args):
            result = subprocess.run([sys.executable, scripts / script, *args, "--json"], cwd=root,
                                    capture_output=True, text=True)
            if result.returncode != expected:
                errors.append(f"{script} {args}: expected {expected}, got {result.returncode}: {result.stdout} {result.stderr}")
            return json.loads(result.stdout)

        generator = "generate_workflow_skills.py"
        checker = "check_workflow.py"
        seed = folder / "seed.yml"
        seed.write_text(workflow.format("seed"), encoding="utf-8")
        cli(generator, 0, seed)
        seed.unlink()
        (folder / "early.yml").write_text(workflow.format("early"), encoding="utf-8")

        def snapshot():
            result = {}
            for path in [output, *output.rglob("*")]:
                stat = path.lstat()
                data = path.read_bytes() if path.is_file() else None
                result[path] = (stat.st_ino, stat.st_mtime_ns, data)
            return result

        before = snapshot()
        listing = cli(checker, 0, "--list-workflows")["workflows"]
        if [item["valid"] for item in listing if item["name"] == "linked"] != [False]:
            errors.append("invalid linked workflow discovery")
        cli(checker, 1, "--workflow", "linked")
        cli(checker, 2, "--workflow", "external")
        aliases = [folder, folder / ".." / "workflows"]
        upper = folder.with_name("WORKFLOWS")
        if upper.exists() and upper.samefile(folder):
            aliases.append(upper)
        for linked in (True, False):
            if not linked:
                link.unlink()
                link.write_bytes(target.read_bytes())
            for directory in aliases:
                entry = directory / link.name
                for inputs in [(directory,), (entry,), (target, entry)]:
                    for flags in [(), ("--clean",), ("--check",)]:
                        result = cli(generator, 1, *inputs, *flags)
                        if "file stem" not in str(result.get("errors")) or snapshot() != before:
                            errors.append(f"invalid workflow accepted or output changed: {inputs} {flags}")
                missing = root / "absent"
                cli(generator, 1, directory, "--out", missing, "--clean")
                if missing.exists():
                    errors.append("invalid workflow created an output directory")
        link.unlink()
        link.symlink_to("../../flows/external.yml")
        target.write_text(workflow.format("linked"), encoding="utf-8")
        for directory in aliases:
            cli(generator, 0, directory, "--clean")
            cli(generator, 0, directory, "--check")
            cli(generator, 0, directory / "linked.yml", folder / "early.yml", "--check")
        selected = cli(checker, 0, "--workflow", "linked")
        if (selected["workflow_source"] != "project" or Path(selected["workflow_path"]) != target
                or "--workflow linked" not in (output / "wf-linked/SKILL.md").read_text(encoding="utf-8")
                or snapshot()[manual] != before[manual] or (output / "wf-seed").exists()):
            errors.append("valid linked workflow generation, resolution or cleanup failed")


def test_linked_directory(errors):
    scripts = SKILLS_DIR / "project-workflow/scripts"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        agents = root / ".agents"
        (agents / "sub").mkdir(parents=True)
        folder = agents / "workflows"
        metadata = root / "metadata"
        metadata.mkdir()
        folder.symlink_to("../metadata", target_is_directory=True)
        equivalent = agents / "sub/../workflows"
        target = root / "external.yml"
        entry = metadata / "linked.yml"
        output = agents / "skills"
        manual = output / "manual/SKILL.md"
        manual.parent.mkdir(parents=True)
        manual.write_text("# Handwritten", encoding="utf-8")
        template = "version: 2\nname: {}\nsteps:\n  - id: audit\n    skills:\n      - name: code-review\n        instruction: Check.\n"

        def invoke(script, *args):
            return subprocess.run([sys.executable, "-BS", scripts / script, *args, "--json"], cwd=root,
                                  text=True, capture_output=True)

        def generate(*args):
            return invoke("generate_workflow_skills.py", *args)

        def snapshot():
            result = {}
            for path in [output, *output.rglob("*")]:
                info = path.lstat()
                result[path] = (info.st_ino, info.st_mtime_ns, path.read_bytes() if path.is_file() else None)
            return result

        seed = metadata / "obsolete.yml"
        seed.write_text(template.format("obsolete"), encoding="utf-8")
        if generate(folder).returncode:
            errors.append("could not initialize linked directory fixture")
            return
        seed.unlink()
        early = metadata / "early.yml"
        early.write_text(template.format("early"), encoding="utf-8")
        target.write_text(template.format("external"), encoding="utf-8")
        before = snapshot()
        for linked in (True, False):
            if linked:
                entry.symlink_to("../external.yml")
            else:
                entry.write_bytes(target.read_bytes())
            for directory in (folder, equivalent, metadata):
                item = directory / entry.name
                for inputs in [(directory,), (item,), (early, item)]:
                    for mode in [(), ("--check",), ("--clean",)]:
                        result = generate(*inputs, *mode)
                        if result.returncode != 1 or "file stem" not in result.stdout or snapshot() != before:
                            errors.append(f"R2: {linked=} {inputs} {mode}: rc={result.returncode}, preserved={snapshot() == before}")
            entry.unlink()
        entry.symlink_to("../external.yml")
        target.write_text(template.format("linked"), encoding="utf-8")
        for directory in (folder, equivalent, metadata):
            for inputs in [(directory,), (directory / entry.name, early)]:
                if generate(*inputs, "--clean").returncode or generate(*inputs, "--check").returncode:
                    errors.append(f"R2: valid linked directory rejected: {inputs}")
        checker = "check_workflow.py"
        found = json.loads(invoke(checker, "--list-workflows").stdout)["workflows"]
        selected = json.loads(invoke(checker, "--workflow", "linked").stdout)
        if (not any(row["name"] == "linked" and row["valid"] for row in found)
                or not selected["valid"] or Path(selected["workflow_path"]) != target
                or snapshot()[manual] != before[manual] or (output / "wf-obsolete").exists()):
            errors.append("R2: linked directory discovery, resolution or cleanup failed")
        foreign = root / "foreign/.agents/workflows/foreign.yml"
        foreign.parent.mkdir(parents=True)
        foreign.write_text(template.format("foreign"), encoding="utf-8")
        before = snapshot()
        for inputs in [(early, foreign), (foreign,)]:
            if generate(*inputs, "--clean").returncode == 0 or snapshot() != before:
                errors.append("R2: ambiguous project inputs or foreign output accepted")
        extra = output / "wf-linked/handwritten.md"
        extra.write_text("keep", encoding="utf-8")
        before = snapshot()
        if generate(early, "--clean").returncode == 0 or snapshot() != before:
            errors.append("R2: cleanup damaged a directory with additional manual content")


def test_missing_project_output(errors):
    generator = SKILLS_DIR / "project-workflow/scripts/generate_workflow_skills.py"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        first = root / "A"
        workflows = first / ".agents/workflows"
        workflows.mkdir(parents=True)
        (workflows / "alpha.yml").write_text(
            "version: 2\nname: alpha\nsteps:\n  - id: audit\n    skills:\n"
            "      - name: code-review\n        instruction: Check.\n", encoding="utf-8")
        insensitive = workflows.with_name("WORKFLOWS").is_dir()
        cases = [".agents/skills", ".agents/sub/../SKILLS", ".agents/SkIlLs/deep/nested",
                 ".AGENTS/SKILLS", "alias/SKILLS", "alias/skills/missing/child",
                 "empty/.agents/SKILLS/deep", "missing/project/.agents/skills/nested"]

        def snapshot(project):
            state = {}
            for path in [project, *project.rglob("*")]:
                info = path.lstat()
                content = path.read_bytes() if path.is_file() else None
                state[path] = (info.st_dev, info.st_ino, info.st_mtime_ns, content)
            return state

        for mode in ("-B", "-BS"):
            for flags in ([], ["--check"], ["--clean"]):
                for name in cases:
                    with tempfile.TemporaryDirectory(dir=root) as temp:
                        other = Path(temp)
                        (other / ".agents/workflows").mkdir(parents=True)
                        (other / ".agents/sub").mkdir()
                        (other / "empty").mkdir()
                        (other / "manual.md").write_text("keep", encoding="utf-8")
                        (other / "alias").symlink_to(".agents", target_is_directory=True)
                        target = other / name
                        before = snapshot(other)
                        result = subprocess.run([sys.executable, mode, generator, workflows, "--out", target,
                                                 "--json", *flags], cwd=first, capture_output=True, text=True)
                        distinct = not insensitive and ("SKILLS" in name or "SkIlLs" in name)
                        if distinct:
                            if flags == ["--check"]:
                                if "drifted" not in result.stdout or snapshot(other) != before:
                                    errors.append(f"distinct output check failed: {name}")
                            elif result.returncode or not (target / "wf-alpha/SKILL.md").is_file():
                                errors.append(f"distinct output rejected: {name}, {result.stdout}")
                        elif (result.returncode != 1 or "different project" not in result.stdout
                              or snapshot(other) != before):
                            errors.append(f"unexpected first write: {name}, {mode}, {flags}, {result.stdout}")


def test_project_output_scope(errors):
    generator = SKILLS_DIR / "project-workflow/scripts/generate_workflow_skills.py"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        first, second = root / "A", root / "B"
        for project, name in ((first, "alpha"), (second, "obsolete")):
            folder = project / ".agents/workflows"
            folder.mkdir(parents=True)
            (project / ".agents/sub").mkdir()
            (folder / f"{name}.yml").write_text(
                f"version: 2\nname: {name}\nsteps:\n  - id: audit\n    skills:\n"
                "      - name: code-review\n        instruction: Check.\n", encoding="utf-8")

        def generate(project, output, *flags):
            return subprocess.run([sys.executable, "-B", generator, ".agents/workflows", "--out", output,
                                   "--json", *flags], cwd=project, capture_output=True, text=True)

        def snapshot():
            result = {}
            for path in [second, *second.rglob("*")]:
                info = path.lstat()
                data = path.read_bytes() if path.is_file() else None
                result[path] = (info.st_dev, info.st_ino, info.st_mtime_ns, data)
            return result

        output = second / ".agents/skills"
        alternate = second / ".agents/sub/../skills"
        alias = first / "alias"
        alias.symlink_to(second / ".agents", target_is_directory=True)
        before = snapshot()
        if generate(first, alternate, "--clean").returncode != 1 or snapshot() != before:
            errors.append("foreign project output was created before validation")
        generate(second, output).check_returncode()
        manual = output / "manual/SKILL.md"
        manual.parent.mkdir()
        manual.write_text("# Manual", encoding="utf-8")
        before = snapshot()
        for target in (output, alternate, alias / "skills", output / "manual"):
            for flags in ((), ("--check",), ("--clean",)):
                result = generate(first, target, *flags)
                if (result.returncode != 1 or "different project" not in result.stdout or snapshot() != before):
                    errors.append(f"foreign output not protected: {target}, {flags}, {result.stdout}")
        own = first / ".agents/sub/../skills"
        generate(first, own, "--clean").check_returncode()
        generate(first, own, "--check").check_returncode()
        if snapshot() != before or not (own / "wf-alpha/SKILL.md").is_file():
            errors.append("same-project generation did not preserve the other project")


def test_check_workflow(errors: list[str]) -> None:
    allowed_pstack_skills = {"how", "why", "tdd", "architect", "blast-radius"}
    allowed_external_skills = allowed_pstack_skills | {"write-notes-like-deepseek"}
    expected_workflows = {
        "docs-init.yml": (
            ["bootstrap", "author_initial_docs", "verify_init"],
            ["project-docs", "system-reference", "project-guides"],
            False,
        ),
        "docs-migrate.yml": (
            [
                "inventory_and_plan",
                "rebuild_governance",
                "refactor_standards",
                "migrate_reference_and_design",
                "migrate_guides",
                "verify_and_fix",
                "finalize_and_audit",
            ],
            ["project-docs", "engineering-standards", "system-reference", "system-design", "project-guides"],
            False,
        ),
        "docs-audit.yml": (
            ["fix_and_recheck"],
            ["project-docs", "system-reference", "project-guides", "engineering-standards", "system-design"],
            False,
        ),
        "code-cleanup.yml": (
            ["simplify", "review_and_fix"],
            ["code-simplification", "code-review"],
            False,
        ),
        "release.yml": (
            ["version", "evidence", "preview"],
            ["project-governance", "code-review"],
            False,
        ),
        "pr-delivery.yml": (
            ["review", "sync_reference", "audit_docs"],
            ["code-review", "system-reference", "project-docs"],
            False,
        ),
        "incident-to-standards.yml": (
            ["postmortem", "codify", "audit_docs"],
            ["incident-postmortem", "engineering-standards", "project-docs"],
            False,
        ),
        "bug-fix-pstack.yml": (
            ["investigate", "reproduce_and_fix", "review_and_fix", "sync_docs"],
            ["how", "why", "tdd", "blast-radius", "code-review", "system-reference", "project-docs"],
            True,
        ),
        "optimize-pstack.yml": (
            ["analyze_and_plan", "implement_with_tdd", "review_and_fix", "sync_docs"],
            ["how", "architect", "write-notes-like-deepseek", "tdd", "code-simplification", "blast-radius", "code-review", "system-reference", "project-docs"],
            True,
        ),
        "feature-dev-pstack.yml": (
            ["explore_and_design", "implement_with_tdd", "review_and_fix", "deliver_docs"],
            ["how", "system-design", "write-notes-like-deepseek", "architect", "tdd", "blast-radius", "code-review", "system-reference", "project-docs"],
            True,
        ),
    }
    # These review-first loops must leave the last reviewed snapshot ready for handoff.
    review_loops = {
        "bug-fix-pstack.yml": ("review_and_fix", "review_and_blast"),
        "code-cleanup.yml": ("review_and_fix", "review"),
        "docs-audit.yml": ("fix_and_recheck", "audit"),
        "docs-migrate.yml": ("verify_and_fix", "fidelity_review"),
        "feature-dev-pstack.yml": ("review_and_fix", "review_and_blast"),
        "optimize-pstack.yml": ("review_and_fix", "review_and_blast"),
    }
    workflows_dir = SKILLS_DIR / "project-workflow/assets/workflows"
    actual_workflows = sorted(
        p.name for p in workflows_dir.iterdir()
        if p.is_file() and p.suffix.lower() in (".yml", ".yaml")
    )
    if set(actual_workflows) != set(expected_workflows.keys()):
        errors.append(
            f"project-workflow/assets/workflows mismatch: disk={actual_workflows}, expected={sorted(expected_workflows.keys())}"
        )
    repo_skills = {
        p.name
        for p in SKILLS_DIR.iterdir()
        if p.is_dir() and not p.name.startswith(".") and not generate_workflow_skills.is_generated_skill_dir(p)
    }
    for filename in sorted(set(actual_workflows) | set(expected_workflows.keys())):
        sample = workflows_dir / filename
        if not sample.is_file():
            errors.append(f"Missing workflow sample: {sample.relative_to(ROOT)}")
            continue
        raw = sample.read_text(encoding="utf-8")

        # 1. Force stdlib parser path explicitly.
        try:
            parsed_std = check_workflow.load_yaml(raw, force_stdlib=True)
            steps, skills = check_workflow.validate(parsed_std)
            allow_external = filename.endswith("-pstack.yml")
            if filename in expected_workflows:
                exp_steps, exp_skills, allow_external = expected_workflows[filename]
                if steps != exp_steps:
                    errors.append(f"{filename} unexpected steps: {steps}")
                if skills != exp_skills:
                    errors.append(f"{filename} unexpected skills: {skills}")
            if filename in review_loops:
                loop_id, review_id = review_loops[filename]
                loop_step = next(step for step in parsed_std["steps"] if step["id"] == loop_id)
                loop = loop_step["loop"]
                review = loop["steps"][0]
                if loop["max_iterations"] != 5:
                    errors.append(f"{filename}: {loop_id} must allow five total review rounds")
                if (review["id"], review.get("context"), review.get("session")) != (review_id, "isolated", "reuse"):
                    errors.append(f"{filename}: {loop_id} must start with {review_id} in a reused isolated session")
                if loop["until"] != {"step": review_id, "field": "has_unresolved", "equals": False}:
                    errors.append(f"{filename}: {loop_id} must end only when the reviewer clears blockers")
                if filename == "docs-audit.yml":
                    repair = next((step for step in loop["steps"][1:] if step["id"] == "remediate_docs"), {})
                    if repair.get("confirm") != "before":
                        errors.append(f"{filename}: remediate_docs must keep its pre-write approval gate")
                    if repair.get("when") != {"step": review_id, "field": "has_unresolved", "equals": True}:
                        errors.append(f"{filename}: remediate_docs must run only after audit reports blockers")
            allowed = repo_skills | (allowed_external_skills if allow_external else set())
            unknown_skills = [s for s in skills if s not in allowed]
            if unknown_skills:
                errors.append(f"{filename} references disallowed or unknown skill(s): {unknown_skills}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"check_workflow stdlib validation of {filename} failed: {exc}")

        # 2. Subprocess CLI check (--json).
        proc = subprocess.run(
            [sys.executable, str(SKILLS_DIR / "project-workflow/scripts/check_workflow.py"), str(sample), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            errors.append(f"check_workflow CLI ({filename}) exited with {proc.returncode}: {proc.stdout} {proc.stderr}")
        else:
            payload = json.loads(proc.stdout)
            if not payload.get("valid"):
                errors.append(f"check_workflow CLI ({filename}) reported invalid: {payload}")

    # 3. Positive tests: v2 goal/outputs/done_criteria, `not`, `context: isolated`, apostrophes,
    #    indentless sequences, multi-line JSON/flow, and literal block `---` / `...` / `\t`.
    valid_cases = {
        "not_and_isolated": """
version: 2
name: check-not
steps:
  - id: first
    goal: Review diff independently.
    outputs:
      - Review report
    done_criteria:
      - Check correctness and test coverage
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
version: 2 # \tcomment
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
        "confirm_and_loop": """
version: 2
name: confirm-loop-demo
steps:
  - id: draft
    goal: Draft target design.
    confirm: after
    confirm_prompt: Confirm design before coding.
    outputs:
      - docs/design/proposal.md
    done_criteria:
      - Read system-design skill before authoring
    skills:
      - name: system-design
        instruction: Draft design.
  - id: fix_loop
    goal: Converge review findings.
    confirm: before
    loop:
      max_iterations: 3
      until:
        step: review
        field: has_unresolved
        equals: false
      steps:
        - id: review
          context: isolated
          session: reuse
          done_criteria:
            - Report all verified defects
          skills:
            - name: code-review
              instruction: Review diff.
        - id: fix
          when: {step: review, field: has_unresolved, equals: true}
          skills:
            - name: code-simplification
              instruction: Fix findings.
""",
        "loop_session_fresh": """
version: 2
name: loop-session-fresh
steps:
  - id: fix_loop
    loop:
      max_iterations: 2
      until: {step: review, field: has_unresolved, equals: false}
      steps:
        - id: review
          context: isolated
          session: fresh
          skills:
            - name: code-review
              instruction: Review diff fresh.
""",
        "with_skill_meta": """
version: 2
name: meta-demo
description: Demo workflow with optional skill metadata.
skill:
  name: wf-meta-demo
  display_name: 示例工作流
  short_description: 带可选 skill 元数据的示例工作流
  description: Use when running the end-to-end meta-demo workflow. Do not use for standalone tasks.
  default_prompt: 使用 $wf-meta-demo 激活并执行 meta-demo。
steps:
  - id: s1
    skills:
      - name: code-review
        instruction: Review diff.
""",
        "pretty_json": json.dumps(
            {
                "version": 2,
                "name": "json-demo",
                "steps": [
                    {
                        "id": "s1",
                        "goal": "Review diff.",
                        "outputs": ["Review summary"],
                        "done_criteria": ["Verified against source"],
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

    # Keep older v2 review loops with explicit limits and an implicit reuse session valid.
    legacy_review = valid_cases["confirm_and_loop"].replace("          session: reuse\n", "")
    for limit in (1, 2, 3):
        workflow = legacy_review.replace("max_iterations: 3", f"max_iterations: {limit}")
        try:
            parsed = check_workflow.load_yaml(workflow, force_stdlib=True)
            check_workflow.validate(parsed)
            if parsed["steps"][1]["loop"]["max_iterations"] != limit:
                errors.append(f"check_workflow did not preserve custom loop limit {limit}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"check_workflow rejected older v2 loop with limit {limit}: {exc}")

    # Also verify quoted frontmatter unwrapping in parse_frontmatter.
    fm, _ = parse_frontmatter(
        '---\nname: "demo-skill"\ndescription: "Use when testing. Do not use otherwise."\n---\n# Title\n',
        Path("SKILL.md"),
    )
    if fm.get("name") != "demo-skill":
        errors.append(f"parse_frontmatter failed to unwrap quotes: {fm}")

    invalid_cases = [
        ("legacy version 1 rejected", "version: 1\nname: a\nsteps:\n  - id: s\n    skills:\n      - name: x\n        instruction: y\n"),
        ("blank goal", "version: 2\nname: a\nsteps:\n  - id: s\n    goal: \"   \"\n    skills:\n      - name: x\n        instruction: y\n"),
        ("empty outputs list", "version: 2\nname: a\nsteps:\n  - id: s\n    outputs: []\n    skills:\n      - name: x\n        instruction: y\n"),
        ("non-string done_criteria item", "version: 2\nname: a\nsteps:\n  - id: s\n    done_criteria:\n      - 123\n    skills:\n      - name: x\n        instruction: y\n"),
        ("duplicate key", "version: 2\nversion: 2\nname: a\nsteps:\n  - id: s\n    skills:\n      - name: x\n        instruction: y\n"),
        ("yaml11 yes bool", "version: 2\nname: a\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: y\n  - id: s2\n    when: {step: s1, field: changed, equals: yes}\n    skills:\n      - name: x\n        instruction: y\n"),
        ("invalid context", "version: 2\nname: a\nsteps:\n  - id: s1\n    context: parallel\n    skills:\n      - name: x\n        instruction: y\n"),
        ("anchor alias", "version: 2\nname: a\nsteps:\n  - id: &ref s1\n    skills:\n      - name: x\n        instruction: y\n"),
        ("forward step ref", "version: 2\nname: a\nsteps:\n  - id: s1\n    when: {step: s2, field: changed, equals: true}\n    skills:\n      - name: x\n        instruction: y\n  - id: s2\n    skills:\n      - name: x\n        instruction: y\n"),
        ("tab indentation", "version: 2\nname: a\nsteps:\n\t- id: s1\n\t  skills:\n\t    - name: x\n\t      instruction: y\n"),
        ("multi doc after block", "version: 2\nname: a\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: |\n          ok\n---\nversion: 2\n"),
        ("trailing after quote", "version: 2\nname: \"a\" trailing\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: y\n"),
        ("two flows on one line", "{version: 2} {name: a}\n"),
        ("invalid confirm value", "version: 2\nname: a\nsteps:\n  - id: s1\n    confirm: always\n    skills:\n      - name: x\n        instruction: y\n"),
        ("confirm_prompt without confirm", "version: 2\nname: a\nsteps:\n  - id: s1\n    confirm_prompt: Continue?\n    skills:\n      - name: x\n        instruction: y\n"),
        ("step with both skills and loop", "version: 2\nname: a\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: y\n    loop:\n      max_iterations: 2\n      until: {step: r, field: has_unresolved, equals: false}\n      steps:\n        - id: r\n          skills:\n            - name: x\n              instruction: y\n"),
        ("step with neither skills nor loop", "version: 2\nname: a\nsteps:\n  - id: s1\n"),
        ("loop step setting context", "version: 2\nname: a\nsteps:\n  - id: s1\n    context: isolated\n    loop:\n      max_iterations: 2\n      until: {step: r, field: has_unresolved, equals: false}\n      steps:\n        - id: r\n          skills:\n            - name: x\n              instruction: y\n"),
        ("nested loop rejected", "version: 2\nname: a\nsteps:\n  - id: s1\n    loop:\n      max_iterations: 2\n      until: {step: inner, field: status, equals: completed}\n      steps:\n        - id: inner\n          loop:\n            max_iterations: 2\n            until: {step: leaf, field: status, equals: completed}\n            steps:\n              - id: leaf\n                skills:\n                  - name: x\n                    instruction: y\n"),
        ("loop max_iterations too high", "version: 2\nname: a\nsteps:\n  - id: s1\n    loop:\n      max_iterations: 6\n      until: {step: r, field: has_unresolved, equals: false}\n      steps:\n        - id: r\n          skills:\n            - name: x\n              instruction: y\n"),
        ("loop max_iterations bool rejected", "version: 2\nname: a\nsteps:\n  - id: s1\n    loop:\n      max_iterations: true\n      until: {step: r, field: has_unresolved, equals: false}\n      steps:\n        - id: r\n          skills:\n            - name: x\n              instruction: y\n"),
        ("loop until referencing outer step", "version: 2\nname: a\nsteps:\n  - id: prep\n    skills:\n      - name: x\n        instruction: y\n  - id: s1\n    loop:\n      max_iterations: 2\n      until: {step: prep, field: status, equals: completed}\n      steps:\n        - id: r\n          skills:\n            - name: x\n              instruction: y\n"),
        ("loop inner id collides with outer step", "version: 2\nname: a\nsteps:\n  - id: s1\n    loop:\n      max_iterations: 2\n      until: {step: done, field: status, equals: completed}\n      steps:\n        - id: done\n          skills:\n            - name: x\n              instruction: y\n  - id: done\n    skills:\n      - name: x\n        instruction: y\n"),
        ("loop inner forward ref", "version: 2\nname: a\nsteps:\n  - id: s1\n    loop:\n      max_iterations: 2\n      until: {step: r2, field: status, equals: completed}\n      steps:\n        - id: r1\n          when: {step: r2, field: changed, equals: true}\n          skills:\n            - name: x\n              instruction: y\n        - id: r2\n          skills:\n            - name: x\n              instruction: y\n"),
        ("session outside loop rejected", "version: 2\nname: a\nsteps:\n  - id: s1\n    context: isolated\n    session: reuse\n    skills:\n      - name: x\n        instruction: y\n"),
        ("session on loop container rejected", "version: 2\nname: a\nsteps:\n  - id: s1\n    session: reuse\n    loop:\n      max_iterations: 2\n      until: {step: r, field: has_unresolved, equals: false}\n      steps:\n        - id: r\n          context: isolated\n          skills:\n            - name: x\n              instruction: y\n"),
        ("session without isolated context rejected", "version: 2\nname: a\nsteps:\n  - id: s1\n    loop:\n      max_iterations: 2\n      until: {step: r, field: has_unresolved, equals: false}\n      steps:\n        - id: r\n          context: shared\n          session: reuse\n          skills:\n            - name: x\n              instruction: y\n"),
        ("invalid session value rejected", "version: 2\nname: a\nsteps:\n  - id: s1\n    loop:\n      max_iterations: 2\n      until: {step: r, field: has_unresolved, equals: false}\n      steps:\n        - id: r\n          context: isolated\n          session: sticky\n          skills:\n            - name: x\n              instruction: y\n"),
        ("unknown skill meta field rejected", "version: 2\nname: a\nskill:\n  extra: nope\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: y\n"),
        ("invalid skill meta name rejected", "version: 2\nname: a\nskill:\n  name: Bad_Name\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: y\n"),
        ("blank skill meta description rejected", "version: 2\nname: a\nskill:\n  description: \"   \"\nsteps:\n  - id: s1\n    skills:\n      - name: x\n        instruction: y\n"),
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

    # 4. Built-in skill catalog validation, workflow coverage, and --resolve regression tests.
    sample_catalog = SKILLS_DIR / "project-workflow/assets/skills.yml"
    try:
        cat_parsed = check_workflow.load_yaml(sample_catalog.read_text(encoding="utf-8"), force_stdlib=True)
        cat_skills = check_workflow.validate_catalog(cat_parsed)
        missing_repo_skills = sorted(repo_skills - set(cat_skills))
        if missing_repo_skills:
            errors.append(f"assets/skills.yml missing repo skill(s): {missing_repo_skills}")
        missing_external_skills = sorted(allowed_external_skills - set(cat_skills))
        if missing_external_skills:
            errors.append(f"assets/skills.yml missing external workflow skill(s): {missing_external_skills}")
        for pskill in sorted(allowed_pstack_skills & set(cat_skills)):
            if cat_skills[pskill]["source"] != "backnotprop/pstack":
                errors.append(f"assets/skills.yml {pskill} expected source backnotprop/pstack, got {cat_skills[pskill]['source']}")
        if "write-notes-like-deepseek" in cat_skills and cat_skills["write-notes-like-deepseek"]["source"] != "czm15053/write-notes-like-deepseek":
            errors.append(
                f"assets/skills.yml write-notes-like-deepseek expected source czm15053/write-notes-like-deepseek, "
                f"got {cat_skills['write-notes-like-deepseek']['source']}"
            )
        # Zero-zombie guard: every external skill registered in assets/skills.yml must either be
        # used in a built-in workflow or documented in project-workflow/references/skill-registry.md.
        workflow_used_skills = {
            s
            for _, exp_skills, _ in expected_workflows.values()
            for s in exp_skills
        }
        registry_doc = (SKILLS_DIR / "project-workflow/references/skill-registry.md").read_text(encoding="utf-8")
        for name, info in cat_skills.items():
            if info["source"] == "devloom1024/skills":
                continue
            if name not in workflow_used_skills and f"`{name}`" not in registry_doc:
                errors.append(
                    f"assets/skills.yml zombie external skill {name!r}: not used in built-in workflows "
                    "and not documented in project-workflow/references/skill-registry.md"
                )
    except Exception as exc:  # noqa: BLE001
        errors.append(f"assets/skills.yml validation failed: {exc}")

    cat_cli = subprocess.run(
        [sys.executable, str(SKILLS_DIR / "project-workflow/scripts/check_workflow.py"), "--check-catalog", str(sample_catalog), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if cat_cli.returncode != 0 or not json.loads(cat_cli.stdout).get("valid"):
        errors.append(f"check_workflow --check-catalog failed: rc={cat_cli.returncode} out={cat_cli.stdout} err={cat_cli.stderr}")

    # Empty catalog is valid.
    try:
        empty_skills = check_workflow.validate_catalog(
            check_workflow.load_yaml("version: 1\nskills: {}\n", force_stdlib=True)
        )
        if empty_skills != {}:
            errors.append(f"empty catalog returned unexpected entries: {empty_skills}")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"empty catalog rejected unexpectedly: {exc}")

    invalid_catalogs = [
        ("unknown install_cmd field", "version: 1\nskills:\n  a:\n    source: org/repo\n    install_cmd: rm -rf /\n"),
        ("shell metachar in source", "version: 1\nskills:\n  a:\n    source: \"org/repo;id\"\n"),
        ("http source rejected", "version: 1\nskills:\n  a:\n    source: http://example.com/org/repo\n"),
        ("credentials in url", "version: 1\nskills:\n  a:\n    source: https://user:pass@github.com/org/repo\n"),
        ("path traversal in url", "version: 1\nskills:\n  a:\n    source: https://github.com/org/../repo\n"),
        ("invalid ref prefix", "version: 1\nskills:\n  a:\n    source: org/repo\n    ref: --evil\n"),
        ("ref traversal", "version: 1\nskills:\n  a:\n    source: org/repo\n    ref: main..head\n"),
        ("ref conflicts with tree url", "version: 1\nskills:\n  a:\n    source: https://github.com/org/repo/tree/main\n    ref: v1\n"),
        ("invalid install mode", "version: 1\nskills:\n  a:\n    source: org/repo\n    install: everything\n"),
        ("bad catalog version", "version: 2\nskills: {}\n"),
    ]
    for label, bad_cat in invalid_catalogs:
        try:
            check_workflow.validate_catalog(check_workflow.load_yaml(bad_cat, force_stdlib=True))
        except check_workflow.InvalidWorkflow:
            pass
        except Exception as exc:  # noqa: BLE001
            errors.append(f"catalog {label}: unexpected exception {type(exc).__name__}: {exc}")
        else:
            errors.append(f"catalog {label}: expected InvalidWorkflow but passed!")

    # All built-in pstack workflows must resolve completely via built-in catalog with zero unknown skills.
    with tempfile.TemporaryDirectory() as empty_tmp:
        for pstack_wf in ("bug-fix-pstack.yml", "optimize-pstack.yml", "feature-dev-pstack.yml"):
            p_proc = subprocess.run(
                [
                    sys.executable,
                    str(SKILLS_DIR / "project-workflow/scripts/check_workflow.py"),
                    str(workflows_dir / pstack_wf),
                    "--resolve",
                    "--project-root",
                    empty_tmp,
                    "--no-global",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if p_proc.returncode != 3:
                errors.append(f"built-in resolve for {pstack_wf} expected rc=3, got {p_proc.returncode}: {p_proc.stdout}")
            else:
                p_payload = json.loads(p_proc.stdout)
                p_res = p_payload.get("resolution", {})
                if p_res.get("missing_unknown"):
                    errors.append(f"built-in resolve for {pstack_wf} has unknown skills: {p_res['missing_unknown']}")

    # End-to-end resolution test covering local, global, skills-lock.json priority over catalog,
    # built-in catalog fallback, custom --catalog with ref + install: all deduplication,
    # --no-catalog, lockfile_restore_command, and post-install ready=True.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        wf_path = root / ".agents/workflows/demo.yml"
        wf_path.parent.mkdir(parents=True)
        wf_path.write_text(
            "version: 2\nname: resolve-demo\nsteps:\n"
            "  - id: s1\n    skills:\n"
            "      - name: local-skill\n        instruction: Use local.\n"
            "      - name: global-skill\n        instruction: Use global.\n"
            "      - name: lock-skill\n        instruction: Use lockfile.\n"
            "      - name: blast-radius\n        instruction: Use lockfile override or built-in catalog.\n"
            "      - name: how\n        instruction: Use built-in catalog.\n"
            "      - name: mystery-skill\n        instruction: Unknown.\n",
            encoding="utf-8",
        )
        (root / ".agents/skills/local-skill").mkdir(parents=True)
        (root / ".agents/skills/local-skill/SKILL.md").write_text("# local\n", encoding="utf-8")

        fake_global = root / "_fake_global_skills"
        (fake_global / "global-skill").mkdir(parents=True)
        (fake_global / "global-skill/SKILL.md").write_text("# global\n", encoding="utf-8")

        # Project skills-lock.json takes priority over built-in catalog (e.g. forked blast-radius).
        (root / "skills-lock.json").write_text(
            json.dumps({
                "version": 2,
                "skills": {
                    "lock-skill": {"source": "acme/lock-skills", "sourceType": "github"},
                    "blast-radius": {"source": "internal-fork/pstack", "sourceType": "github", "commit": "abc1234"},
                },
            }),
            encoding="utf-8",
        )

        res_proc = subprocess.run(
            [
                sys.executable,
                str(SKILLS_DIR / "project-workflow/scripts/check_workflow.py"),
                str(wf_path),
                "--resolve",
                "--global-dir",
                str(fake_global),
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if res_proc.returncode != 3:
            errors.append(f"check_workflow --resolve expected rc=3, got {res_proc.returncode}: {res_proc.stdout} {res_proc.stderr}")
        else:
            payload = json.loads(res_proc.stdout)
            res = payload.get("resolution", {})
            avail_names = [(a["name"], a["scope"]) for a in res.get("available", [])]
            inst = {i["name"]: i for i in res.get("missing_installable", [])}
            expected_inst_kinds = {
                "lock-skill": "lockfile",
                "blast-radius": "lockfile",
                "how": "catalog",
            }
            actual_inst_kinds = {k: v["from"] for k, v in inst.items()}
            if (
                not payload.get("valid")
                or payload.get("ready") is not False
                or avail_names != [("local-skill", "project"), ("global-skill", "global")]
                or actual_inst_kinds != expected_inst_kinds
                or res.get("missing_unknown") != ["mystery-skill"]
                or res.get("lockfile") != "skills-lock.json"
                or not res.get("catalog")
                or res.get("lockfile_restore_command") is not None
            ):
                errors.append(f"check_workflow --resolve unexpected payload: {payload}")
            elif (
                inst["blast-radius"]["install_project"]
                != ["npx", "--yes", "skills", "add", "https://github.com/internal-fork/pstack/tree/abc1234", "--skill", "blast-radius", "-y"]
                or inst["lock-skill"].get("lockfile_restore") != ["npx", "--yes", "skills", "install"]
                or inst["how"]["install_project"]
                != ["npx", "--yes", "skills", "add", "backnotprop/pstack", "--skill", "how", "-y"]
            ):
                errors.append(f"check_workflow --resolve unexpected install commands: {inst}")

        # Verify --no-catalog moves catalog-only skills to missing_unknown and enables lockfile_restore_command.
        nocat_proc = subprocess.run(
            [
                sys.executable,
                str(SKILLS_DIR / "project-workflow/scripts/check_workflow.py"),
                str(wf_path),
                "--resolve",
                "--no-catalog",
                "--global-dir",
                str(fake_global),
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if nocat_proc.returncode != 3:
            errors.append(f"check_workflow --no-catalog expected rc=3, got {nocat_proc.returncode}")
        else:
            nc_res = json.loads(nocat_proc.stdout).get("resolution", {})
            if (
                nc_res.get("missing_unknown") != ["how", "mystery-skill"]
                or nc_res.get("lockfile_restore_command") != ["npx", "--yes", "skills", "install"]
            ):
                errors.append(f"check_workflow --no-catalog unexpected resolution: {nc_res}")

        # Verify custom --catalog with install: all deduplicates repeated commands.
        custom_cat = root / "custom-catalog.yml"
        custom_cat.write_text(
            "version: 1\nskills:\n"
            "  how:\n    source: org/suite\n    install: all\n"
            "  mystery-skill:\n    source: org/suite\n    install: all\n",
            encoding="utf-8",
        )
        cc_proc = subprocess.run(
            [
                sys.executable,
                str(SKILLS_DIR / "project-workflow/scripts/check_workflow.py"),
                str(wf_path),
                "--resolve",
                "--catalog",
                str(custom_cat),
                "--global-dir",
                str(fake_global),
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if cc_proc.returncode != 3:
            errors.append(f"check_workflow --catalog expected rc=3, got {cc_proc.returncode}")
        else:
            cc_res = json.loads(cc_proc.stdout).get("resolution", {})
            suite_cmds = [c for c in cc_res.get("commands_project", []) if "org/suite" in c]
            if cc_res.get("missing_unknown") != [] or suite_cmds != [["npx", "--yes", "skills", "add", "org/suite", "--skill", "*", "-y"]]:
                errors.append(f"check_workflow --catalog install: all dedupe mismatch: {cc_res}")

        # After installing remaining skills into project .agents/skills/, exit code becomes 0 and ready=True.
        for rel_dir in ("lock-skill", "blast-radius", "how", "mystery-skill"):
            d = root / ".agents/skills" / rel_dir
            d.mkdir(parents=True, exist_ok=True)
            (d / "SKILL.md").write_text(f"# {rel_dir}\n", encoding="utf-8")

        ready_proc = subprocess.run(
            [
                sys.executable,
                str(SKILLS_DIR / "project-workflow/scripts/check_workflow.py"),
                str(wf_path),
                "--resolve",
                "--global-dir",
                str(fake_global),
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if ready_proc.returncode != 0 or not json.loads(ready_proc.stdout).get("ready"):
            errors.append(f"check_workflow --resolve after install expected rc=0 & ready=True: {ready_proc.returncode} {ready_proc.stdout}")


def lint_atomic_skill_external_isolation(errors: list[str], root: Path = ROOT) -> None:
    """Ensure atomic skills (all skills except project-workflow) stay decoupled from external workflow skills."""
    skills_dir = root / "skills"
    catalog_path = skills_dir / "project-workflow/assets/skills.yml"
    if not catalog_path.is_file():
        return
    cat_skills = check_workflow.validate_catalog(
        check_workflow.load_yaml(catalog_path.read_text(encoding="utf-8"), force_stdlib=True)
    )
    # Only project-docs is allowed to reference the ADR/Notes adapter (write-notes-like-deepseek);
    # all other external workflow skills (such as pstack) belong exclusively in project-workflow.
    external_workflow_skills = sorted(
        name
        for name, info in cat_skills.items()
        if info["source"] != "devloom1024/skills" and name != "write-notes-like-deepseek"
    )
    pstack_re = re.compile(r"\bpstack\b", re.IGNORECASE)
    skill_token_res = [
        (name, re.compile(rf"`{re.escape(name)}`"))
        for name in external_workflow_skills
    ]
    excluded_parts = {".git", ".cache", "__pycache__", ".venv", ".DS_Store"}
    for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
        if skill_dir.name == "project-workflow" or generate_workflow_skills.is_generated_skill_dir(skill_dir):
            continue
        for path in sorted(skill_dir.rglob("*")):
            if not path.is_file() or (set(path.relative_to(root).parts) & excluded_parts):
                continue
            if path.suffix.lower() not in {".md", ".yml", ".yaml"}:
                continue
            rel = path.relative_to(root)
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if pstack_re.search(line):
                    errors.append(
                        f"{rel}:{lineno}: atomic skill must not couple to external workflow suite 'pstack' "
                        "(keep external workflow skills inside project-workflow)"
                    )
                for ext_name, token_re in skill_token_res:
                    if token_re.search(line):
                        errors.append(
                            f"{rel}:{lineno}: atomic skill must not reference external workflow skill `{ext_name}` "
                            "(keep external workflow skills inside project-workflow)"
                        )


def test_atomic_skill_external_isolation(errors: list[str]) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp).resolve()
        (repo / "skills/project-workflow/assets").mkdir(parents=True)
        (repo / "skills/project-workflow/assets/skills.yml").write_text(
            "version: 1\nskills:\n  correct:\n    source: backnotprop/pstack\n  write-notes-like-deepseek:\n    source: czm15053/write-notes-like-deepseek\n",
            encoding="utf-8",
        )
        (repo / "skills/demo-atomic").mkdir(parents=True)
        (repo / "skills/demo-atomic/SKILL.md").write_text(
            "# Demo\n\nUse `write-notes-like-deepseek` if needed.\nAlso call `correct` from pstack.\n",
            encoding="utf-8",
        )
        found: list[str] = []
        lint_atomic_skill_external_isolation(found, root=repo)
        if len(found) != 2 or not any("`correct`" in err for err in found) or not any("'pstack'" in err for err in found):
            errors.append(f"test_atomic_skill_external_isolation mismatch: got {found}")


def test_workflow_discovery_and_generation(errors: list[str]) -> None:
    check_script = SKILLS_DIR / "project-workflow/scripts/check_workflow.py"
    gen_script = SKILLS_DIR / "project-workflow/scripts/generate_workflow_skills.py"

    # 1. Built-in generated wf-* skills in this repository must have zero drift.
    drift_proc = subprocess.run(
        [sys.executable, str(gen_script), "--out", str(SKILLS_DIR), "--check", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if drift_proc.returncode != 0:
        errors.append(
            f"generate_workflow_skills --check failed (rc={drift_proc.returncode}): {drift_proc.stdout} {drift_proc.stderr}"
        )
    else:
        drift_payload = json.loads(drift_proc.stdout)
        if not drift_payload.get("ok") or drift_payload.get("drifted"):
            errors.append(f"generate_workflow_skills --check reported drift: {drift_payload}")

    # 2. --list-workflows and --workflow <name> discovery (builtin + project override + custom + invalid).
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp).resolve()
        wf_dir = proj / ".agents/workflows"
        wf_dir.mkdir(parents=True)

        # Built-in fallback before project override.
        builtin_proc = subprocess.run(
            [sys.executable, str(check_script), "--workflow", "pr-delivery", "--project-root", str(proj), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        if builtin_proc.returncode != 0:
            errors.append(f"check_workflow --workflow builtin failed: {builtin_proc.stdout} {builtin_proc.stderr}")
        else:
            b_payload = json.loads(builtin_proc.stdout)
            if not b_payload.get("valid") or b_payload.get("workflow_source") != "builtin":
                errors.append(f"check_workflow --workflow builtin unexpected payload: {b_payload}")

        # Add project override for pr-delivery and a custom underscore workflow.
        (wf_dir / "pr-delivery.yml").write_text(
            "version: 2\nname: pr-delivery\ndescription: Project custom override.\nsteps:\n"
            "  - id: only_review\n    skills:\n      - name: code-review\n        instruction: Review diff.\n",
            encoding="utf-8",
        )
        (wf_dir / "custom_flow.yml").write_text(
            "version: 2\nname: custom_flow\ndescription: Custom project workflow.\nsteps:\n"
            "  - id: step_one\n    skills:\n      - name: code-review\n        instruction: Run custom step.\n",
            encoding="utf-8",
        )

        override_proc = subprocess.run(
            [sys.executable, str(check_script), "--workflow", "pr-delivery", "--project-root", str(proj), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        if override_proc.returncode != 0:
            errors.append(f"check_workflow --workflow override failed: {override_proc.stdout} {override_proc.stderr}")
        else:
            o_payload = json.loads(override_proc.stdout)
            if (
                not o_payload.get("valid")
                or o_payload.get("workflow_source") != "project"
                or o_payload.get("steps") != ["only_review"]
            ):
                errors.append(f"check_workflow --workflow override unexpected payload: {o_payload}")

        missing_proc = subprocess.run(
            [sys.executable, str(check_script), "--workflow", "nonexistent-flow", "--project-root", str(proj), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        if missing_proc.returncode != 2:
            errors.append(f"check_workflow --workflow missing expected rc=2, got {missing_proc.returncode}")

        traversal_proc = subprocess.run(
            [sys.executable, str(check_script), "--workflow", "../evil", "--project-root", str(proj), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        if traversal_proc.returncode != 1:
            errors.append(f"check_workflow --workflow traversal expected rc=1, got {traversal_proc.returncode}")

        list_proc = subprocess.run(
            [sys.executable, str(check_script), "--list-workflows", "--project-root", str(proj), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        if list_proc.returncode != 0:
            errors.append(f"check_workflow --list-workflows failed: {list_proc.stdout} {list_proc.stderr}")
        else:
            l_payload = json.loads(list_proc.stdout)
            by_name = {w["name"]: w for w in l_payload.get("workflows", [])}
            if (
                "pr-delivery" not in by_name
                or by_name["pr-delivery"]["source"] != "project"
                or not by_name["pr-delivery"]["overrides_builtin"]
                or "custom_flow" not in by_name
                or by_name["custom_flow"]["source"] != "project"
                or by_name["custom_flow"]["skill_name"] != "wf-custom-flow"
                or "docs-init" not in by_name
                or by_name["docs-init"]["source"] != "builtin"
            ):
                errors.append(f"check_workflow --list-workflows unexpected entries: {by_name}")

        alias = wf_dir / "alias.yml"
        alias.write_bytes((wf_dir / "custom_flow.yml").read_bytes())
        listing = check_workflow.list_workflows(project_root=proj)
        if any(item["valid"] for item in listing["workflows"] if item["name"] == "alias"):
            errors.append("workflow discovery accepted a mismatched file name")
        for command in ([check_script, "--workflow", "alias", "--project-root", proj],
                        [gen_script, alias, "--out", proj / "invalid"]):
            result = subprocess.run([sys.executable, *command, "--json"], capture_output=True, text=True)
            if result.returncode != 1 or "file stem" not in result.stdout:
                errors.append(f"invalid project entry point accepted: {result.stdout} {result.stderr}")
        alias.unlink()

        # 3. Project-side thin skill generation, --check drift/extra/stale detection, --clean safety, and overwrite guard.
        out_skills = proj / ".agents/skills"
        handwritten = out_skills / "custom-manual"
        handwritten.mkdir(parents=True)
        (handwritten / "SKILL.md").write_text("# Manual Skill\n", encoding="utf-8")

        gen_proc = subprocess.run(
            [sys.executable, str(gen_script), str(wf_dir / "custom_flow.yml"), "--out", str(out_skills), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        if gen_proc.returncode != 0:
            errors.append(f"generate_workflow_skills custom generation failed: {gen_proc.stdout} {gen_proc.stderr}")
        else:
            gen_md = out_skills / "wf-custom-flow/SKILL.md"
            gen_openai = out_skills / "wf-custom-flow/agents/openai.yaml"
            if not gen_md.is_file() or not gen_openai.is_file():
                errors.append("generate_workflow_skills did not create expected wf-custom-flow files")
            else:
                md_text = gen_md.read_text(encoding="utf-8")
                fm, _ = parse_frontmatter(md_text, gen_md)
                if (
                    fm.get("name") != "wf-custom-flow"
                    or not fm.get("description", "").startswith("Use when ")
                    or "Do not use " not in fm.get("description", "")
                    or CJK_RE.search(fm.get("description", ""))
                    or "--workflow custom_flow" not in md_text
                ):
                    errors.append(f"generated wf-custom-flow SKILL.md failed contract checks: {fm}")
                if "$wf-custom-flow" not in gen_openai.read_text(encoding="utf-8"):
                    errors.append("generated wf-custom-flow openai.yaml missing $wf-custom-flow")

            # Extra file inside generated thin wrapper must fail --check.
            extra_file = out_skills / "wf-custom-flow/extra.yml"
            extra_file.write_text("stale: true\n", encoding="utf-8")
            extra_chk = subprocess.run(
                [sys.executable, str(gen_script), str(wf_dir / "custom_flow.yml"), "--out", str(out_skills), "--check", "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            if extra_chk.returncode != 1:
                errors.append(f"generate_workflow_skills --check did not catch extra file: rc={extra_chk.returncode}")
            extra_file.unlink()

            # Stale generated directory is detected by --check and removed by --clean without touching manual skill.
            stale = generate_workflow_skills.sync_workflow_skills([wf_dir / "pr-delivery.yml"], out_skills, check=True)
            if stale["ok"] or not any("wf-custom-flow/ (stale" in path for path in stale["drifted"]):
                errors.append(f"stale shortcut was missed: {stale}")
            clean_proc = subprocess.run(
                [sys.executable, str(gen_script), str(wf_dir / "pr-delivery.yml"), "--out", str(out_skills), "--clean", "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            if (
                clean_proc.returncode != 0
                or (out_skills / "wf-custom-flow").exists()
                or not (out_skills / "wf-pr-delivery/SKILL.md").is_file()
                or not (handwritten / "SKILL.md").is_file()
            ):
                errors.append(f"generate_workflow_skills --clean failed or damaged manual skill: {clean_proc.stdout} {clean_proc.stderr}")

            # Refusing to overwrite a handwritten skill directory without --force.
            (wf_dir / "collide.yml").write_text(
                "version: 2\nname: collide\nskill:\n  name: custom-manual\nsteps:\n"
                "  - id: s1\n    skills:\n      - name: code-review\n        instruction: Check.\n",
                encoding="utf-8",
            )
            collide_proc = subprocess.run(
                [sys.executable, str(gen_script), str(wf_dir / "collide.yml"), "--out", str(out_skills), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            if collide_proc.returncode != 2:
                errors.append(f"generate_workflow_skills should refuse overwriting manual skill (rc=2), got {collide_proc.returncode}")


def governance_cli(errors, root, script, *args, expected=0):
    tool = SKILLS_DIR / "project-governance/scripts" / script
    result = subprocess.run([sys.executable, "-BS", tool, args[0], root, *args[1:]], capture_output=True, text=True)
    if result.returncode != expected or "Traceback" in result.stderr:
        errors.append(f"{script} {args}: expected {expected}, got {result.returncode}, {result.stderr}")
    return result.stdout


def test_governance(errors):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        script = "governance.py"
        governance_cli(errors, root, script, "check", expected=1)
        if list(root.iterdir()):
            errors.append("read-only check created files")
        governance_cli(errors, root, script, "init")
        governance_cli(errors, root, script, "check")
        pr = root / ".github/pull_request_template.md"
        custom = root / "PULL_REQUEST_TEMPLATE.md"
        pr.rename(custom)
        custom.write_text("# Custom validation", encoding="utf-8")
        forms = root / ".github/ISSUE_TEMPLATE"
        (forms / "bug.yml").rename(forms / "defect.yml")
        (forms / "task.yml").unlink()
        cfg = root / "rules.json"
        settings = {"paths": {"bug": ".github/ISSUE_TEMPLATE/defect.yml"},
                    "required": {"pr": ["Custom"]}, "fields": {"task": {"area": "Area"}}}
        cfg.write_text(json.dumps(settings), encoding="utf-8")
        args = ("--config", cfg.name)
        governance_cli(errors, root, script, "init", *args)
        task = forms / "task.yml"
        if "Area" not in task.read_text() or custom.read_text() != "# Custom validation" or pr.exists():
            errors.append("custom fields or PR preservation failed")
        if json.loads(governance_cli(errors, root, script, "init", *args))["created"]:
            errors.append("second initialization changed files")
        (root / "CONTRIBUTING.md").unlink()
        for invalid in ({"paths": {"pr": "../escape.md"}}, {"fields": {"task": {"bad id": "x"}}},
                        {"paths": {"pr": "CONTRIBUTING.md"}}, {"unexpected": True}):
            cfg.write_text(json.dumps(invalid), encoding="utf-8")
            governance_cli(errors, root, script, "init", *args, expected=1)
        cfg.write_text(json.dumps(settings), encoding="utf-8")
        task.write_text("name: Broken\nbody: []", encoding="utf-8")
        governance_cli(errors, root, script, "init", *args, expected=1)
        if (root / "CONTRIBUTING.md").exists():
            errors.append("invalid configuration or form caused partial creation")


def test_form_conflicts(errors):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cfg = root / "rules.json"
        script = "governance.py"
        cfg.write_text(json.dumps({"paths": {"bug": ".github/ISSUE_TEMPLATE/config.yml"}}), encoding="utf-8")
        for action in ("init", "check"):
            governance_cli(errors, root, script, action, "--config", cfg.name, expected=1)
        if (root / ".github").exists():
            errors.append("G1: wrote files before rejecting reserved form path")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        forms = root / ".github/ISSUE_TEMPLATE"
        forms.mkdir(parents=True)
        custom = forms / "defect.yml"
        original = "name: Bug\ndescription: Custom report\nbody:\n  - type: input\n    attributes: {label: Steps}\n"
        custom.write_text(original, encoding="utf-8")
        (forms / "config.yml").write_text("blank_issues_enabled: false\n", encoding="utf-8")
        governance_cli(errors, root, script, "init")
        if (forms / "bug.yml").exists() or custom.read_text() != original:
            errors.append("G2: did not reuse existing form by its display name")
        duplicate = forms / "custom.yml"
        duplicate.write_text(original, encoding="utf-8")
        for action in ("init", "check"):
            governance_cli(errors, root, script, action, expected=1)
        duplicate.unlink()
        cfg = root / "rules.json"
        cfg.write_text(json.dumps({"paths": {"bug": ".github/ISSUE_TEMPLATE/defect.yml"}}), encoding="utf-8")
        for field in ("  - type: input\n    attributes: {label: Steps}\n",
                      "  - type: dropdown\n    attributes: {label: Platform, options: [Mac, Mac]}\n"):
            custom.write_text(original + field, encoding="utf-8")
            governance_cli(errors, root, script, "check", "--config", cfg.name, expected=1)


def test_changelog(errors):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        version = root / "VERSION"
        log = root / "CHANGELOG.md"
        version.write_text("1.0.0", encoding="utf-8")
        (root / "Cargo.toml").write_text('[package]\nversion = "1.0.0"\n', encoding="utf-8")
        (root / "package.json").write_text('{"version":"1.0.0"}', encoding="utf-8")

        def run(*args, action="check", source="VERSION", expected=0):
            return governance_cli(errors, root, "changelog.py", action, "--source", source, *args, expected=expected)

        run(action="init")
        run("--impact", "internal", "--reason", "tests only")
        run("--impact", "internal", expected=1)
        run("--impact", "visible", "--entry", "Export", expected=1)
        run("--source", "package.json", expected=1)
        pending = "## [Unreleased]\n### Added\n- Export\n"
        log.write_text(pending, encoding="utf-8")
        run(action="init")
        run("--impact", "visible", "--entry", "Export")
        run("--phase", "release", expected=1)
        if log.read_text() != pending:
            errors.append("existing changelog changed")
        header = "## [Unreleased]\n"
        release = "## [1.0.0] - 2026-01-01\n### Added\n- Export\n"
        history = release + release.replace("1.0.0", "1.0.0-rc.10") + release.replace("1.0.0", "1.0.0-rc.2")
        log.write_text(header + history, encoding="utf-8")
        for source in ("VERSION", "Cargo.toml", "package.json"):
            preview = run("--phase", "release", source=source, action="preview")
            if preview.count("- Export") != 1 or "1.0.0" not in preview:
                errors.append(f"invalid release preview for {source}")
        entries = ["Support `<!--` markers", "Fix sync crash", "Support `-->` markers"]
        source = header + release.replace("- Export", "\n".join("- " + item for item in entries))
        log.write_text(source, encoding="utf-8")
        preview = run("--phase", "release", action="preview")
        if [line[2:] for line in preview.splitlines() if line.startswith("- ")] != entries:
            errors.append(f"C1: preview lost entries: {preview}")
        run("--phase", "release", "--impact", "visible", "--entry", entries[1])
        run("--phase", "release", "--impact", "visible", "--entry", "Missing", "--entry", entries[0], expected=1)
        run("--phase", "release", "--impact", "visible", "--entry", entries[0], "--entry", entries[1])
        escaped = [r"Support \<!--", "Fix sync crash", "Support -->"]
        prefix = header + "## [1.0.0] - 2026-01-01\n### Fixed\n"
        for items in (escaped, [*escaped, r"Odd \\\<!--", "Literal ``<!--``", r"Even \\" ]):
            body = "\n".join("- " + item for item in items)
            if items != escaped:
                body += "<!-- hidden -->\n<!-- omitted\n- private\n-->"
            log.write_text(prefix + body + "\n", encoding="utf-8")
            preview = run("--phase", "release", action="preview")
            if [line[2:] for line in preview.splitlines() if line.startswith("- ")] != items:
                errors.append(f"C1: escaped or commented text changed: {preview}")
            flags = ["--phase", "release", "--impact", "visible"]
            for item in items:
                flags.extend(["--entry", item])
            run(*flags)
            run(*flags, "--entry", "private", expected=1)
        log.write_text(prefix + "- before <!-- unfinished\n", encoding="utf-8")
        run("--phase", "release", action="preview", expected=1)
        log.write_text(header + history, encoding="utf-8")
        run(expected=1)
        version.write_text("1.1.0-rc.1", encoding="utf-8")
        run()
        run("--phase", "release", expected=1)
        for invalid in (release + release, history.replace("rc.2", "rc.11"), release.replace("Added", "Other"),
                        release.replace("1.0.0", "1.0.0-rc.01"), release.replace("01-01", "02-31"), header):
            log.write_text(header + invalid, encoding="utf-8")
            run(expected=1)
        log.write_text(header, encoding="utf-8")
        for invalid in ("1.0", "01.0.0", "1.0.0-", "1.0.0\n2.0.0"):
            version.write_text(invalid, encoding="utf-8")
            run(expected=1)


def test_design_lifecycle(errors: list[str]) -> None:
    check_script = SKILLS_DIR / "project-docs/scripts/check_docs.py"

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / "AGENTS.md").write_text("# Root Rules\n", encoding="utf-8")
        (root / "docs").mkdir()
        (root / "docs/AGENTS.md").write_text("# Docs Rules\n", encoding="utf-8")
        design = root / "docs/design"
        design.mkdir()
        (design / "README.md").write_text("# Design Index\n", encoding="utf-8")
        (design / "unclassified.md").write_text("# Legacy Notes\n\nNo metadata yet.\n", encoding="utf-8")

        # 1. Unconfigured projects remain 100% compatible (no lifecycle findings or scope entry).
        report_no_cfg, code_no_cfg = check_docs.Audit(root, check_docs.load_config(root, None)).run()
        if code_no_cfg != 0 or report_no_cfg["findings"] or "lifecycle" in report_no_cfg["scope"] or "lifecycle" in report_no_cfg:
            errors.append(f"lifecycle unconfigured compatibility failed: code={code_no_cfg}, report={report_no_cfg}")

        plain_cfg_path = root / "plain-rules.json"
        plain_cfg_path.write_text(json.dumps({"required_files": ["AGENTS.md", "docs/AGENTS.md"]}), encoding="utf-8")
        report_plain, code_plain = check_docs.Audit(root, check_docs.load_config(root, plain_cfg_path)).run()
        if code_plain != 0 or report_plain["findings"] or "lifecycle" in report_plain:
            errors.append(f"lifecycle omitted-key compatibility failed: code={code_plain}, report={report_plain}")

        # 2. Implemented long-lived designs (frontmatter, metadata bullets, default retention, body-heading isolation).
        (design / "implemented-fm.md").write_text(
            "---\nstatus: implemented\nretention: retain\n---\n\n# Core Auth\n\n## Details\n- 状态：ignored-in-body\n",
            encoding="utf-8",
        )
        (design / "implemented-meta.md").write_text(
            "# Billing Design\n\n- **实现状态**：`implemented`（已落地核对）\n- **保留策略**：`retain`（长期原位维护）\n\n## Rationale\nPreserved.\n",
            encoding="utf-8",
        )
        (design / "implemented-default.md").write_text(
            "# Storage Design\n\n- **状态**：`implemented`\n\n## Constraints\nInherited default retain.\n",
            encoding="utf-8",
        )

        # 3. Temporary drafts (active vs terminal vs status-missing).
        (design / "temp-active.md").write_text(
            "# Active Spike\n\n- **Status**: `draft`\n- **Retention**: `temporary`\n",
            encoding="utf-8",
        )
        (design / "temp-done.md").write_text(
            "---\nstatus: implemented\nretention: temporary\n---\n\n# Finished Spike\n",
            encoding="utf-8",
        )
        (design / "temp-no-status.md").write_text(
            "# Untracked Spike\n\n- **保留策略**：`temporary`\n",
            encoding="utf-8",
        )

        # 4. Explicit needs-verification (English & Chinese) + parser syntax edge cases.
        (design / "needs-verify-cn.md").write_text(
            "# Uncertain Doc\n\n- **实现状态**：`implemented`\n- **保留策略**：待核实\n",
            encoding="utf-8",
        )
        (design / "needs-verify-punct.md").write_text(
            "# Uncertain Punct\n\n- **实现状态**：implemented，已核对源码\n- **保留策略**：待核实，需确认\n",
            encoding="utf-8",
        )
        (design / "quoted-fm-comments.md").write_text(
            '---\nstatus: "implemented" # verified against code\nretention: \'retain\' # keep in place\n---\n\n# Quoted FM\n',
            encoding="utf-8",
        )
        (design / "bold-colon-en.md").write_text(
            "# Bold Colon EN\n\n- **Status:** implemented.\n- **Retention:** retain; kept in place\n",
            encoding="utf-8",
        )
        (design / "bold-colon-cn.md").write_text(
            "# Bold Colon CN\n\n**实现状态：** implemented，已核对\n**保留策略：** retain；长期原位维护\n",
            encoding="utf-8",
        )
        (design / "fence-backtick.md").write_text(
            "# Fence Backtick\n\n```markdown\n- **实现状态**：`draft`\n- **保留策略**：`temporary`\n```\n\n"
            "- **实现状态**：`implemented`\n- **保留策略**：`retain`\n",
            encoding="utf-8",
        )
        (design / "fence-indent-and-length.md").write_text(
            "# Fence Indent & Length\n\n   ````markdown\n```\n- **实现状态**：`draft`\n    ````\n"
            "- **保留策略**：`temporary`\n  `````\n\n- **实现状态**：`implemented`\n- **保留策略**：`retain`\n",
            encoding="utf-8",
        )
        (design / "fence-tilde-and-info.md").write_text(
            "# Fence Tilde & Info\n\n~~~markdown\n```\n- **实现状态**：`draft`\n~~~extra\n"
            "- **保留策略**：`temporary`\n~~~~   \n\n- **实现状态**：`implemented`\n- **保留策略**：`retain`\n",
            encoding="utf-8",
        )
        (design / "fence-list-and-indented-code.md").write_text(
            "# Fence List & Indented Code\n\n- Example:\n  ```markdown\n  - **实现状态**：`draft`\n  ```\n\n"
            "    - **保留策略**：`temporary`\n\nUse `<!--` safely.\n<!--\n## Fake Heading\n- **实现状态**：`proposed`\n-->\n"
            "- **实现状态**：`implemented` <!-- verified -->\n- **保留策略**：`retain`\n",
            encoding="utf-8",
        )
        (design / "fence-unclosed.md").write_text(
            "# Unclosed Fence\n\n```markdown\n- **实现状态**：`implemented`\n- **保留策略**：`retain`\n",
            encoding="utf-8",
        )

        dir_cfg_path = root / "lifecycle-dir.json"
        dir_cfg_path.write_text(
            json.dumps({
                "required_files": ["AGENTS.md", "docs/AGENTS.md"],
                "lifecycle": {"directory": "docs/design"},
            }),
            encoding="utf-8",
        )
        proc = subprocess.run(
            [sys.executable, str(check_script), str(root), "--config", str(dir_cfg_path), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            errors.append(f"lifecycle non-conflict check expected rc=0, got {proc.returncode}: {proc.stdout} {proc.stderr}")
        else:
            payload = json.loads(proc.stdout)
            docs_by_path = {d["path"]: d for d in payload.get("lifecycle", {}).get("documents", [])}
            findings_by_path = {}
            for item in payload["findings"]:
                findings_by_path.setdefault(item["path"], []).append((item["severity"], item["code"]))
            expected_dispositions = {
                "docs/design/implemented-fm.md": ("implemented", "retain", "retain", []),
                "docs/design/implemented-meta.md": ("implemented", "retain", "retain", []),
                "docs/design/implemented-default.md": ("implemented", "retain", "retain", []),
                "docs/design/temp-active.md": ("draft", "temporary", "retain-active-temporary", []),
                "docs/design/temp-done.md": ("implemented", "temporary", "cleanup-candidate", [("warning", "lifecycle-cleanup-candidate")]),
                "docs/design/temp-no-status.md": (None, "temporary", "retain-needs-verification", [("warning", "lifecycle-unclassified")]),
                "docs/design/unclassified.md": (None, "retain", "retain-needs-verification", [("warning", "lifecycle-unclassified")]),
                "docs/design/needs-verify-cn.md": ("implemented", "needs-verification", "retain-needs-verification", [("warning", "lifecycle-unclassified")]),
                "docs/design/needs-verify-punct.md": ("implemented", "needs-verification", "retain-needs-verification", [("warning", "lifecycle-unclassified")]),
                "docs/design/quoted-fm-comments.md": ("implemented", "retain", "retain", []),
                "docs/design/bold-colon-en.md": ("implemented", "retain", "retain", []),
                "docs/design/bold-colon-cn.md": ("implemented", "retain", "retain", []),
                "docs/design/fence-backtick.md": ("implemented", "retain", "retain", []),
                "docs/design/fence-indent-and-length.md": ("implemented", "retain", "retain", []),
                "docs/design/fence-tilde-and-info.md": ("implemented", "retain", "retain", []),
                "docs/design/fence-list-and-indented-code.md": ("implemented", "retain", "retain", []),
                "docs/design/fence-unclosed.md": (None, "retain", "retain-needs-verification", [("warning", "lifecycle-unclassified")]),
            }
            if "docs/design/README.md" in docs_by_path:
                errors.append(f"lifecycle index README.md should be skipped when undeclared: {docs_by_path}")
            for rel_path, (exp_status, exp_ret, exp_disp, exp_finds) in expected_dispositions.items():
                rec = docs_by_path.get(rel_path)
                actual_finds = findings_by_path.get(rel_path, [])
                if (not rec or rec["status"] != exp_status or rec["retention"] != exp_ret
                        or rec["disposition"] != exp_disp or rec["conflict"] is not False or actual_finds != exp_finds):
                    errors.append(
                        f"lifecycle scenario mismatch for {rel_path}: got rec={rec}, findings={actual_finds}, "
                        f"expected=({exp_status}, {exp_ret}, {exp_disp}, {exp_finds})"
                    )

        # 5. Conflict scenarios (within-doc, invalid token, doc-vs-rule, overlapping rules) all block with error and retain-needs-verification.
        conflict_cases = [
            (
                "within-doc-retention.md",
                "---\nstatus: implemented\nretention: retain\n---\n\n# Conflict\n\n- **保留策略**：`temporary`\n",
                {"directory": "docs/design"},
            ),
            (
                "within-doc-status.md",
                "---\nstatus: implemented\nretention: retain\n---\n\n# Conflict\n\n- **实现状态**：`draft`\n",
                {"directory": "docs/design"},
            ),
            (
                "invalid-values.md",
                "# Bad\n\n- **实现状态**：`unknown-phase`\n- **保留策略**：`delete-now`\n",
                {"directory": "docs/design"},
            ),
            (
                "malformed-quoted-fm.md",
                '---\nstatus: "implemented" trailing\nretention: \'retain\' extra\n---\n\n# Malformed FM\n',
                {"directory": "docs/design"},
            ),
            (
                "conflict-after-fence.md",
                "# Conflict After Fence\n\n```\n- **实现状态**：`draft`\n- **保留策略**：`temporary`\n```\n\n"
                "- **实现状态**：`implemented`\n- **实现状态**：`proposed`\n- **保留策略**：`retain`\n",
                {"directory": "docs/design"},
            ),
            (
                "doc-vs-rule.md",
                "# Rule Conflict\n\n- **实现状态**：`implemented`\n- **保留策略**：`temporary`\n",
                {"directory": "docs/design", "rules": [{"match": "docs/design/doc-vs-rule.md", "retention": "retain"}]},
            ),
            (
                "multi-rule.md",
                "# Multi Rule\n\n- **实现状态**：`implemented`\n",
                {
                    "directory": "docs/design",
                    "rules": [
                        {"match": "docs/design/multi-*.md", "retention": "retain"},
                        {"match": "docs/design/*-rule.md", "retention": "temporary"},
                    ],
                },
            ),
        ]
        for filename, content, lc_cfg in conflict_cases:
            with tempfile.TemporaryDirectory() as ctmp:
                croot = Path(ctmp).resolve()
                (croot / "AGENTS.md").write_text("# Root\n", encoding="utf-8")
                (croot / "docs/design").mkdir(parents=True)
                (croot / "docs/AGENTS.md").write_text("# Docs\n", encoding="utf-8")
                (croot / "docs/design" / filename).write_text(content, encoding="utf-8")
                cfg_file = croot / "rules.json"
                cfg_file.write_text(json.dumps({"required_files": ["AGENTS.md", "docs/AGENTS.md"], "lifecycle": lc_cfg}), encoding="utf-8")
                c_report, c_code = check_docs.Audit(croot, check_docs.load_config(croot, cfg_file)).run()
                c_docs = c_report.get("lifecycle", {}).get("documents", [])
                if (c_code != 1
                        or not any(f["code"] == "lifecycle-conflict" and f["severity"] == "error" for f in c_report["findings"])
                        or len(c_docs) != 1 or c_docs[0]["disposition"] != "retain-needs-verification" or not c_docs[0]["conflict"]):
                    errors.append(f"lifecycle conflict case {filename} failed: code={c_code}, report={c_report}")
                elif filename == "conflict-after-fence.md":
                    if (len(c_report["findings"]) != 1
                            or c_report["findings"][0]["line"] != 9
                            or "['implemented', 'proposed']" not in c_report["findings"][0]["message"]):
                        errors.append(f"conflict-after-fence leaked fenced pseudo-metadata: {c_report['findings']}")

        # 6. Existing project override (custom domain path, custom statuses/terminal_statuses, custom index_files, rules, default_retention).
        with tempfile.TemporaryDirectory() as otmp:
            oroot = Path(otmp).resolve()
            (oroot / "AGENTS.md").write_text("# Root\n", encoding="utf-8")
            (oroot / "handbook/design/core").mkdir(parents=True)
            (oroot / "handbook/design/temp").mkdir(parents=True)
            (oroot / "handbook/design/OVERVIEW.md").write_text("# Custom Index\n", encoding="utf-8")
            (oroot / "handbook/design/core/engine.md").write_text("# Engine\n\n- **Status**: `shipped`\n", encoding="utf-8")
            (oroot / "handbook/design/temp/spike.md").write_text("# Spike\n\n- **Status**: `shipped`\n", encoding="utf-8")
            (oroot / "handbook/design/misc.md").write_text("# Misc\n\n- **Status**: `living`\n", encoding="utf-8")
            override_cfg = oroot / "doc-rules.json"
            override_cfg.write_text(
                json.dumps({
                    "required_files": ["AGENTS.md"],
                    "domains": [{"name": "design", "directory": "handbook/design"}],
                    "lifecycle": {
                        "domain": "design",
                        "default_retention": "needs-verification",
                        "statuses": ["living", "draft", "shipped", "superseded"],
                        "terminal_statuses": ["shipped", "superseded"],
                        "index_files": ["OVERVIEW.md"],
                        "rules": [
                            {"match": "handbook/design/core/**", "retention": "retain"},
                            {"match": "handbook/design/temp/**", "retention": "temporary"},
                        ],
                    },
                }),
                encoding="utf-8",
            )
            o_report, o_code = check_docs.Audit(oroot, check_docs.load_config(oroot, override_cfg)).run()
            o_docs = {d["path"]: d for d in o_report.get("lifecycle", {}).get("documents", [])}
            o_findings = {(f["path"], f["severity"], f["code"]) for f in o_report["findings"]}
            if (o_code != 0
                    or "handbook/design/OVERVIEW.md" in o_docs
                    or o_docs.get("handbook/design/core/engine.md", {}).get("disposition") != "retain"
                    or o_docs.get("handbook/design/core/engine.md", {}).get("retention_source") != "rule"
                    or o_docs.get("handbook/design/temp/spike.md", {}).get("disposition") != "cleanup-candidate"
                    or o_docs.get("handbook/design/misc.md", {}).get("disposition") != "retain-needs-verification"
                    or o_findings != {
                        ("handbook/design/temp/spike.md", "warning", "lifecycle-cleanup-candidate"),
                        ("handbook/design/misc.md", "warning", "lifecycle-unclassified"),
                    }):
                errors.append(f"lifecycle project override failed: code={o_code}, docs={o_docs}, findings={o_findings}")

            # Invalid lifecycle configs must raise ValueError.
            invalid_lifecycles = [
                "not-a-dict",
                {"unknown": True},
                {"default_retention": "retain"},
                {"domain": "design", "directory": "handbook/design"},
                {"domain": "missing"},
                {"directory": "../outside"},
                {"domain": "design", "default_retention": "delete"},
                {"domain": "design", "statuses": []},
                {"domain": "design", "statuses": ["ok", "ok"]},
                {"domain": "design", "statuses": ["a"], "terminal_statuses": ["b"]},
                {"domain": "design", "index_files": ["sub/README.md"]},
                {"domain": "design", "rules": [{"match": "docs/design/**", "retention": "temporary"}]},
                {"domain": "design", "rules": [{"match": "handbook/design/**", "retention": "invalid"}]},
            ]
            bad_cfg_path = oroot / "bad-rules.json"
            for bad_lc in invalid_lifecycles:
                bad_cfg_path.write_text(
                    json.dumps({
                        "required_files": ["AGENTS.md"],
                        "domains": [{"name": "design", "directory": "handbook/design"}],
                        "lifecycle": bad_lc,
                    }),
                    encoding="utf-8",
                )
                try:
                    check_docs.load_config(oroot, bad_cfg_path)
                except ValueError:
                    continue
                errors.append(f"invalid lifecycle config accepted: {bad_lc}")


def main() -> int:
    errors: list[str] = []
    skill_count = lint_skill_packages(errors)
    lint_forbidden_tokens_and_links(errors)
    lint_atomic_skill_external_isolation(errors)
    test_cross_skill_isolation(errors)
    test_atomic_skill_external_isolation(errors)
    test_check_docs(errors)
    test_governance(errors)
    test_changelog(errors)
    test_doc_domains(errors)
    test_domain_aliases(errors)
    test_design_lifecycle(errors)
    test_linked_workflows(errors)
    test_linked_directory(errors)
    test_project_output_scope(errors)
    test_missing_project_output(errors)
    test_form_conflicts(errors)
    test_check_workflow(errors)
    test_workflow_discovery_and_generation(errors)

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"FAILED: {len(errors)} issue(s) found.", file=sys.stderr)
        return 1

    print(
        f"OK: All {skill_count} skills, frontmatter, openai.yaml files, links/anchors, "
        "cross-skill isolation, atomic external isolation, leak guards, and validator unit tests passed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
