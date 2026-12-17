#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["PyYAML>=6.0,<7"]
# ///
"""Validate workflow YAML (v2) and skill source catalog (v1) without network access.

Uses PyYAML 6 when installed; falls back to a strict Python standard-library parser
covering the documented workflow v2 and skill catalog v1 YAML subset (and JSON).
"""
import argparse
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse

IDENTIFIER = re.compile(r'[a-z][a-z0-9_-]*\Z')
SKILL_NAME = re.compile(r'[a-z0-9][a-z0-9-]*(?::[a-z0-9][a-z0-9-]*)?\Z')
SKILL_PACKAGE_NAME = re.compile(r'[a-z0-9][a-z0-9-]*\Z')
GITHUB_SHORTHAND = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*\Z')
REF_PATTERN = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]*\Z')
SHELL_UNSAFE = re.compile(r'[\s;&|$`()<>\'\"\\]')
FIELDS = {'status', 'changed', 'has_findings', 'has_unresolved'}
STATUSES = {'completed', 'skipped', 'blocked', 'failed'}
CONTEXTS = {'shared', 'isolated'}
SESSIONS = {'reuse', 'fresh'}
CONFIRM_MODES = {'before', 'after'}
MAX_LOOP_ITERATIONS = 5
INSTALL_MODES = {'single', 'all'}
SKILL_META_FIELDS = {'name', 'display_name', 'description', 'short_description', 'default_prompt'}
YAML11_BOOLS = {'yes', 'no', 'y', 'n', 'on', 'off', 'True', 'False', 'TRUE', 'FALSE', 'Yes', 'No', 'ON', 'OFF'}
BUILTIN_CATALOG_PATH = Path(__file__).resolve().parent.parent / 'assets/skills.yml'
BUILTIN_WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / 'assets/workflows'
PROJECT_WORKFLOW_DIR = '.agents/workflows'
PROJECT_SKILL_ROOTS = (
    '.agents/skills',
    '.claude/skills',
    '.codex/skills',
    '.cursor/skills',
    '.gemini/skills',
    '.github/skills',
    '.opencode/skills',
    '.windsurf/skills',
)
GLOBAL_SKILL_ROOTS = (
    '.agents/skills',
    '.claude/skills',
    '.codex/skills',
    '.cursor/skills',
    '.gemini/skills',
    '.gemini/antigravity/skills',
    '.config/opencode/skills',
)


class InvalidWorkflow(ValueError):
    pass


def require(test, message):
    if not test:
        raise InvalidWorkflow(message)


def text_value(value, where):
    require(isinstance(value, str) and bool(value.strip()), f'{where}: expected non-empty text')


def mapping(value, allowed, required, where):
    require(isinstance(value, dict), f'{where}: expected mapping')
    require(all(isinstance(k, str) for k in value), f'{where}: keys must be strings')
    require(not (set(value) - allowed), f'{where}: unknown fields {sorted(set(value) - allowed)}')
    require(not (required - set(value)), f'{where}: missing fields {sorted(required - set(value))}')


def nonempty_list(value, where):
    require(isinstance(value, list) and bool(value), f'{where}: expected non-empty list')


def text_list(value, where):
    nonempty_list(value, where)
    for index, item in enumerate(value):
        text_value(item, f'{where}[{index}]')


def condition(value, allowed_steps, where, depth=0, scope_msg='must reference an earlier step'):
    require(depth < 8, f'{where}: maximum condition nesting is 8')
    require(isinstance(value, dict), f'{where}: expected condition mapping')
    if set(value) in ({'all'}, {'any'}):
        operator = next(iter(value))
        nonempty_list(value[operator], f'{where}.{operator}')
        for index, child in enumerate(value[operator]):
            condition(child, allowed_steps, f'{where}.{operator}[{index}]', depth + 1, scope_msg=scope_msg)
        return
    if set(value) == {'not'}:
        condition(value['not'], allowed_steps, f'{where}.not', depth + 1, scope_msg=scope_msg)
        return
    mapping(value, {'step', 'field', 'equals'}, {'step', 'field', 'equals'}, where)
    text_value(value['step'], f'{where}.step')
    require(value['step'] in allowed_steps, f'{where}.step: {scope_msg}')
    field = value['field']
    require(isinstance(field, str) and field in FIELDS, f'{where}.field: unsupported result field')
    expected = value['equals']
    if field == 'status':
        require(isinstance(expected, str) and expected in STATUSES, f'{where}.equals: unsupported status')
    else:
        require(type(expected) is bool, f'{where}.equals: expected literal true or false')


def _validate_skills(skills, where, skill_names):
    nonempty_list(skills, where)
    for skill_index, skill in enumerate(skills):
        location = f'{where}[{skill_index}]'
        mapping(skill, {'name', 'instruction'}, {'name', 'instruction'}, location)
        text_value(skill['name'], f'{location}.name')
        require(bool(SKILL_NAME.fullmatch(skill['name'])), f'{location}.name: expected skill identifier, not path')
        text_value(skill['instruction'], f'{location}.instruction')
        if skill['name'] not in skill_names:
            skill_names.append(skill['name'])


