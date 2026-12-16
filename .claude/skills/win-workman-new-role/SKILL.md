---
name: win-workman-new-role
description: Use when adding a new software role to the win_workman catalog — covers directory layout, vars/main.yaml schema definition, tasks/main.yaml dispatcher, dependency guards, meta/main.yaml and meta/mcp.yaml, and the catalog docs
---

# Adding a New Software Role to win_workman

## Overview

Every installable application is a **schema role**: a thin wrapper that defines the package schema in `vars/main.yaml` and delegates all workflow logic to `pkg_utils` via `include_role`. The role itself contains no install/uninstall logic.

---

## Directory Layout

```
roles/<schema>/
├── defaults/         # omit if no user-overridable vars
│   └── main.yaml
├── tasks/
│   └── main.yaml     # dispatcher — delegates to pkg_utils or custom act_*.yaml
├── vars/
│   └── main.yaml     # schema definition + supporting computed vars
└── meta/
    ├── main.yaml
    └── mcp.yaml      # read by the get_role_info MCP tool
```

For roles with custom actions (e.g., privacy enforcement, data removal), add:
```
tasks/
├── main.yaml
├── act_<custom_action>.yaml
└── ...
```

For roles with install/uninstall hooks, add the relevant hook files:
```
tasks/
├── main.yaml
├── after_install.yaml    # runs after pkg_act_on installs the package
├── after_uninstall.yaml  # runs after pkg_act_off uninstalls the package
└── ...                   # before_install.yaml, before_uninstall.yaml also supported
```

---

## Step 1 — vars/main.yaml (schema definition)

The template, the portable and 32/64-bit variants, and the per-user (`usr`) block are in
**win-workman-schema**. Set `role:` always: hooks are resolved through it. Head the file
with a comment block naming homepage and download page.

A per-user installer, run elevated over SSH, lands in the Ansible user's
`AppData\Local\Programs` with an HKCU uninstall key (Inno `PrivilegesRequired=lowest`, many
Electron apps): that package needs `usr`, and a `notes` line in `meta/mcp.yaml` saying so.

---

## Step 2 — tasks/main.yaml

Task names: plain text, except the expressions of the collection's
`tools/task_names_allowed.txt` (never a host value, never in a block name).

### Simple role (no custom actions, no hooks)

```yaml
---
- name: Dispatch to package workflow
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: pkg_workflow
  vars:
    win_workman_schema: "{{ win_workman_<schema>_schema }}"
```

### Role with custom actions

Dispatch the custom action first, then fall through to `pkg_workflow` for everything else.
`veyon` is the worked example in the catalog.

```yaml
---
- name: Dispatch action my_action
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.<schema>
    tasks_from: act_my_action
  when: win_workman_action == "my_action"

- name: Dispatch to package workflow
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: pkg_workflow
  vars:
    win_workman_schema: "{{ win_workman_<schema>_schema }}"
  when: win_workman_action not in ["my_action"]
```

### Role with install/uninstall hooks

Pass `win_workman_schema_hooks` as `vars:` directly to the `pkg_workflow` call — **not** in `defaults/main.yaml`. This scopes the hooks to the role's own workflow and prevents them from bleeding into dependency roles called beforehand.

```yaml
---
- name: Dispatch to package workflow
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: pkg_workflow
  vars:
    win_workman_schema: "{{ win_workman_<schema>_schema }}"
    win_workman_schema_hooks:
      after_install: true    # requires tasks/after_install.yaml
      after_uninstall: true  # requires tasks/after_uninstall.yaml
```

Each hook file is a standard task list. Use `win_workman_install_result.changed` / `win_workman_uninstall_result.changed` / `win_workman_uninstall_via_helper_result.changed` to guard conditional steps:

```yaml
# tasks/after_install.yaml
---
- name: Reboot after install
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: restart
  when: win_workman_install_result.changed | default(false) | bool
```

```yaml
# tasks/after_uninstall.yaml
---
- name: Reboot after uninstall
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: restart
  when: >-
    (win_workman_uninstall_result.changed | default(false) | bool)
    or (win_workman_uninstall_via_helper_result.changed | default(false) | bool)
```

### Role with a dependency on another schema role

Include the dependency role directly — there is no `install_dep` helper in `pkg_utils`:

```yaml
---
# win_workman_dep: lineadicomando.win_workman.<dep_schema>
- name: Install dependency <dep_schema>
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.<dep_schema>
  vars:
    win_workman_action: "on"
  when:
    - (win_workman_task.act | default('on', true)) == 'on'
    - "'nodep' not in (win_workman_task_argv | default([]))"

- name: Dispatch to package workflow
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: pkg_workflow
  vars:
    win_workman_schema: "{{ win_workman_<schema>_schema }}"
```

Two things in that guard are easy to get wrong, and both have been bugs:

- Guard on **`win_workman_task.act`**, not `win_workman_action`. Vars passed to
  `include_role` persist in the play, so after the dependency has been included with
  `win_workman_action: "on"` every later task in the run sees that value and
  `<schema>-info` would install the dependency too. The dispatcher reassigns
  `win_workman_task` on each loop iteration.
- Use **`default('on', true)`**, not bare `default('on')`. A bare task string like
  `winfsp` parses with `act` as the empty string, which a plain `default` leaves alone.

The `# win_workman_dep:` comment marks the dependency for readers and for
`grep -rn win_workman_dep roles/`; nothing generates docs from it, but keep it. The `nodep` condition lets `<schema>-on-nodep` skip the dependency.

Hooks stay correct across a dependency without any extra work, because `include_tasks`
resolves the hook file from `win_workman_schema.role` — a field of the schema dict passed
to `pkg_workflow` — not from a play-scoped fact. `gcpw` is the worked example: dependency
on `chrome`, plus `after_install` and `after_uninstall`.

---

## Step 3 — meta/main.yaml

```yaml
---
galaxy_info:
  author: Alessandro Gagliano <alessandro.gagliano@lineadicomando.it>
  license: GPL-3.0-or-later
  role_name: <schema>
  description: "<Display Name> package management"
  min_ansible_version: "2.20"
  platforms:
    - name: Windows
      versions:
        - all
dependencies:
  - role: lineadicomando.win_workman.pkg_utils
allow_duplicates: false        # catalog roles; management roles use true
```

---

## Step 4 — meta/mcp.yaml

Read by `get_role_info` and by `tools/fleet_skills.py`; every role has one. Quote a text
that contains `: `.

```yaml
---
display_name: <Display Name>
custom_actions:
  - name: <action>
    description: <what it does>
defaults:
  - var: win_workman_<schema>_<option>
    type: bool          # bool | str | int | list | dict
    default: false
    description: <what it controls>
notes: >
  Operational guidance — when to prefer the standalone playbook over run_tasks, or
  which action to use for an incremental update.
```

---

## Step 5 — Documentation

Create `docs/roles/catalog/<schema>.md` following `docs/roles/TEMPLATE.md`: only the
role-specific actions, the variables of `defaults/` and the notes the code does not make
obvious; no installer name or version (they live in `vars/main.yaml`).

Core and management roles live in `docs/roles/core/` and `docs/roles/management/`
instead. Update `docs/index.md` to add the role to the catalog table.

Then run `python3 tools/fleet_skills.py` in the collection: it regenerates the
cockpit-fleet skill catalog from the manifests, and CI fails when it is stale.

---

## Checklist

- [ ] `vars/main.yaml` — `win_workman_<schema>_schema` defined; `role:` set if the role uses hooks
- [ ] `tasks/main.yaml` — delegates to `pkg_workflow` (or custom dispatchers + `pkg_workflow`)
- [ ] `tasks/main.yaml` — hooks passed via `vars:` to `pkg_workflow`, not in `defaults/`
- [ ] `tasks/main.yaml` — dependencies guard on `(win_workman_task.act | default('on', true)) == 'on'`, with the `# win_workman_dep:` marker comment
- [ ] `meta/main.yaml` — present
- [ ] `meta/mcp.yaml` — present (required: without it the role is invisible to MCP), then `python3 tools/fleet_skills.py`
- [ ] `docs/roles/catalog/<schema>.md` — following `docs/roles/TEMPLATE.md`
- [ ] `docs/index.md` — one row in its family's table
- [ ] Checksum verified (`sha256sum <installer>`)
- [ ] `searchName` matches actual Windows registry `DisplayName`
- [ ] per-user role: `usr.uninstall_key` read from HKCU after a manual install, `setup_file` matches a `files` entry with sha256, tested with a copy of `tests/usr_zed.yaml`
