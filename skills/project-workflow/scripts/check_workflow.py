#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["PyYAML>=6.0,<7"]
# ///
"""Validate workflow YAML without invoking skills or evaluating runtime results.

Uses PyYAML 6 when installed; falls back to a strict Python standard-library parser
covering the documented workflow v1 YAML subset (and JSON).
"""
import argparse
import json
from pathlib import Path
import re
import sys

IDENTIFIER = re.compile(r'[a-z][a-z0-9_-]*\Z')
SKILL_NAME = re.compile(r'[a-z0-9][a-z0-9-]*(?::[a-z0-9][a-z0-9-]*)?\Z')
FIELDS = {'status', 'changed', 'has_findings', 'has_unresolved'}
STATUSES = {'completed', 'skipped', 'blocked', 'failed'}
CONTEXTS = {'shared', 'isolated'}
YAML11_BOOLS = {'yes', 'no', 'y', 'n', 'on', 'off', 'True', 'False', 'TRUE', 'FALSE', 'Yes', 'No', 'ON', 'OFF'}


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


def condition(value, previous, where, depth=0):
    require(depth < 8, f'{where}: maximum condition nesting is 8')
    require(isinstance(value, dict), f'{where}: expected condition mapping')
    if set(value) in ({'all'}, {'any'}):
        operator = next(iter(value))
        nonempty_list(value[operator], f'{where}.{operator}')
        for index, child in enumerate(value[operator]):
            condition(child, previous, f'{where}.{operator}[{index}]', depth + 1)
        return
    if set(value) == {'not'}:
        condition(value['not'], previous, f'{where}.not', depth + 1)
        return
    mapping(value, {'step', 'field', 'equals'}, {'step', 'field', 'equals'}, where)
    text_value(value['step'], f'{where}.step')
    require(value['step'] in previous, f'{where}.step: must reference an earlier step')
    field = value['field']
    require(isinstance(field, str) and field in FIELDS, f'{where}.field: unsupported result field')
    expected = value['equals']
    if field == 'status':
        require(isinstance(expected, str) and expected in STATUSES, f'{where}.equals: unsupported status')
    else:
        require(type(expected) is bool, f'{where}.equals: expected literal true or false')


def validate(data):
    mapping(data, {'version', 'name', 'description', 'steps'}, {'version', 'name', 'steps'}, 'workflow')
    require(type(data['version']) is int and data['version'] == 1, 'version: only integer 1 is supported')
    text_value(data['name'], 'name')
    require(bool(IDENTIFIER.fullmatch(data['name'])), 'name: use lowercase identifier')
    if 'description' in data:
        text_value(data['description'], 'description')
    nonempty_list(data['steps'], 'steps')
    previous, skill_names = [], []
    for index, step in enumerate(data['steps']):
        where = f'steps[{index}]'
        mapping(step, {'id', 'name', 'context', 'when', 'skills'}, {'id', 'skills'}, where)
        text_value(step['id'], f'{where}.id')
        require(bool(IDENTIFIER.fullmatch(step['id'])), f'{where}.id: use lowercase identifier')
        require(step['id'] not in previous, f'{where}.id: duplicate step id')
        if 'name' in step:
            text_value(step['name'], f'{where}.name')
        if 'context' in step:
            require(isinstance(step['context'], str) and step['context'] in CONTEXTS,
                    f'{where}.context: expected shared or isolated')
        if 'when' in step:
            condition(step['when'], previous, f'{where}.when')
        nonempty_list(step['skills'], f'{where}.skills')
        for skill_index, skill in enumerate(step['skills']):
            location = f'{where}.skills[{skill_index}]'
            mapping(skill, {'name', 'instruction'}, {'name', 'instruction'}, location)
            text_value(skill['name'], f'{location}.name')
            require(bool(SKILL_NAME.fullmatch(skill['name'])), f'{location}.name: expected skill identifier, not path')
            text_value(skill['instruction'], f'{location}.instruction')
            if skill['name'] not in skill_names:
                skill_names.append(skill['name'])
        previous.append(step['id'])
    return previous, skill_names


def _strip_comment(line):
    in_single = in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == '\\' and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == '#' and not in_single and not in_double and (idx == 0 or line[idx - 1].isspace()):
            return line[:idx].rstrip()
    require(not in_single and not in_double, f'YAML: unterminated quote in {line!r}')
    return line.rstrip()


def _split_top_level(text, sep):
    parts, start, depth = [], 0, 0
    in_single = in_double = escaped = False
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == '\\' and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double:
            if ch in '{[':
                depth += 1
            elif ch in '}]':
                depth -= 1
                require(depth >= 0, f'YAML: unbalanced brackets in {text!r}')
            elif ch == sep and depth == 0:
                parts.append(text[start:idx])
                start = idx + 1
    require(depth == 0 and not in_single and not in_double, f'YAML: unbalanced flow expression {text!r}')
    parts.append(text[start:])
    return parts


def _split_key_value(text, line_no):
    in_single = in_double = escaped = False
    depth = 0
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == '\\' and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double:
            if ch in '{[':
                depth += 1
            elif ch in '}]':
                depth -= 1
            elif ch == ':' and depth == 0 and (idx + 1 == len(text) or text[idx + 1].isspace()):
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
        for entry in _split_top_level(inner, ','):
            entry = entry.strip()
            if not entry:
                continue
            k_raw, v_raw = _split_key_value(entry, line_no)
            key = _parse_key(k_raw, line_no)
            require(key not in result, f'YAML duplicate key: {key}')
            require(bool(v_raw), f'YAML line {line_no}: missing value for key {key}')
            result[key] = _parse_scalar(v_raw, line_no)
        return result
    if raw.startswith('[') and raw.endswith(']'):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        items = _split_top_level(inner, ',')
        return [_parse_scalar(item.strip(), line_no) for item in items if item.strip()]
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