def _validate_step(step, where, previous, skill_names, allow_loop=True, forbidden_ids=None, outer_step_ids=None):
    allowed = {'id', 'name', 'goal', 'outputs', 'done_criteria', 'context', 'session', 'when', 'confirm', 'confirm_prompt', 'skills'}
    if allow_loop:
        allowed.add('loop')
    mapping(step, allowed, {'id'}, where)
    text_value(step['id'], f'{where}.id')
    require(bool(IDENTIFIER.fullmatch(step['id'])), f'{where}.id: use lowercase identifier')
    require(step['id'] not in previous, f'{where}.id: duplicate step id')
    if forbidden_ids is not None:
        require(step['id'] not in forbidden_ids, f'{where}.id: inner loop step id conflicts with outer step id')
    if 'name' in step:
        text_value(step['name'], f'{where}.name')
    if 'goal' in step:
        text_value(step['goal'], f'{where}.goal')
    if 'outputs' in step:
        text_list(step['outputs'], f'{where}.outputs')
    if 'done_criteria' in step:
        text_list(step['done_criteria'], f'{where}.done_criteria')
    if 'when' in step:
        condition(step['when'], previous, f'{where}.when')
    if 'confirm' in step:
        require(isinstance(step['confirm'], str) and step['confirm'] in CONFIRM_MODES,
                f'{where}.confirm: expected before or after')
    if 'confirm_prompt' in step:
        require('confirm' in step, f'{where}.confirm_prompt: requires confirm field')
        text_value(step['confirm_prompt'], f'{where}.confirm_prompt')

    has_skills = 'skills' in step
    has_loop = 'loop' in step
    if allow_loop:
        require(has_skills != has_loop, f'{where}: specify exactly one of skills or loop')
    else:
        require(has_skills, f'{where}: missing fields [\'skills\']')

    if has_skills:
        if 'context' in step:
            require(isinstance(step['context'], str) and step['context'] in CONTEXTS,
                    f'{where}.context: expected shared or isolated')
        if 'session' in step:
            require(not allow_loop,
                    f'{where}.session: only supported on isolated steps inside a loop')
            require(step.get('context') == 'isolated',
                    f'{where}.session: requires context: isolated')
            require(isinstance(step['session'], str) and step['session'] in SESSIONS,
                    f'{where}.session: expected reuse or fresh')
        _validate_skills(step['skills'], f'{where}.skills', skill_names)
        return

    require('context' not in step,
            f'{where}.context: loop step cannot set context; declare context on inner steps instead')
    require('session' not in step,
            f'{where}.session: loop step cannot set session; declare session on isolated inner steps instead')
    loop = step['loop']
    loop_where = f'{where}.loop'
    mapping(loop, {'max_iterations', 'until', 'steps'}, {'max_iterations', 'until', 'steps'}, loop_where)
    max_iter = loop['max_iterations']
    require(
        type(max_iter) is int and 1 <= max_iter <= MAX_LOOP_ITERATIONS,
        f'{loop_where}.max_iterations: expected integer between 1 and {MAX_LOOP_ITERATIONS}',
    )
    nonempty_list(loop['steps'], f'{loop_where}.steps')
    inner_previous = []
    inner_forbidden = set(outer_step_ids or ()) | set(previous) | {step['id']}
    for sub_index, sub_step in enumerate(loop['steps']):
        _validate_step(
            sub_step,
            f'{loop_where}.steps[{sub_index}]',
            inner_previous,
            skill_names,
            allow_loop=False,
            forbidden_ids=inner_forbidden,
        )
        inner_previous.append(sub_step['id'])
    condition(
        loop['until'],
        inner_previous,
        f'{loop_where}.until',
        scope_msg='must reference a step defined in this loop',
    )


def _validate_skill_meta(meta, where='skill'):
    mapping(meta, SKILL_META_FIELDS, set(), where)
    for field in SKILL_META_FIELDS:
        if field in meta:
            text_value(meta[field], f'{where}.{field}')
    if 'name' in meta:
        require(
            bool(SKILL_PACKAGE_NAME.fullmatch(meta['name'])),
            f'{where}.name: use lowercase letters, digits, and hyphens only',
        )


def validate(data):
    mapping(data, {'version', 'name', 'description', 'skill', 'steps'}, {'version', 'name', 'steps'}, 'workflow')
    require(type(data['version']) is int and data['version'] == 2, 'version: only integer 2 is supported')
    text_value(data['name'], 'name')
    require(bool(IDENTIFIER.fullmatch(data['name'])), 'name: use lowercase identifier')
    if 'description' in data:
        text_value(data['description'], 'description')
    if 'skill' in data:
        _validate_skill_meta(data['skill'], 'skill')
    nonempty_list(data['steps'], 'steps')
    all_outer_ids = {
        step['id']
        for step in data['steps']
        if isinstance(step, dict) and isinstance(step.get('id'), str)
    }
    previous, skill_names = [], []
    for index, step in enumerate(data['steps']):
        _validate_step(
            step,
            f'steps[{index}]',
            previous,
            skill_names,
            allow_loop=True,
            outer_step_ids=all_outer_ids,
        )
        previous.append(step['id'])
    return previous, skill_names


def _check_no_leading_tabs(raw, line_no):
    stripped = raw.lstrip(' \t')
    if stripped and not stripped.startswith('#'):
        leading = raw[:len(raw) - len(stripped)]
        require('\t' not in leading, f'YAML line {line_no}: tabs are not allowed for indentation')


def _iter_unquoted(text, line_no=0, in_flow=False, comment_out=None):
    """Yield (idx, ch, depth, was_closed_quote) for non-space tokens outside quotes."""
    loc = f'YAML line {line_no}' if line_no else 'YAML'
    in_single = in_double = escaped = False
    depth = 0
    flow_ctx = in_flow
    at_token_start = True
    prev_closed_quote = False
    idx, length = 0, len(text)
    while idx < length:
        ch = text[idx]
        if in_double:
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == '"':
                in_double = False
                at_token_start = False
                prev_closed_quote = True
            idx += 1
            continue
        if in_single:
            if ch == "'":
                if idx + 1 < length and text[idx + 1] == "'":
                    idx += 2
                    continue
                in_single = False
                at_token_start = False
                prev_closed_quote = True
            idx += 1
            continue
        if ch in ' \t':
            prev_closed_quote = False
            idx += 1
            continue
        if comment_out is not None and ch == '#' and (idx == 0 or text[idx - 1].isspace()):
            comment_out.append(idx)
            return
        was_closed_quote = prev_closed_quote
        prev_closed_quote = False
        if ch == "'" and at_token_start:
            in_single = True
            at_token_start = False
            idx += 1
            continue
        if ch == '"' and at_token_start:
            in_double = True
            at_token_start = False
            idx += 1
            continue
        yield idx, ch, depth, was_closed_quote
        if ch in '{[' and (at_token_start or flow_ctx or depth > 0):
            depth += 1
            at_token_start = True
        elif ch in '}]' and (flow_ctx or depth > 0):
            depth -= 1
            at_token_start = False
        elif ch == ',' and (flow_ctx or depth > 0):
            at_token_start = True
        elif ch == ':' and (idx + 1 == length or text[idx + 1].isspace() or was_closed_quote):
            at_token_start = True
        elif ch == '-' and at_token_start and (idx + 1 == length or text[idx + 1].isspace()):
            at_token_start = True
        else:
            at_token_start = False
        idx += 1
    require(not in_single and not in_double, f'{loc}: unterminated quote in {text!r}')


def _strip_comment(line, line_no=0, in_flow=False):
    hit = []
    for _ in _iter_unquoted(line, line_no=line_no, in_flow=in_flow, comment_out=hit):
        pass
    return line[:hit[0]].rstrip() if hit else line.rstrip()


