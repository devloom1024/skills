"""Initialize missing collaboration files or check an existing repository."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import sys

from form_yaml import load_yaml

TEMPLATES = Path(__file__).resolve().parents[1] / "assets/templates"
FORMS = ("bug", "feature", "task")
DEFAULTS = {
    "pr": ".github/pull_request_template.md",
    "contributing": "CONTRIBUTING.md",
    "collaboration": "docs/COLLABORATION.md",
    **{name: f".github/ISSUE_TEMPLATE/{name}.yml" for name in FORMS},
}
FIELD_ID = re.compile(r"[a-zA-Z0-9_-]+")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate key: {key}")
        result[key] = value
    return result


def local(root, name):
    require(text(name) and "\\" not in name and ":" not in name, f"invalid path: {name!r}")
    path = PurePosixPath(name)
    require(not path.is_absolute() and name == str(path) and path.parts and ".." not in path.parts
            and all(part.casefold() != ".git" for part in path.parts), f"invalid path: {name}")
    target = root / path
    require(target.resolve() == target and not target.is_symlink(), f"linked path: {name}")
    return target


def config_for(root, filename):
    config = json.loads(local(root, filename).read_text(encoding="utf-8"), object_pairs_hook=unique) if filename else {}
    require(isinstance(config, dict) and not config.keys() - {"paths", "required", "fields"}, "invalid config keys")
    for key in ("paths", "required", "fields"):
        mapping = config.setdefault(key, {})
        allowed = FORMS if key == "fields" else DEFAULTS
        require(isinstance(mapping, dict) and all(k in allowed for k in mapping), f"invalid {key}")
    for items in config["required"].values():
        require(isinstance(items, list) and all(text(v) for v in items), "expected a list of required strings")
    for extra in config["fields"].values():
        require(isinstance(extra, dict), "expected field id to label mapping")
        for key, label in extra.items():
            require(FIELD_ID.fullmatch(key) and text(label), "invalid form field")
    return config


def discover(root, key):
    if key == "collaboration":
        return DEFAULTS[key]
    choices = []
    for folder in (".github", "docs", "."):
        parent = root if folder == "." else local(root, folder)
        if not parent.is_dir():
            continue
        for item in parent.iterdir():
            if key in FORMS:
                if folder == ".github" and item.name.lower() == "issue_template" and item.is_dir():
                    local(root, item.relative_to(root).as_posix())
                    choices.extend(p for p in item.iterdir() if p.suffix.lower() in (".yml", ".yaml")
                                   and key in re.split(r"[-_]", p.stem.lower()))
            elif item.name.lower() == Path(DEFAULTS[key]).name.lower():
                choices.append(item)
            elif key == "pr" and item.name.lower() == "pull_request_template" and item.is_dir():
                local(root, item.relative_to(root).as_posix())
                choices.extend(item.glob("*.md"))
    require(len(choices) <= 1, f"multiple {key} templates, specify paths.{key}")
    return choices[0].relative_to(root).as_posix() if choices else DEFAULTS[key]


def check_form(source):
    form = load_yaml(source)
    require(isinstance(form, dict) and text(form.get("name")) and text(form.get("description")), "missing form name or description")
    require(isinstance(form.get("body"), list), "expected form body list")
    ids = set()
    implicit_labels = set()
    inputs = 0
    for item in form["body"]:
        require(isinstance(item, dict), "invalid field")
        kind = item.get("type")
        require(kind in ("input", "textarea", "dropdown", "checkboxes", "markdown"), "unknown field type")
        attrs = item.get("attributes")
        require(isinstance(attrs, dict), "missing attributes")
        if "id" in item:
            key = item["id"]
            require(text(key) and FIELD_ID.fullmatch(key) and key not in ids, f"invalid or duplicate field id: {key}")
            ids.add(key)
        if kind == "markdown":
            require(text(attrs.get("value")), "missing markdown value")
            continue
        inputs += 1
        require(text(attrs.get("label")), "missing field label")
        if "id" not in item:
            label = attrs["label"].strip().casefold()
            require(label not in implicit_labels, f"duplicate label without field id: {label}")
            implicit_labels.add(label)
        if kind in ("dropdown", "checkboxes"):
            options = attrs.get("options")
            require(isinstance(options, list) and options, "missing options")
            labels = set()
            for option in options:
                valid = text(option) if kind == "dropdown" else isinstance(option, dict) and text(option.get("label"))
                require(valid, "invalid option")
                label = (option if kind == "dropdown" else option["label"]).strip()
                require(label not in labels, f"duplicate option: {label}")
                labels.add(label)
        validations = item.get("validations", {})
        require(isinstance(validations, dict) and isinstance(validations.get("required", False), bool), "invalid required flag")
    require(inputs, "form needs at least one input")
    return form["name"].strip().casefold()


def run(root, config, initialize):
    pending = {}
    found = {}
    names = {}
    folder = local(root, ".github/ISSUE_TEMPLATE")
    if folder.is_dir():
        for item in sorted(folder.iterdir()):
            if item.suffix.lower() not in (".yml", ".yaml") or item.stem.casefold() == "config":
                continue
            name = item.relative_to(root).as_posix()
            form_name = check_form(local(root, name).read_text(encoding="utf-8-sig"))
            require(form_name not in names, f"duplicate form name: {form_name}")
            names[form_name] = name
    for key in DEFAULTS:
        if key in config["paths"]:
            name = config["paths"][key]
        else:
            name = discover(root, key)
            if key in FORMS and key in names:
                require(not (root / name).exists() or name == names[key], f"ambiguous form, specify paths.{key}")
                name = names[key]
        path = local(root, name)
        if key in FORMS:
            require(path.stem.casefold() != "config", f"reserved Issue chooser path: {name}")
            require(path.parent == root / ".github/ISSUE_TEMPLATE" and path.suffix in (".yml", ".yaml"), f"invalid form path: {name}")
        else:
            require(path.suffix.lower() == ".md", f"expected Markdown: {name}")
        for other in found.values():
            previous = PurePosixPath(other.casefold())
            current = PurePosixPath(name.casefold())
            require(not current.is_relative_to(previous) and not previous.is_relative_to(current),
                    f"conflicting paths: {other}, {name}")
        for parent in path.parents:
            if parent == root:
                break
            require(not parent.exists() or parent.is_dir(), f"expected directory: {parent}")
        found[key] = name
        if path.exists():
            require(path.is_file(), f"expected file: {name}")
            content = path.read_text(encoding="utf-8-sig")
        else:
            require(initialize, f"missing {name}")
            template = TEMPLATES / (key + (".yml" if key in FORMS else ".md"))
            content = template.read_text(encoding="utf-8")
            for field, label in config["fields"].get(key, {}).items():
                content += f"  - type: input\n    id: {json.dumps(field)}\n    attributes:\n      label: {json.dumps(label, ensure_ascii=False)}\n"
            pending[path] = content
        require(text(content), f"empty {name}")
        for token in config["required"].get(key, []):
            require(token in content, f"{name}: missing {token}")
        if key in FORMS:
            form_name = check_form(content)
            require(names.get(form_name, name) == name, f"duplicate form name: {form_name}")
            names[form_name] = name
    for path, content in pending.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as stream:
            stream.write(content)
    return {"paths": found, "created": [path.relative_to(root).as_posix() for path in pending]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "check"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--config")
    args = parser.parse_args()
    try:
        root = args.root.resolve(strict=True)
        require(root.is_dir(), "expected project directory")
        print(json.dumps(run(root, config_for(root, args.config), args.action == "init"), ensure_ascii=False))
    except (ValueError, OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