def _load_yaml_stdlib(source):
    raw_lines = source.splitlines()
    doc_markers = 0
    cleaned = []
    for idx, raw in enumerate(raw_lines, 1):
        require('\t' not in raw, f'YAML line {idx}: tabs are not allowed for indentation')
        stripped_leading = raw.lstrip(' ')
        if stripped_leading in ('---', '...') or stripped_leading.startswith(('--- ', '... ')):
            if stripped_leading.startswith('---') and not cleaned and doc_markers == 0:
                doc_markers += 1
                continue
            raise InvalidWorkflow(f'YAML line {idx}: multiple YAML documents are unsupported')
        cleaned.append((idx, raw))

    def next_significant(pos):
        while pos < len(cleaned):
            line_no, raw = cleaned[pos]
            without_comment = _strip_comment(raw)
            if without_comment.strip():
                indent = len(without_comment) - len(without_comment.lstrip(' '))
                return pos, line_no, indent, without_comment.strip()
            pos += 1
        return len(cleaned), 0, -1, ''

    def parse_literal_block(pos, parent_indent, chomp):
        block_lines = []
        block_indent = None
        while pos < len(cleaned):
            line_no, raw = cleaned[pos]
            if not raw.strip():
                block_lines.append((line_no, ''))
                pos += 1
                continue
            indent = len(raw) - len(raw.lstrip(' '))
            if indent <= parent_indent:
                break
            if block_indent is None:
                block_indent = indent
            require(indent >= block_indent, f'YAML line {line_no}: inconsistent block scalar indentation')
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
        require(pos < len(cleaned), 'YAML: unexpected end of document')
        require(indent == expected_indent, f'YAML line {line_no}: unexpected indentation {indent} (expected {expected_indent})')
        if content.startswith(('{', '[')):
            val = _parse_scalar(content, line_no)
            return val, pos + 1
        if content == '-' or content.startswith('- '):
            return parse_sequence(pos, expected_indent)
        return parse_mapping(pos, expected_indent)

    def parse_sequence(pos, seq_indent):
        items = []
        while True:
            pos, line_no, indent, content = next_significant(pos)
            if pos >= len(cleaned) or indent < seq_indent:
                break
            require(indent == seq_indent, f'YAML line {line_no}: invalid sequence indentation')
            if not (content == '-' or content.startswith('- ')):
                break
            rest = content[1:].lstrip(' ')
            item_indent = seq_indent + 2
            if not rest:
                val, pos = parse_node(pos + 1, item_indent)
                items.append(val)
                continue
            require(not rest.startswith(('&', '*', '!')),
                    'YAML anchors, aliases, and explicit tags are unsupported')
            if rest.startswith(('{', '[')):
                items.append(_parse_scalar(rest, line_no))
                pos += 1
                continue
            if ':' in rest:
                try:
                    k_raw, v_raw = _split_key_value(rest, line_no)
                except InvalidWorkflow:
                    k_raw = None
                else:
                    actual_key_indent = len(cleaned[pos][1]) - len(cleaned[pos][1].lstrip(' ')) + 2
                    first_entry, pos = parse_mapping_entry(pos, line_no, actual_key_indent, k_raw, v_raw)
                    item_map = dict(first_entry)
                    next_pos, _, next_indent, _ = next_significant(pos)
                    if next_pos < len(cleaned) and next_indent == actual_key_indent:
                        more_map, pos = parse_mapping(pos, actual_key_indent, initial=item_map)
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
            next_pos, next_line, next_indent, _ = next_significant(pos + 1)
            require(next_pos < len(cleaned) and next_indent > map_indent,
                    f'YAML line {line_no}: mapping key "{key}" requires an indented block or value')
            val, next_pos = parse_node(next_pos, next_indent)
            return {key: val}, next_pos
        return {key: _parse_scalar(v_raw, line_no)}, pos + 1

    def parse_mapping(pos, map_indent, initial=None):
        result = {} if initial is None else dict(initial)
        while True:
            pos, line_no, indent, content = next_significant(pos)
            if pos >= len(cleaned) or indent < map_indent:
                break
            require(indent == map_indent, f'YAML line {line_no}: invalid mapping indentation')
            if content == '-' or content.startswith('- '):
                break
            k_raw, v_raw = _split_key_value(content, line_no)
            entry, pos = parse_mapping_entry(pos, line_no, map_indent, k_raw, v_raw)
            key = next(iter(entry))
            require(key not in result, f'YAML duplicate key: {key}')
            result.update(entry)
        return result, pos

    pos, _, first_indent, _ = next_significant(0)
    require(pos < len(cleaned), 'workflow: expected mapping')
    data, end_pos = parse_node(pos, first_indent)
    rem_pos, rem_line, _, _ = next_significant(end_pos)
    require(rem_pos >= len(cleaned), f'YAML line {rem_line}: unexpected trailing content')
    return data


def load_yaml(source, force_stdlib=False):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workflow', type=Path)
    parser.add_argument('--json', action='store_true', help='Print one JSON result')
    args = parser.parse_args()
    result = {'valid': False, 'steps': [], 'skills': [], 'errors': []}
    code = 0
    try:
        with args.workflow.open('rb') as stream:
            raw = stream.read(1024 * 1024 + 1)
        require(len(raw) <= 1024 * 1024, 'workflow: maximum size is 1 MiB')
        data = load_yaml(raw.decode('utf-8-sig'))
        result['steps'], result['skills'] = validate(data)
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
        print(f"Valid workflow: {len(result['steps'])} steps; structure only, skills and runtime evidence not checked.")
    else:
        print('\n'.join(result['errors']))
    return code


if __name__ == '__main__':
    sys.exit(main())