def _split_top_level(text, sep, line_no=0):
    loc = f'YAML line {line_no}' if line_no else 'YAML'
    parts, start, end_depth = [], 0, 0
    for idx, ch, depth, _ in _iter_unquoted(text, line_no=line_no, in_flow=True):
        if ch in '{[':
            end_depth = depth + 1
        elif ch in '}]':
            end_depth = depth - 1
            require(end_depth >= 0, f'{loc}: unbalanced brackets in {text!r}')
        elif ch == sep and depth == 0:
            parts.append(text[start:idx])
            start = idx + 1
    require(end_depth == 0, f'{loc}: unbalanced flow expression {text!r}')
    parts.append(text[start:])
    return parts


def _split_key_value(text, line_no, in_flow=False):
    length = len(text)
    for idx, ch, depth, was_closed_quote in _iter_unquoted(text, line_no=line_no, in_flow=in_flow):
        if ch == ':' and depth == 0 and (idx + 1 == length or text[idx + 1].isspace() or was_closed_quote):
            return text[:idx].strip(), text[idx + 1:].strip()
    raise InvalidWorkflow(f'YAML line {line_no}: expected mapping key: value')


def _parse_scalar(raw, line_no):
    require(not raw.startswith(('&', '*', '!')),
            'YAML anchors, aliases, and explicit tags are unsupported')
    if raw == 'true':
        return True
    if raw == 'false':
        return False
    if raw == 'null' or raw == '~':
        return None
    if re.fullmatch(r'-?(?:0|[1-9][0-9]*)', raw):
        return int(raw)
    if raw.startswith('"') and raw.endswith('"') and len(raw) >= 2:
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InvalidWorkflow(f'YAML line {line_no}: invalid double-quoted string: {exc}') from exc
    if raw.startswith("'") and raw.endswith("'") and len(raw) >= 2:
        inner = raw[1:-1]
        require("'" not in inner.replace("''", ''), f'YAML line {line_no}: invalid single-quoted string')
        return inner.replace("''", "'")
    if raw.startswith('{') and raw.endswith('}'):
        inner = raw[1:-1].strip()
        result = {}
        if not inner:
            return result
        entries = _split_top_level(inner, ',', line_no)
        for idx, entry in enumerate(entries):
            entry = entry.strip()
            if not entry:
                require(idx == len(entries) - 1, f'YAML line {line_no}: empty mapping entry in {raw!r}')
                continue
            k_raw, v_raw = _split_key_value(entry, line_no, in_flow=True)
            key = _parse_key(k_raw, line_no)
            require(key not in result, f'YAML duplicate key: {key}')
            require(bool(v_raw), f'YAML line {line_no}: missing value for key {key}')
            result[key] = _parse_scalar(v_raw, line_no)
        return result
    if raw.startswith('[') and raw.endswith(']'):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        items = _split_top_level(inner, ',', line_no)
        parsed = []
        for idx, item in enumerate(items):
            stripped = item.strip()
            if not stripped:
                require(idx == len(items) - 1, f'YAML line {line_no}: empty sequence entry in {raw!r}')
                continue
            parsed.append(_parse_scalar(stripped, line_no))
        return parsed
    require(not raw.startswith(('"', "'")), f'YAML line {line_no}: invalid quoted scalar {raw!r}')
    require(not raw.startswith(('{', '[', '>', '|')), f'YAML line {line_no}: unsupported flow or folded syntax')
    return raw


def _parse_key(raw, line_no):
    require(raw != '<<', 'YAML merge keys are unsupported')
    if (raw.startswith('"') and raw.endswith('"')) or (raw.startswith("'") and raw.endswith("'")):
        val = _parse_scalar(raw, line_no)
        require(isinstance(val, str), 'YAML mapping keys must be strings')
        return val
    require(raw not in ('true', 'false', 'null', '~') and raw not in YAML11_BOOLS
            and not re.fullmatch(r'-?(?:0|[1-9][0-9]*)', raw),
            'YAML mapping keys must be strings')
    require(not raw.startswith(('&', '*', '!', '{', '[')), 'YAML mapping keys must be strings')
    return raw


def _is_doc_marker(content, marker):
    return content == marker or content.startswith(marker + ' ')


