#!/usr/bin/env python3
"""Generate thin-wrapper workflow shortcut skills from workflow YAML (v2) files.

Uses Python 3.10+ standard library only (reuses sibling check_workflow.py).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import textwrap

GENERATED_MARKER_PREFIX = 'Generated from workflow "'
GENERATOR_LABEL = 'project-workflow/scripts/generate_workflow_skills.py'


def _load_check_workflow():
    sibling = Path(__file__).resolve().with_name('check_workflow.py')
    spec = importlib.util.spec_from_file_location('_project_workflow_check_workflow', sibling)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Unable to load sibling check_workflow.py at {sibling}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_workflow = _load_check_workflow()


def _collapse_whitespace(text: str) -> str:
    return ' '.join(text.split())


def _default_short_description(wf_name: str, wf_desc: str | None) -> str:
    if wf_desc:
        cleaned = _collapse_whitespace(wf_desc)
        first_sentence = cleaned.split('。', 1)[0].strip()
        if first_sentence:
            return first_sentence if len(first_sentence) <= 80 else first_sentence[:79].rstrip() + '…'
    return f'激活并按 project-workflow 执行 {wf_name} 工作流'


def _format_folded_description(description: str) -> str:
    lines = textwrap.wrap(
        _collapse_whitespace(description),
        width=92,
        break_long_words=False,
        break_on_hyphens=False,
    )
    return '\n'.join(f'  {line}' for line in lines)


def is_generated_skill_dir(skill_dir: Path) -> bool:
    skill_md = skill_dir / 'SKILL.md'
    if not skill_md.is_file():
        return False
    try:
        head = skill_md.read_text(encoding='utf-8').splitlines()[:20]
    except OSError:
        return False
    return any(GENERATED_MARKER_PREFIX in line and GENERATOR_LABEL in line for line in head)


def derive_skill_name(data: dict, prefix: str = 'wf-') -> str:
    wf_name = data['name']
    skill_meta = data.get('skill') if isinstance(data.get('skill'), dict) else {}
    if isinstance(skill_meta.get('name'), str):
        skill_name = skill_meta['name']
    else:
        normalized_wf = wf_name.replace('_', '-')
        skill_name = f'{prefix}{normalized_wf}' if prefix else normalized_wf
    check_workflow.require(
        bool(check_workflow.SKILL_PACKAGE_NAME.fullmatch(skill_name)),
        f'generated skill name {skill_name!r} is invalid; use lowercase letters, digits, and hyphens only',
    )
    return skill_name


def render_workflow_skill(data: dict, prefix: str = 'wf-') -> tuple[str, str, str]:
    check_workflow.validate(data)
    wf_name = data['name']
    wf_desc = data.get('description')
    skill_meta = data.get('skill') if isinstance(data.get('skill'), dict) else {}
    skill_name = derive_skill_name(data, prefix=prefix)

    frontmatter_desc = skill_meta.get('description')
    if not isinstance(frontmatter_desc, str):
        frontmatter_desc = (
            f'Use when running the end-to-end {wf_name} multi-phase workflow via project-workflow. '
            'Do not use for standalone single-skill tasks or ad-hoc edits outside this workflow.'
        )

    display_name = skill_meta.get('display_name') or f'工作流：{wf_name}'
    short_desc = skill_meta.get('short_description') or _default_short_description(wf_name, wf_desc)
    default_prompt = (
        skill_meta.get('default_prompt')
        or f'使用 ${skill_name} 激活并按 project-workflow 执行 {wf_name} 工作流。'
    )

    title = (
        f'# 工作流快捷入口：{skill_meta["display_name"]}（`{wf_name}`）'
        if isinstance(skill_meta.get('display_name'), str)
        else f'# 工作流快捷入口：`{wf_name}`'
    )
    marker = f'{GENERATED_MARKER_PREFIX}{wf_name}" by {GENERATOR_LABEL}. Do not edit directly.'

    body_parts = [
        '---',
        f'name: {skill_name}',
        'description: >-',
        _format_folded_description(frontmatter_desc),
        '---',
        '',
        f'<!-- {marker} -->',
        '',
        title,
        '',
    ]
    if isinstance(wf_desc, str) and wf_desc.strip():
        body_parts.append(_collapse_whitespace(wf_desc))
        body_parts.append('')
    body_parts.extend([
        f'本 Skill 仅作为 `{wf_name}` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。',
        '',
        '## 激活与执行',
        '',
        '1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。',
        f'2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/{wf_name}.yml`，未覆写时回退内置剧本）：',
        '   ```sh',
        f'   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow {wf_name} --resolve --json',
        '   ```',
        '3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。',
        '',
    ])
    skill_md = '\n'.join(body_parts)

    openai_yaml = '\n'.join([
        f'# {marker}',
        'interface:',
        f'  display_name: {json.dumps(display_name, ensure_ascii=False)}',
        f'  short_description: {json.dumps(short_desc, ensure_ascii=False)}',
        f'  default_prompt: {json.dumps(default_prompt, ensure_ascii=False)}',
        '',
    ])
    return skill_name, skill_md, openai_yaml


def collect_workflow_files(inputs: list[Path]) -> list[Path]:
    sources = inputs if inputs else [check_workflow.BUILTIN_WORKFLOWS_DIR]
    files: list[Path] = []
    seen: set[Path] = set()
    for src in sources:
        # Preserve the project entry name until validation, even for linked files.
        entry = src.absolute()
        if entry.is_dir():
            candidates = sorted(
                path for path in entry.iterdir()
                if path.suffix.lower() in ('.yml', '.yaml') and (path.is_file() or path.is_symlink())
            )
        elif entry.is_file():
            candidates = [entry]
        else:
            raise FileNotFoundError(f'workflow input not found: {src}')
        for path in candidates:
            if path not in seen:
                seen.add(path)
                files.append(path)
    return files


def directory_folds_case(directory: Path) -> bool:
    """Compare existing entries on the destination filesystem without creating a probe."""
    device = directory.stat().st_dev
    while True:
        for entry in directory.iterdir():
            if not entry.name.isascii() or entry.name.swapcase() == entry.name:
                continue
            alternate = entry.with_name(entry.name.swapcase())
            try:
                other = alternate.lstat()
            except FileNotFoundError:
                return False
            original = entry.lstat()
            if (other.st_dev, other.st_ino) != (original.st_dev, original.st_ino):
                return False
            # Distinct directory entries may be hard links to one inode.
            return not any(item.name == alternate.name for item in directory.iterdir())
        if directory.parent == directory or directory.parent.stat().st_dev != device:
            raise check_workflow.InvalidWorkflow(f'cannot determine filename equivalence in {directory}')
        directory = directory.parent


def installation_component(path: Path, expected: str) -> bool:
    if path.name == expected:
        return True
    if path.name.casefold() != expected:
        return False
    canonical = path.with_name(expected)
    if path.exists() or canonical.exists():
        return path.exists() and canonical.exists() and path.samefile(canonical)
    parent = next(ancestor for ancestor in path.parents if ancestor.exists())
    return directory_folds_case(parent)


def checked_output(out_dir: Path, projects: set[Path]) -> Path:
    """Check installation ownership before creating even the first missing directory."""
    destination = out_dir.resolve()
    if out_dir.is_symlink():
        raise RuntimeError(f'refusing linked output directory: {out_dir}')
    for path in (out_dir.absolute(), destination):
        for parent in path.parents:
            if not installation_component(parent, '.agents'):
                continue
            if parent.is_symlink():
                raise RuntimeError(f'refusing linked installation directory: {parent}')
            installation = parent / 'skills'
            if installation.is_symlink() and destination.is_relative_to(installation.resolve()):
                raise RuntimeError(f'refusing linked output directory: {installation}')
            if not projects or path != destination:
                continue
            child = parent / destination.relative_to(parent).parts[0]
            if installation_component(child, 'skills'):
                owner = parent.parent
                check_workflow.require(owner.is_dir() and any(owner.samefile(project) for project in projects),
                                       'output belongs to a different project')
    return destination


def sync_workflow_skills(
    workflow_files: list[Path],
    out_dir: Path,
    *,
    prefix: str = 'wf-',
    check: bool = False,
    clean: bool = False,
    force: bool = False,
) -> dict:
    expected: dict[str, tuple[Path, str, str]] = {}
    projects = set()
    for wf_file in workflow_files:
        data = check_workflow.read_yaml_file(wf_file, 'workflow')
        project = check_workflow.entry_project(wf_file, out_dir)
        if project is not None:
            check_workflow.validate_entrypoint(data, wf_file.stem)
            active, source = check_workflow.find_workflow_file(wf_file.stem, project)
            check_workflow.require(source == 'project' and active.samefile(wf_file),
                                   f'{wf_file} is shadowed by {active}')
            projects.add(project)
        skill_name, skill_md, openai_yaml = render_workflow_skill(data, prefix=prefix)
        if skill_name in expected:
            prev_file = expected[skill_name][0]
            raise check_workflow.InvalidWorkflow(
                f'duplicate generated skill name {skill_name!r} from {prev_file.name} and {wf_file.name}'
            )
        expected[skill_name] = (wf_file, skill_md, openai_yaml)

    check_workflow.require(len(projects) <= 1, 'cannot combine workflows from different projects')
    out_resolved = checked_output(out_dir, projects)
    stale_dirs: list[Path] = []
    if out_resolved.is_dir():
        for child in sorted(out_resolved.iterdir()):
            if child.is_dir() and child.name not in expected and is_generated_skill_dir(child):
                stale_dirs.append(child)

    drifted: list[str] = []
    written: list[str] = []
    removed: list[str] = []

    if check:
        for path in [*(out_resolved / name for name in expected), *stale_dirs]:
            if path.is_symlink() or any(child.is_symlink() for child in path.rglob('*')):
                drifted.append(f'{path.name}/ (linked shortcut content)')
        for skill_name, (_, skill_md, openai_yaml) in sorted(expected.items()):
            target_dir = out_resolved / skill_name
            md_path = target_dir / 'SKILL.md'
            yaml_path = target_dir / 'agents/openai.yaml'
            if not md_path.is_file() or md_path.read_text(encoding='utf-8') != skill_md:
                drifted.append(f'{skill_name}/SKILL.md')
            if not yaml_path.is_file() or yaml_path.read_text(encoding='utf-8') != openai_yaml:
                drifted.append(f'{skill_name}/agents/openai.yaml')
            if target_dir.is_dir():
                allowed_rel = {'SKILL.md', 'agents/openai.yaml'}
                for extra in sorted(p for p in target_dir.rglob('*') if p.is_file()):
                    rel_extra = extra.relative_to(target_dir).as_posix()
                    if rel_extra not in allowed_rel:
                        drifted.append(f'{skill_name}/{rel_extra} (unexpected extra file in thin wrapper)')
        for stale in stale_dirs:
            drifted.append(f'{stale.name}/ (stale generated skill directory)')
        return {
            'ok': not drifted,
            'mode': 'check',
            'out_dir': out_resolved.as_posix(),
            'skills': sorted(expected),
            'drifted': drifted,
            'written': written,
            'removed': removed,
        }

    # Validate the entire write/delete set before touching any output.
    targets = [out_resolved / name for name in sorted(expected)]
    for target_dir in targets + (stale_dirs if clean else []):
        if target_dir.is_symlink() or (target_dir.exists() and not target_dir.is_dir()):
            raise RuntimeError(f'unsafe shortcut directory: {target_dir}')
        if any(path.resolve().is_relative_to(target_dir) for path in workflow_files):
            raise RuntimeError(f'workflow input inside shortcut directory: {target_dir}')
        if not target_dir.exists():
            continue
        if not is_generated_skill_dir(target_dir) and not force:
            raise RuntimeError(
                f'refusing to overwrite non-generated skill directory {target_dir.as_posix()} (pass --force to override)'
            )
        cleaning = target_dir in stale_dirs
        for child in target_dir.rglob('*'):
            relative = child.relative_to(target_dir).as_posix()
            if child.is_symlink():
                raise RuntimeError(f'linked shortcut content: {child}')
            if relative == 'agents':
                if not child.is_dir():
                    raise RuntimeError(f'expected agents directory: {child}')
            elif relative in ('SKILL.md', 'agents/openai.yaml'):
                if not child.is_file() or child.stat().st_nlink != 1:
                    raise RuntimeError(f'unsafe shortcut file: {child}')
                if relative == 'agents/openai.yaml' and (cleaning or not force):
                    if not child.read_text(encoding='utf-8').startswith('# ' + GENERATED_MARKER_PREFIX):
                        raise RuntimeError(f'unrecognized shortcut metadata: {child}')
            elif cleaning:
                raise RuntimeError(f'refusing to remove extra content: {child}')

    out_resolved.mkdir(parents=True, exist_ok=True)
    for skill_name, (_, skill_md, openai_yaml) in sorted(expected.items()):
        target_dir = out_resolved / skill_name
        (target_dir / 'agents').mkdir(parents=True, exist_ok=True)
        (target_dir / 'SKILL.md').write_text(skill_md, encoding='utf-8')
        (target_dir / 'agents/openai.yaml').write_text(openai_yaml, encoding='utf-8')
        written.append(skill_name)

    if clean:
        for stale in stale_dirs:
            shutil.rmtree(stale)
            removed.append(stale.name)

    return {
        'ok': True,
        'mode': 'generate',
        'out_dir': out_resolved.as_posix(),
        'skills': sorted(expected),
        'drifted': drifted,
        'written': written,
        'removed': removed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        'inputs',
        nargs='*',
        type=Path,
        help='Workflow YAML file(s) or directory(ies). Defaults to built-in project-workflow/assets/workflows/.',
    )
    parser.add_argument(
        '--out',
        type=Path,
        default=Path('.agents/skills'),
        help='Target skills directory (default: .agents/skills)',
    )
    parser.add_argument(
        '--prefix',
        default='wf-',
        help='Prefix for generated skill names when skill.name is not set (default: wf-; pass "" for no prefix)',
    )
    parser.add_argument(
        '--check',
        action='store_true',
        help='Verify generated skill files match source workflows without writing anything',
    )
    parser.add_argument(
        '--clean',
        action='store_true',
        help='Remove stale generated workflow skill directories in --out that no longer match any input workflow',
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help='Allow overwriting existing skill directories that lack the generated marker',
    )
    parser.add_argument('--json', action='store_true', help='Print one JSON result')
    args = parser.parse_args()

    try:
        workflow_files = collect_workflow_files(args.inputs)
        if not workflow_files:
            raise FileNotFoundError('no workflow YAML files found in input source(s)')
        report = sync_workflow_skills(
            workflow_files,
            args.out,
            prefix=args.prefix,
            check=args.check,
            clean=args.clean,
            force=args.force,
        )
    except (ValueError, RecursionError) as exc:
        if args.json:
            print(json.dumps({'ok': False, 'errors': [str(exc)]}, ensure_ascii=True))
        else:
            print(str(exc), file=sys.stderr)
        return 1
    except (OSError, RuntimeError) as exc:
        if args.json:
            print(json.dumps({'ok': False, 'errors': [str(exc)]}, ensure_ascii=True))
        else:
            print(str(exc), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=True))
    elif args.check:
        if report['ok']:
            print(f"OK: {len(report['skills'])} generated workflow skill(s) in {report['out_dir']} are up to date.")
        else:
            print('DRIFT DETECTED in generated workflow skills:', file=sys.stderr)
            for item in report['drifted']:
                print(f'  - {item}', file=sys.stderr)
    else:
        print(f"Generated {len(report['written'])} workflow skill(s) in {report['out_dir']}: {', '.join(report['written'])}")
        if report['removed']:
            print(f"Cleaned stale generated skill(s): {', '.join(report['removed'])}")

    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
