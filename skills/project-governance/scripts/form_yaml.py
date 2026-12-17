"""Standalone copy of the repository's offline YAML reader for Issue Forms."""
import json
import re

YAML11_BOOLS = {'yes', 'no', 'y', 'n', 'on', 'off', 'True', 'False', 'TRUE', 'FALSE', 'Yes', 'No', 'ON', 'OFF'}


class InvalidForm(ValueError):
    pass


def require(test, message):
    if not test:
        raise InvalidForm(message)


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
    raise InvalidForm(f'YAML line {line_no}: expected mapping key: value')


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
            raise InvalidForm(f'YAML line {line_no}: invalid double-quoted string: {exc}') from exc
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
                except InvalidForm:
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
            raise InvalidForm(f'YAML line {rem_line}: multiple YAML documents are unsupported')
    if rem_pos < len(raw_lines) and _is_doc_marker(rem_content, '---'):
        raise InvalidForm(f'YAML line {rem_line}: multiple YAML documents are unsupported')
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
        raise InvalidForm(f'YAML: {exc}') from exc