def _load_yaml_stdlib(source):
    raw_lines = list(enumerate(source.splitlines(), 1))

    def next_significant(pos):
        while pos < len(raw_lines):
            line_no, raw = raw_lines[pos]
            _check_no_leading_tabs(raw, line_no)
            without_comment = _strip_comment(raw, line_no=line_no)
            if without_comment.strip():
                indent = len(without_comment) - len(without_comment.lstrip(' '))
                return pos, line_no, indent, without_comment.strip()
            pos += 1
        return len(raw_lines), 0, -1, ''

    def collect_flow(pos, start_line, initial_fragment):
        fragments = [initial_fragment]
        depth = 0
        opened = False
        cur_line, cur_frag = start_line, initial_fragment
        while True:
            close_idx = None
            for idx, ch, _, _ in _iter_unquoted(cur_frag, line_no=cur_line, in_flow=(depth > 0)):
                require(close_idx is None, f'YAML line {cur_line}: unexpected trailing content after flow expression')
                if ch in '{[':
                    depth += 1
                    opened = True
                elif ch in '}]':
                    depth -= 1
                    require(depth >= 0, f'YAML line {cur_line}: unbalanced brackets in {cur_frag!r}')
                    if opened and depth == 0:
                        close_idx = idx
            if opened and depth == 0:
                require(close_idx is not None and not cur_frag[close_idx + 1:].strip(),
                        f'YAML line {cur_line}: unexpected trailing content after flow expression')
                return _parse_scalar(' '.join(fragments), start_line), pos + 1
            cur_frag = ''
            while not cur_frag:
                pos += 1
                require(pos < len(raw_lines), f'YAML line {start_line}: unbalanced flow expression')
                cur_line, raw = raw_lines[pos]
                _check_no_leading_tabs(raw, cur_line)
                stripped = _strip_comment(raw, line_no=cur_line, in_flow=True).strip()
                require(
                    not (raw.startswith('---') and _is_doc_marker(stripped, '---'))
                    and not (raw.startswith('...') and _is_doc_marker(stripped, '...')),
                    f'YAML line {cur_line}: document marker inside unclosed flow expression',
                )
                cur_frag = stripped
            fragments.append(cur_frag)

    def parse_literal_block(pos, parent_indent, chomp):
        block_lines = []
        block_indent = None
        leading_blank_indents = []
        while pos < len(raw_lines):
            line_no, raw = raw_lines[pos]
            if not raw.strip(' '):
                if block_indent is None:
                    leading_blank_indents.append((line_no, len(raw)))
                    block_lines.append((line_no, ''))
                else:
                    block_lines.append((line_no, raw[block_indent:] if len(raw) > block_indent else ''))
                pos += 1
                continue
            space_prefix_len = len(raw) - len(raw.lstrip(' '))
            if space_prefix_len <= parent_indent:
                require(not raw[space_prefix_len:].startswith('\t'),
                        f'YAML line {line_no}: tabs are not allowed for indentation')
                break
            if block_indent is None:
                require(not raw[space_prefix_len:].startswith('\t'),
                        f'YAML line {line_no}: tabs are not allowed for indentation')
                block_indent = space_prefix_len
                for blank_line_no, blank_len in leading_blank_indents:
                    require(blank_len <= block_indent,
                            f'YAML line {blank_line_no}: leading blank line exceeds block scalar indentation')
            require(space_prefix_len >= block_indent, f'YAML line {line_no}: inconsistent block scalar indentation')
            block_lines.append((line_no, raw[block_indent:]))
            pos += 1
        if block_indent is None:
            return '', pos
        lines_only = [text for _, text in block_lines]
        while lines_only and lines_only[-1] == '' and chomp != '+':
            lines_only.pop()
        joined = '\n'.join(lines_only)
        if chomp == '-':
            return joined, pos
        return (joined + '\n' if joined or chomp == '+' else ''), pos

    def parse_node(pos, expected_indent):
        pos, line_no, indent, content = next_significant(pos)
        require(pos < len(raw_lines), 'YAML: unexpected end of document')
        require(not (indent == 0 and (_is_doc_marker(content, '---') or _is_doc_marker(content, '...'))),
                f'YAML line {line_no}: multiple YAML documents are unsupported')
        require(indent == expected_indent, f'YAML line {line_no}: unexpected indentation {indent} (expected {expected_indent})')
        if content.startswith(('{', '[')):
            return collect_flow(pos, line_no, content)
        if content == '-' or content.startswith('- ') or content.startswith('-\t'):
            return parse_sequence(pos, expected_indent)
        return parse_mapping(pos, expected_indent)

    def parse_sequence(pos, seq_indent):
        items = []
        while True:
            pos, line_no, indent, content = next_significant(pos)
            if pos >= len(raw_lines) or indent < seq_indent:
                break
            if indent == 0 and (_is_doc_marker(content, '---') or _is_doc_marker(content, '...')):
                break
            require(indent == seq_indent, f'YAML line {line_no}: invalid sequence indentation')
            require(not content.startswith('-\t'), f'YAML line {line_no}: tabs are not allowed for indentation')
            if not (content == '-' or content.startswith('- ')):
                break
            after_dash = content[1:]
            rest = after_dash.lstrip(' ')
            if not rest:
                next_pos, next_line, next_indent, next_content = next_significant(pos + 1)
                require(
                    next_pos < len(raw_lines)
                    and next_indent > seq_indent
                    and not (next_indent == 0 and (_is_doc_marker(next_content, '---') or _is_doc_marker(next_content, '...'))),
                    f'YAML line {line_no}: sequence entry requires an indented value',
                )
                val, pos = parse_node(next_pos, next_indent)
                items.append(val)
                continue
            require(not rest.startswith(('&', '*', '!')),
                    'YAML anchors, aliases, and explicit tags are unsupported')
            spaces_after_dash = len(after_dash) - len(rest)
            actual_item_indent = seq_indent + 1 + spaces_after_dash
            if rest.startswith(('{', '[')):
                val, pos = collect_flow(pos, line_no, rest)
                items.append(val)
                continue
            if rest == '-' or rest.startswith('- ') or rest.startswith('-\t'):
                require(not rest.startswith('-\t'), f'YAML line {line_no}: tabs are not allowed for indentation')
                # Inline nested sequence dash `- - item`
                nested_after = rest[1:]
                nested_rest = nested_after.lstrip(' ')
                require(bool(nested_rest), f'YAML line {line_no}: unsupported empty inline nested sequence')
                items.append([_parse_scalar(nested_rest, line_no)])
                pos += 1
                continue
            if ':' in rest:
                try:
                    k_raw, v_raw = _split_key_value(rest, line_no)
                except InvalidWorkflow:
                    k_raw = None
                else:
                    first_entry, pos = parse_mapping_entry(pos, line_no, actual_item_indent, k_raw, v_raw)
                    item_map = dict(first_entry)
                    next_pos, _, next_indent, next_content = next_significant(pos)
                    if (
                        next_pos < len(raw_lines)
                        and next_indent == actual_item_indent
                        and not (next_indent == 0 and (_is_doc_marker(next_content, '---') or _is_doc_marker(next_content, '...')))
                    ):
                        more_map, pos = parse_mapping(pos, actual_item_indent, initial=item_map)
                        item_map = more_map
                    items.append(item_map)
                    continue
            items.append(_parse_scalar(rest, line_no))
            pos += 1
        return items, pos

    def parse_mapping_entry(pos, line_no, map_indent, k_raw, v_raw):
        key = _parse_key(k_raw, line_no)
        if v_raw in ('|', '|-', '|+'):
            chomp = v_raw[1:] if len(v_raw) > 1 else ''
            val, next_pos = parse_literal_block(pos + 1, map_indent, chomp)
            return {key: val}, next_pos
        require(not v_raw.startswith('>'),
                f'YAML line {line_no}: folded ">" block scalars require PyYAML 6; use "|" literal block scalar instead')
        if v_raw == '':
            next_pos, _, next_indent, next_content = next_significant(pos + 1)
            is_indentless_seq = (
                next_pos < len(raw_lines)
                and next_indent == map_indent
                and (next_content == '-' or next_content.startswith('- ') or next_content.startswith('-\t'))
            )
            require(
                next_pos < len(raw_lines) and (next_indent > map_indent or is_indentless_seq),
                f'YAML line {line_no}: mapping key "{key}" requires an indented block or value',
            )
            if is_indentless_seq:
                val, next_pos = parse_sequence(next_pos, map_indent)
            else:
                val, next_pos = parse_node(next_pos, next_indent)
            return {key: val}, next_pos
        if v_raw.startswith(('{', '[')):
            val, next_pos = collect_flow(pos, line_no, v_raw)
            return {key: val}, next_pos
        return {key: _parse_scalar(v_raw, line_no)}, pos + 1

    def parse_mapping(pos, map_indent, initial=None):
        result = {} if initial is None else dict(initial)
        while True:
            pos, line_no, indent, content = next_significant(pos)
            if pos >= len(raw_lines) or indent < map_indent:
                break
            if indent == 0 and (_is_doc_marker(content, '---') or _is_doc_marker(content, '...')):
                break
            require(indent == map_indent, f'YAML line {line_no}: invalid mapping indentation')
            if content == '-' or content.startswith('- ') or content.startswith('-\t'):
                break
            k_raw, v_raw = _split_key_value(content, line_no)
            entry, pos = parse_mapping_entry(pos, line_no, map_indent, k_raw, v_raw)
            key = next(iter(entry))
            require(key not in result, f'YAML duplicate key: {key}')
            result.update(entry)
        return result, pos

    pos, line_no, first_indent, first_content = next_significant(0)
    require(pos < len(raw_lines), 'workflow: expected mapping')
    if first_indent == 0 and _is_doc_marker(first_content, '---'):
        pos, line_no, first_indent, first_content = next_significant(pos + 1)
        require(pos < len(raw_lines), 'workflow: expected mapping')
        require(not (first_indent == 0 and (_is_doc_marker(first_content, '---') or _is_doc_marker(first_content, '...'))),
                f'YAML line {line_no}: multiple YAML documents are unsupported')
    data, end_pos = parse_node(pos, first_indent)
    rem_pos, rem_line, rem_indent, rem_content = next_significant(end_pos)
    if rem_pos < len(raw_lines) and rem_indent == 0 and _is_doc_marker(rem_content, '...'):
        rem_pos, rem_line, _, rem_content = next_significant(rem_pos + 1)
        if rem_pos < len(raw_lines) and _is_doc_marker(rem_content, '---'):
            raise InvalidWorkflow(f'YAML line {rem_line}: multiple YAML documents are unsupported')
    if rem_pos < len(raw_lines) and _is_doc_marker(rem_content, '---'):
        raise InvalidWorkflow(f'YAML line {rem_line}: multiple YAML documents are unsupported')
    require(rem_pos >= len(raw_lines), f'YAML line {rem_line}: unexpected trailing content')
    return data


