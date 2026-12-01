---
name: ansible-jinja2
description: "Use when writing or debugging Jinja2 in Ansible (filters, tests, ternary, loops), fixing ansible-core 2.20 type-safety errors (explicit int/bool/list, None to empty string) or converting Python patterns (comprehensions to map/select, dict2items). Trigger: filter-chain, list-comprehension, ternary, dict2items, type-safety"
---

# Jinja2 in Ansible: what goes wrong with ansible-core 2.20

Standard Jinja and Ansible filters are assumed known; this is what costs time here.

- **Templates are always native**: a list or an int stays one, nothing turns into a
  string by itself. Cast on purpose (`| int`, `| bool`, `| string`): values from `-e
  key=value` and from surveys are strings, `-e '{"k": false}'` is a real boolean.
- **`default(x, true)` also replaces `false`, `0` and `''`**. For a boolean option use
  `default(true)`: `default(true, true)` made `win_workman_exec_wait_tree: false`
  impossible. For a string that may be empty (`win_workman_action`) use
  `default('on', true)`.
- **A conditional must be a boolean**: `when: mylist` fails, write `mylist | length > 0`.
  `length >= 0` is always true. `when` takes a bare expression, no `{{ }}`.
- **`None`**: `none | string` is `'None'` (length 4). Test `is not none` first.
- **No comprehensions, lambda or assignment in `{{ }}`**: use `map`, `select`,
  `selectattr`, `rejectattr`, `dict2items`, `combine`, `product`, `zip`. When each item
  needs several computed fields: `set_fact` in a loop with per-iteration `vars:`, or a
  `{%- for -%}` with `namespace()` inside the scalar (as in `wu/tasks/run_report.yaml`).
- **`loop` does not see its own `vars:` early**: a looped `include_*` evaluates its `when`
  for every item before the first one runs. Put the condition on a block inside.
- **Dotted keys that are dict methods**: `d.update`, `.items`, `.keys`, `.values`, `.get`,
  `.pop`, `.copy` return the method, silently. Rename the key or use `d['update']`.
- **Backslashes in literals are not decoded**: `'HKLM:\\X'` in a double-quoted YAML scalar
  keeps two backslashes, and a trailing `\'` breaks the template. Put the string in a YAML
  variable in single quotes (`prefix: 'HKLM:\ANSIBLE\'`) and use the variable; in a regex
  avoid `\b` (`'($|[^0-9A-Za-z])'`). Compare `DOMAIN\user` with a regex, `.` for the
  backslash.
- **Task names are templated once**, with the variables of the first host and even when
  the task is skipped: an undefined variable is a warning and a garbled name, in the name
  of a block or play an error. Names of blocks and plays stay plain; those of tasks use
  only what `tools/task_names_allowed.txt` lists (`tools/check_task_names.py`, in CI).
- **`--user` defines `ansible_user` late**: in task arguments, `when` and include `vars`,
  not in names nor in `loop` (copy it with `set_fact` first).
- **`match` anchors at the start only**, `search` anywhere; `is true` matches only the
  boolean.
- **Variable precedence**: play `vars:` rank below a role's `vars/main.yaml`; only `-e` or
  vars of the include override those. Override a role's computed value with `-e`.

Render a doubtful template on localhost with a throwaway playbook before running it on a
VM.
