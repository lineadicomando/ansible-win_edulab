#!/usr/bin/env python3
"""Check the templates in the names of plays, blocks and tasks.

Ansible templates a task name once, with the variables of the first host, before
--user becomes ansible_user and even when the task is skipped: a value that differs
between hosts is shown for all of them, an undefined one is a warning and a garbled
title. In the name of a block or a play it is an error. Hence:

- names of plays and blocks: no template;
- names of tasks: only the expressions listed in task_names_allowed.txt, beside this
  file, one per line, '*' standing for part of an identifier.

The same file is in tools/ of the collection win_workman and of the project win_edulab;
the lists differ. Usage: check_task_names.py PATH...
"""
import re
import sys
from pathlib import Path

import yaml

ALLOWED = Path(__file__).with_name("task_names_allowed.txt")
PLAY_TASKS = ("pre_tasks", "tasks", "post_tasks", "handlers")
BLOCK_TASKS = ("block", "rescue", "always")


def allowed_patterns():
    lines = (line.strip() for line in ALLOWED.read_text(encoding="utf-8").splitlines())
    return [re.compile(re.escape(line).replace(r"\*", r"\w*"))
            for line in lines if line and not line.startswith("#")]


def problems(entries, patterns):
    """Yield (line, message) for the plays, blocks and tasks of a sequence node."""
    if not isinstance(entries, yaml.SequenceNode):
        return
    for entry in entries.value:
        if not isinstance(entry, yaml.MappingNode):
            continue
        keys = {key.value: value for key, value in entry.value}
        kind = ("play" if "hosts" in keys or any("import_playbook" in key for key in keys)
                else "block" if "block" in keys else "task")
        name = keys.get("name")
        if isinstance(name, yaml.ScalarNode) and "{" in name.value:
            line = name.start_mark.line + 1
            if kind != "task" and ("{{" in name.value or "{%" in name.value):
                yield line, f"template in the name of a {kind}: {name.value}"
            elif "{%" in name.value:
                yield line, f"statement in the name of a task: {name.value}"
            else:
                for expression in re.findall(r"{{-?(.*?)-?}}", name.value, re.DOTALL):
                    expression = " ".join(expression.split())
                    if not any(pattern.fullmatch(expression) for pattern in patterns):
                        yield line, f"'{expression}' in the name of a task: {name.value}"
        for key in PLAY_TASKS if kind == "play" else BLOCK_TASKS:
            yield from problems(keys.get(key), patterns)


def main(paths):
    if not paths:
        sys.exit(__doc__)
    patterns = allowed_patterns()
    checked = bad = 0
    for root in map(Path, paths):
        if not root.exists():
            sys.exit(f"{root}: no such file or directory")
        files = [root] if root.is_file() else sorted(
            path for path in root.rglob("*") if path.suffix in (".yaml", ".yml"))
        for path in files:
            checked += 1
            with path.open(encoding="utf-8") as stream:
                for document in yaml.compose_all(stream, Loader=yaml.SafeLoader):
                    for line, message in problems(document, patterns):
                        bad += 1
                        print(f"{path}:{line}: {message}")
    print(f"{checked} files checked, {bad} names to change")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