def load_yaml(source, force_stdlib=False):
    source = source.lstrip('\ufeff')
    yaml_mod = None
    if not force_stdlib:
        try:
            import yaml as yaml_mod
        except ImportError:
            yaml_mod = None

    if yaml_mod is None:
        return _load_yaml_stdlib(source)

    class WorkflowLoader(yaml_mod.SafeLoader):
        # Restrict boolean spelling without changing PyYAML's process-global loader.
        yaml_implicit_resolvers = {
            key: [(tag, pattern) for tag, pattern in rules if tag != 'tag:yaml.org,2002:bool']
            for key, rules in yaml_mod.SafeLoader.yaml_implicit_resolvers.items()
        }

    WorkflowLoader.add_implicit_resolver('tag:yaml.org,2002:bool', re.compile(r'^(?:true|false)$'), ['t', 'f'])

    def unique_mapping(loader, node):
        result = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=True)
            require(isinstance(key, str), 'YAML mapping keys must be strings')
            require(key not in result, f'YAML duplicate key: {key}')
            result[key] = loader.construct_object(value_node, deep=True)
        return result

    WorkflowLoader.add_constructor('tag:yaml.org,2002:map', unique_mapping)
    try:
        for event in yaml_mod.parse(source):
            require(not isinstance(event, yaml_mod.AliasEvent) and not getattr(event, 'anchor', None),
                    'YAML anchors and aliases are unsupported')
            require(not getattr(event, 'tag', None), 'Explicit YAML tags are unsupported')
        return yaml_mod.load(source, Loader=WorkflowLoader)
    except yaml_mod.YAMLError as exc:
        raise InvalidWorkflow(f'YAML: {exc}') from exc


def read_yaml_file(path, label='workflow'):
    with path.open('rb') as stream:
        raw = stream.read(1024 * 1024 + 1)
    require(len(raw) <= 1024 * 1024, f'{label}: maximum size is 1 MiB')
    return load_yaml(raw.decode('utf-8-sig'))


def validate_source(source, where):
    text_value(source, where)
    require(source == source.strip(), f'{where}: leading or trailing whitespace is not allowed')
    require(not source.startswith('-'), f'{where}: source must not start with "-"')
    require(not SHELL_UNSAFE.search(source), f'{where}: shell metacharacters or whitespace are not allowed')
    if GITHUB_SHORTHAND.fullmatch(source):
        segments = source.split('/')
        require(all(seg not in ('.', '..') and '..' not in seg for seg in segments),
                f'{where}: invalid repository shorthand')
        return
    if source.startswith('https://'):
        parsed = urlparse(source)
        try:
            _ = parsed.port
        except ValueError as exc:
            raise InvalidWorkflow(f'{where}: invalid URL port') from exc
        require(parsed.scheme == 'https' and bool(parsed.hostname), f'{where}: invalid https URL')
        require('@' not in parsed.netloc, f'{where}: embedded credentials in URL are not allowed')
        require(not parsed.query and not parsed.fragment, f'{where}: query strings and fragments are not allowed')
        require('//' not in parsed.path, f'{where}: invalid URL path')
        segments = [seg for seg in parsed.path.split('/') if seg]
        require(len(segments) >= 2 and all(seg not in ('.', '..') for seg in segments),
                f'{where}: URL must point to a repository path')
        return
    raise InvalidWorkflow(f'{where}: expected owner/repo or https:// repository URL')


def validate_ref(ref, source, where):
    text_value(ref, where)
    require(ref == ref.strip(), f'{where}: leading or trailing whitespace is not allowed')
    require(not SHELL_UNSAFE.search(ref), f'{where}: shell metacharacters or whitespace are not allowed')
    require(bool(REF_PATTERN.fullmatch(ref)) and '..' not in ref and '//' not in ref and not ref.endswith('/'),
            f'{where}: invalid git ref')
    require('/tree/' not in source and '/-/tree/' not in source,
            f'{where}: ref conflicts with tree path already present in source URL')


