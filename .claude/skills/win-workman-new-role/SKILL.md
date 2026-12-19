---
name: win-workman-new-role
description: Adding a role to the win_workman collection — layout, tasks/main.yaml dispatch, custom actions, hooks, dependency guards, meta/main.yaml, meta/mcp.yaml, role page, fleet_skills.py
---

# Adding a role to win_workman

Mirror a role of the same family; short checklist: the collection's
`docs/architecture.md#adding-a-role`. A **schema role** defines its schema in
`vars/main.yaml` (**win-workman-schema**) and delegates everything to `pkg_utils`; it
holds no install logic. Head `vars/main.yaml` with a comment naming homepage and
download page.

```
roles/<schema>/
├── defaults/main.yaml     # user-overridable vars only; omit if none
├── tasks/main.yaml        # dispatch to pkg_workflow and act_<action>.yaml
├── tasks/act_<action>.yaml, before_/after_install.yaml, before_/after_uninstall.yaml
├── vars/main.yaml         # schema + computed vars
└── meta/main.yaml, meta/mcp.yaml
```

A per-user installer run elevated over SSH lands in the Ansible user's
`AppData\Local\Programs` with an HKCU uninstall key (Inno `PrivilegesRequired=lowest`,
many Electron apps): it needs `usr`, and a `notes` line in `meta/mcp.yaml` saying so.

Task names: plain text, except the expressions of `tools/task_names_allowed.txt` (never
a host value, never in a block name).

## tasks/main.yaml

Custom actions first, then `pkg_workflow` for the rest (`vlc` is a short example):

```yaml
---
- name: Dispatch action history
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.<schema>
    tasks_from: act_history
  when: win_workman_action == "history"

- name: Dispatch to package workflow
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: pkg_workflow
  vars:
    win_workman_schema: "{{ win_workman_<schema>_schema }}"
    win_workman_schema_hooks:       # only with hook files; here, never in defaults/
      after_install: true           # tasks/after_install.yaml
      after_uninstall: true
  when: win_workman_action not in ["history"]
```

Hooks in `vars:` of the `pkg_workflow` call stay scoped to this role, not to dependencies
included before it. In a hook guard on `win_workman_install_result.changed`,
`win_workman_uninstall_result.changed` or `win_workman_uninstall_via_helper_result.changed`
(each `| default(false) | bool`); e.g. `tasks_from: restart` after an install.

### Dependency on another schema role

No helper: include it, before `pkg_workflow`:

```yaml
# win_workman_dep: lineadicomando.win_workman.<dep_schema>
- name: Install dependency <dep_schema>
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.<dep_schema>
  vars:
    win_workman_action: "on"
  when:
    - (win_workman_task.act | default('on', true)) == 'on'
    - "'nodep' not in (win_workman_task_argv | default([]))"
```

- Guard on **`win_workman_task.act`**, not `win_workman_action`: include vars persist in
  the play, so after this include every later task sees `on` and `<schema>-info` would
  install the dependency. The dispatcher reassigns `win_workman_task` per task.
- **`default('on', true)`**: a bare `winfsp` parses with `act` `""`, which a plain
  `default` keeps.
- The `# win_workman_dep:` comment is for readers and `grep -rn win_workman_dep roles/`;
  `nodep` lets `<schema>-on-nodep` skip the dependency.

Hooks stay right across a dependency: they resolve from `win_workman_schema.role`, not a
play fact. `gcpw`: dependency on `chrome` plus both `after_*` hooks.

## meta/main.yaml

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
allow_duplicates: false        # catalog roles; management roles: true
```

## meta/mcp.yaml

Every role has one (format: the collection's `docs/mcp.md`, *Role manifest*). Without it
the role is still listed but `get_role_info` and the cockpit-fleet skill show no custom
actions, variables or notes. Quote a text containing `: `. Standard package actions are
derived, not listed.

```yaml
---
display_name: <Display Name>
custom_actions:
  - name: <action>
    description: <what it does; the argument it requires (<schema>-history-off)>
defaults:
  - var: win_workman_<schema>_<option>
    type: bool          # bool | str | int | list | dict
    default: false
    description: <what it controls>
notes: >
  Traps, argument tokens, when to prefer a playbook.
```

Then `python3 tools/fleet_skills.py` in the collection (CI runs `--check`); a role of
updates, servicing or repair goes into its `MAINTENANCE` set and the list in
`.fleet/skills/win-workman/SKILL.md` (file `roles-maintenance.md`).

## Docs and checks

- `docs/roles/catalog/<schema>.md` from `docs/roles/TEMPLATE.md` (core and management
  roles: `docs/roles/{core,management}/`): role-specific actions, `defaults/` variables,
  what the code does not show; no installer name or version. One row in `docs/index.md`.
- `ansible-lint --profile production` on what you touched; `python3 tools/check_task_names.py roles playbooks`.
- `searchName` matches the real `DisplayName`; checksum verified.
- Per-user role: `usr.uninstall_key` read from HKCU after a manual install, `setup_file`
  matching a `files` entry with sha256, tested with a copy of `tests/usr_zed.yaml`.
- A new role or action is a `minor` release (**win-workman-pkg-update**, step 7), with an
  *Upgrade notes* entry in `CHANGELOG.md` only if users must act.