def validate_catalog(data):
    mapping(data, {'version', 'skills'}, {'version', 'skills'}, 'catalog')
    require(type(data['version']) is int and data['version'] == 1, 'catalog.version: only integer 1 is supported')
    require(isinstance(data['skills'], dict), 'catalog.skills: expected mapping')
    entries = {}
    for name, entry in data['skills'].items():
        require(isinstance(name, str) and bool(SKILL_NAME.fullmatch(name)),
                f'catalog.skills.{name}: expected skill identifier')
        where = f'catalog.skills.{name}'
        mapping(entry, {'source', 'skill', 'ref', 'install', 'description'}, {'source'}, where)
        validate_source(entry['source'], f'{where}.source')
        if 'skill' in entry:
            text_value(entry['skill'], f'{where}.skill')
            require(bool(SKILL_NAME.fullmatch(entry['skill'])), f'{where}.skill: expected skill identifier')
            upstream_skill = entry['skill']
        else:
            upstream_skill = name.split(':', 1)[-1]
        ref = None
        if 'ref' in entry:
            validate_ref(entry['ref'], entry['source'], f'{where}.ref')
            ref = entry['ref']
        install_mode = 'single'
        if 'install' in entry:
            require(isinstance(entry['install'], str) and entry['install'] in INSTALL_MODES,
                    f'{where}.install: expected single or all')
            install_mode = entry['install']
        description = None
        if 'description' in entry:
            text_value(entry['description'], f'{where}.description')
            description = entry['description']
        entries[name] = {
            'source': entry['source'],
            'skill': upstream_skill,
            'ref': ref,
            'install': install_mode,
            'description': description,
        }
    return entries


def load_lockfile(lock_path, warnings):
    entries = {}
    try:
        with lock_path.open('rb') as stream:
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            warnings.append(f'{lock_path.name}: skipped because file exceeds 1 MiB')
            return entries
        data = json.loads(raw.decode('utf-8-sig'))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        warnings.append(f'{lock_path.name}: skipped unreadable lockfile ({exc})')
        return entries
    if not isinstance(data, dict) or not isinstance(data.get('skills'), dict):
        warnings.append(f'{lock_path.name}: skipped lockfile without valid "skills" mapping')
        return entries
    for name, info in data['skills'].items():
        if not isinstance(name, str) or not SKILL_NAME.fullmatch(name) or not isinstance(info, dict):
            continue
        source = info.get('source')
        if not isinstance(source, str):
            continue
        try:
            validate_source(source, f'skills-lock.json.{name}.source')
        except InvalidWorkflow:
            warnings.append(f'{lock_path.name}: skipped unsupported source for {name!r}')
            continue
        commit = info.get('commit')
        ref = None
        if isinstance(commit, str) and commit.strip():
            try:
                validate_ref(commit, source, f'skills-lock.json.{name}.commit')
                ref = commit
            except InvalidWorkflow:
                ref = None
        entries[name] = {
            'source': source,
            'skill': name.split(':', 1)[-1],
            'ref': ref,
            'install': 'single',
        }
    return entries


def build_install_plan(name, source, skill, ref, from_kind, install_mode='single'):
    target = source
    note = None
    if ref:
        if GITHUB_SHORTHAND.fullmatch(source):
            target = f'https://github.com/{source}/tree/{ref}'
        else:
            parsed = urlparse(source)
            segments = [seg for seg in parsed.path.split('/') if seg]
            if parsed.hostname == 'github.com' and len(segments) == 2:
                repo = segments[1][:-4] if segments[1].endswith('.git') else segments[1]
                target = f'https://github.com/{segments[0]}/{repo}/tree/{ref}'
            else:
                note = 'Non-GitHub URL with ref: verify ref pinning or specify the host tree URL directly in source.'
    skill_arg = '*' if install_mode == 'all' else skill
    plan = {
        'name': name,
        'from': from_kind,
        'source': source,
        'skill': skill,
        'ref': ref,
        'install_mode': install_mode,
        'install_project': ['npx', '--yes', 'skills', 'add', target, '--skill', skill_arg, '-y'],
        'install_global': ['npx', '--yes', 'skills', 'add', target, '--skill', skill_arg, '--global', '-y'],
    }
    if from_kind == 'lockfile':
        plan['lockfile_restore'] = ['npx', '--yes', 'skills', 'install']
    if note:
        plan['note'] = note
    return plan


def _candidate_skill_files(root, name):
    if ':' in name:
        plugin, short = name.split(':', 1)
        return [
            root / plugin / short / 'SKILL.md',
            root / name / 'SKILL.md',
            root / short / 'SKILL.md',
        ]
    return [root / name / 'SKILL.md']


def _display_path(path, base, home=None):
    resolved = path.resolve()
    try:
        return resolved.relative_to(base).as_posix()
    except ValueError:
        pass
    if home is not None:
        try:
            return '~/' + resolved.relative_to(home).as_posix()
        except ValueError:
            pass
    return resolved.as_posix()


def find_installed_skill(name, project_root, global_roots, home=None):
    for rel_root in PROJECT_SKILL_ROOTS:
        base = project_root / rel_root
        if not base.is_dir():
            continue
        for candidate in _candidate_skill_files(base, name):
            if candidate.is_file():
                return 'project', _display_path(candidate, project_root)
    for g_root in global_roots:
        if not g_root.is_dir():
            continue
        for candidate in _candidate_skill_files(g_root, name):
            if candidate.is_file():
                return 'global', _display_path(candidate, project_root, home=home)
    return None


def _dedupe_commands(plans, key):
    seen = set()
    commands = []
    for plan in plans:
        cmd = plan[key]
        sig = tuple(cmd)
        if sig not in seen:
            seen.add(sig)
            commands.append(cmd)
    return commands


def resolve_workflow_skills(
    workflow_path,
    skill_names,
    project_root=None,
    catalog_path=None,
    global_dirs=None,
    include_global=True,
    use_catalog=True,
):
    if project_root is not None:
        root = project_root.resolve()
    else:
        wf = workflow_path.resolve()
        if wf.parent.name == 'workflows' and wf.parent.parent.name == '.agents':
            root = wf.parent.parent.parent
        else:
            root = Path.cwd().resolve()

    warnings = []
    lock_file = root / 'skills-lock.json'
    lock_entries = load_lockfile(lock_file, warnings) if lock_file.is_file() else {}

    if catalog_path is not None:
        cat_file = catalog_path.resolve()
        cat_entries = validate_catalog(read_yaml_file(cat_file, 'catalog'))
    elif use_catalog and BUILTIN_CATALOG_PATH.is_file():
        cat_file = BUILTIN_CATALOG_PATH
        cat_entries = validate_catalog(read_yaml_file(cat_file, 'catalog'))
    else:
        cat_file = None
        cat_entries = {}

    home = Path.home().resolve()
    if global_dirs is not None:
        g_roots = [Path(item).expanduser().resolve() for item in global_dirs]
    elif include_global:
        g_roots = [home / rel for rel in GLOBAL_SKILL_ROOTS]
    else:
        g_roots = []

    available = []
    missing_installable = []
    missing_unknown = []
    used_catalog = False
    for name in skill_names:
        hit = find_installed_skill(name, root, g_roots, home=home)
        if hit is not None:
            scope, found_path = hit
            available.append({'name': name, 'scope': scope, 'path': found_path})
            continue
        if name in lock_entries:
            entry = lock_entries[name]
            missing_installable.append(
                build_install_plan(name, entry['source'], entry['skill'], entry['ref'], 'lockfile', entry['install'])
            )
            continue
        if name in cat_entries:
            used_catalog = True
            entry = cat_entries[name]
            missing_installable.append(
                build_install_plan(name, entry['source'], entry['skill'], entry['ref'], 'catalog', entry['install'])
            )
            continue
        missing_unknown.append(name)

    all_from_lockfile = bool(missing_installable) and all(item['from'] == 'lockfile' for item in missing_installable)
    return {
        'project_root': root.as_posix(),
        'lockfile': _display_path(lock_file, root) if lock_file.is_file() else None,
        'catalog': _display_path(cat_file, root, home=home) if (cat_file and (used_catalog or catalog_path is not None)) else None,
        'available': available,
        'missing_installable': missing_installable,
        'missing_unknown': missing_unknown,
        'lockfile_restore_command': ['npx', '--yes', 'skills', 'install'] if all_from_lockfile else None,
        'commands_project': _dedupe_commands(missing_installable, 'install_project'),
        'commands_global': _dedupe_commands(missing_installable, 'install_global'),
        'warnings': warnings,
    }


def entry_project(entry, output):
    """Match the directory identity before following the final workflow link."""
    parent = entry.absolute().parent
    roots = set()
    # A workflows directory may itself be a link. Retain every logical
    # ancestor as well as the actual target's ancestors for direct inputs.
    for path in (parent, parent.resolve(), output.absolute(), Path.cwd()):
        for ancestor in (path, *path.parents):
            canonical = ancestor / PROJECT_WORKFLOW_DIR
            if canonical.is_dir() and canonical.samefile(parent):
                roots.add(ancestor.resolve())
    require(len(roots) <= 1, f'ambiguous project workflow directory: {parent}')
    return next(iter(roots), None)


def find_workflow_file(workflow_name, project_root=None, builtin_dir=None):
    require(
        isinstance(workflow_name, str) and bool(IDENTIFIER.fullmatch(workflow_name)),
        'workflow name: use lowercase identifier matching [a-z][a-z0-9_-]*',
    )
    root = project_root.resolve() if project_root is not None else Path.cwd().resolve()
    b_dir = builtin_dir.resolve() if builtin_dir is not None else BUILTIN_WORKFLOWS_DIR.resolve()
    candidates = [
        ('project', root / PROJECT_WORKFLOW_DIR / f'{workflow_name}.yml'),
        ('project', root / PROJECT_WORKFLOW_DIR / f'{workflow_name}.yaml'),
        ('builtin', b_dir / f'{workflow_name}.yml'),
        ('builtin', b_dir / f'{workflow_name}.yaml'),
    ]
    for source_kind, candidate in candidates:
        if candidate.is_file():
            return candidate.resolve(), source_kind
    raise FileNotFoundError(
        f"workflow '{workflow_name}' not found in {(root / PROJECT_WORKFLOW_DIR).as_posix()} or {b_dir.as_posix()}"
    )


def validate_entrypoint(data, name):
    steps, skills = validate(data)
    require(data['name'] == name, f"workflow name {data['name']!r} must match file stem {name!r}")
    return steps, skills


def _scan_workflow_dir(directory):
    found = {}
    if not directory.is_dir():
        return found
    for suffix in ('.yml', '.yaml'):
        for path in sorted(directory.iterdir()):
            if not path.is_file() or path.suffix.lower() != suffix:
                continue
            stem = path.stem
            if stem not in found and IDENTIFIER.fullmatch(stem):
                found[stem] = path.resolve()
    return found


def list_workflows(project_root=None, builtin_dir=None, prefix='wf-'):
    root = project_root.resolve() if project_root is not None else Path.cwd().resolve()
    b_dir = builtin_dir.resolve() if builtin_dir is not None else BUILTIN_WORKFLOWS_DIR.resolve()
    project_map = _scan_workflow_dir(root / PROJECT_WORKFLOW_DIR)
    builtin_map = _scan_workflow_dir(b_dir)

    all_keys = sorted(set(project_map) | set(builtin_map))
    entries = []
    for key in all_keys:
        if key in project_map:
            wf_path = project_map[key]
            source_kind = 'project'
            overrides_builtin = key in builtin_map
        else:
            wf_path = builtin_map[key]
            source_kind = 'builtin'
            overrides_builtin = False

        item = {
            'name': key,
            'source': source_kind,
            'overrides_builtin': overrides_builtin,
            'path': wf_path.as_posix(),
            'valid': False,
            'skill_name': prefix + key.replace('_', '-'),
            'display_name': None,
            'description': None,
            'skills': [],
            'error': None,
        }
        try:
            data = read_yaml_file(wf_path, 'workflow')
            active, _ = find_workflow_file(key, root, b_dir)
            require(active.samefile(wf_path), f'ambiguous workflow: {key}')
            _, skill_names = validate_entrypoint(data, key)
            item['valid'] = True
            item['skills'] = skill_names
            item['description'] = data.get('description')
            skill_meta = data.get('skill') if isinstance(data.get('skill'), dict) else {}
            if isinstance(skill_meta.get('name'), str):
                item['skill_name'] = skill_meta['name']
            if isinstance(skill_meta.get('display_name'), str):
                item['display_name'] = skill_meta['display_name']
        except (ValueError, OSError, RecursionError, RuntimeError) as exc:
            item['error'] = str(exc)
        entries.append(item)

    return {
        'project_root': root.as_posix(),
        'project_workflows_dir': (root / PROJECT_WORKFLOW_DIR).as_posix(),
        'builtin_workflows_dir': b_dir.as_posix(),
        'workflows': entries,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workflow', nargs='?', type=Path, help='Workflow YAML file to validate')
    parser.add_argument('--workflow', dest='workflow_name', metavar='NAME',
                        help='Resolve a workflow by name (checks .agents/workflows/<name>.yml|.yaml first, then built-in workflows)')
    parser.add_argument('--list-workflows', action='store_true',
                        help='List available workflows from project .agents/workflows/ and built-in assets/workflows/')
    parser.add_argument('--check-catalog', type=Path, metavar='FILE',
                        help='Validate a standalone skill source catalog YAML file (e.g. assets/skills.yml)')
    parser.add_argument('--resolve', action='store_true',
                        help='Read-only scan for installed skills and resolve missing sources from skills-lock.json or built-in assets/skills.yml')
    parser.add_argument('--project-root', type=Path, help='Override inferred project root for --workflow, --list-workflows, and --resolve')
    parser.add_argument('--catalog', type=Path, help='Override built-in assets/skills.yml source catalog for --resolve')
    parser.add_argument('--no-catalog', action='store_true',
                        help='Skip built-in assets/skills.yml fallback during --resolve (check local and skills-lock.json only)')
    parser.add_argument('--global-dir', action='append', dest='global_dirs',
                        help='Override global skill directory to scan during --resolve (repeatable)')
    parser.add_argument('--no-global', action='store_true', help='Skip scanning user global skill directories during --resolve')
    parser.add_argument('--json', action='store_true', help='Print one JSON result')
    args = parser.parse_args()

    mode_count = sum(bool(flag) for flag in (args.workflow, args.workflow_name, args.list_workflows, args.check_catalog))
    if mode_count != 1:
        parser.error('provide exactly one of: workflow FILE, --workflow NAME, --list-workflows, or --check-catalog FILE')

    if args.list_workflows:
        listing = list_workflows(project_root=args.project_root)
        if args.json:
            print(json.dumps(listing, ensure_ascii=True))
        else:
            workflows = listing['workflows']
            print(f"Available workflows ({len(workflows)}):")
            for item in workflows:
                tag = 'project, overrides builtin' if item['overrides_builtin'] else item['source']
                label = f" ({item['display_name']})" if item['display_name'] else ''
                if item['valid']:
                    desc = item['description'] or ''
                    summary = f": {desc}" if desc else ''
                    print(f"  - {item['name']}{label} [{tag}, /{item['skill_name']}]{summary}")
                else:
                    print(f"  - {item['name']} [{tag}, INVALID]: {item['error']}")
        return 0

    if args.check_catalog:
        result = {
            'valid': False,
            'catalog': str(args.check_catalog),
            'skills': [],
            'entries': {},
            'errors': [],
        }
        code = 0
        try:
            entries = validate_catalog(read_yaml_file(args.check_catalog, 'catalog'))
            result['entries'] = entries
            result['skills'] = list(entries)
            result['valid'] = True
        except (ValueError, RecursionError) as exc:
            result['errors'].append(str(exc))
            code = 1
        except (OSError, RuntimeError) as exc:
            result['errors'].append(str(exc))
            code = 2
        if args.json:
            print(json.dumps(result, ensure_ascii=True))
        elif result['valid']:
            print(f"Valid skill catalog: {len(result['skills'])} skill(s) registered.")
        else:
            print('\n'.join(result['errors']))
        return code

    result = {
        'valid': False,
        'workflow_path': None,
        'workflow_source': None,
        'steps': [],
        'skills': [],
        'errors': [],
    }
    code = 0
    try:
        if args.workflow_name:
            workflow_path, workflow_source = find_workflow_file(args.workflow_name, project_root=args.project_root)
        else:
            workflow_path, workflow_source = args.workflow.resolve(), 'path'
        result['workflow_path'] = workflow_path.as_posix()
        result['workflow_source'] = workflow_source
        data = read_yaml_file(workflow_path, 'workflow')
        if args.workflow_name:
            result['steps'], result['skills'] = validate_entrypoint(data, args.workflow_name)
        else:
            result['steps'], result['skills'] = validate(data)
        result['valid'] = True
        if args.resolve:
            resolution = resolve_workflow_skills(
                workflow_path,
                result['skills'],
                project_root=args.project_root,
                catalog_path=args.catalog,
                global_dirs=args.global_dirs,
                include_global=not args.no_global,
                use_catalog=not args.no_catalog,
            )
            result['resolution'] = resolution
            result['ready'] = not resolution['missing_installable'] and not resolution['missing_unknown']
            if not result['ready']:
                code = 3
    except (ValueError, RecursionError) as exc:
        result['errors'].append(str(exc))
        code = 1
    except (OSError, RuntimeError) as exc:
        result['errors'].append(str(exc))
        code = 2
    if args.json:
        print(json.dumps(result, ensure_ascii=True))
    elif result['valid'] and args.resolve:
        res = result['resolution']
        source_note = f" [{result['workflow_source']}: {result['workflow_path']}]" if result['workflow_path'] else ''
        if result['ready']:
            print(f"Valid workflow{source_note}: {len(result['steps'])} steps; all {len(res['available'])} skill(s) available.")
        else:
            lines = [
                f"Valid workflow{source_note} ({len(result['steps'])} steps), but missing skill(s): "
                f"{len(res['available'])} available, "
                f"{len(res['missing_installable'])} installable, "
                f"{len(res['missing_unknown'])} unknown."
            ]
            for item in res['missing_installable']:
                mode = ' [all]' if item['install_mode'] == 'all' else ''
                lines.append(f"  - [installable via {item['from']}] {item['name']} <- {item['source']}{mode}")
            for name in res['missing_unknown']:
                lines.append(f"  - [unknown source] {name}")
            print('\n'.join(lines))
    elif result['valid']:
        source_note = f" [{result['workflow_source']}: {result['workflow_path']}]" if result['workflow_path'] else ''
        print(f"Valid workflow{source_note}: {len(result['steps'])} steps; structure only, skills and runtime evidence not checked.")
    else:
        print('\n'.join(result['errors']))
    return code


if __name__ == '__main__':
    sys.exit(main())
