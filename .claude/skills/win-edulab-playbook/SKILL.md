---
name: win-edulab-playbook
description: Writing or reviewing playbooks of this project — step playbook pattern (wf_step.yaml, wf_* inputs), target_hosts, surveys, task names, win_wm.yaml, tests/ chains
---

# Playbooks — win-edulab

`playbooks/` reusable (public catalogue, run by cockpit-fleet; list every new one in
`docs/playbooks.md`, which also documents `wf_*` and the workflows); `tests/` test
sequences (`tests/README.md`); `local/` one-off (`CLAUDE.md` §6).

## Step playbook

Every playbook of `playbooks/` except `maintenance`, `wf_report`, `uup_wim_build`,
`win_iso_build` is one workflow step importing `playbooks/tasks/wf_step.yaml`, the last
thing in its play:

```yaml
---
# <What it does, in a sentence or two.>
#
# Workflow: <where it goes in a workflow, links that matter>
# Survey: <var> (<type>, <default>) <meaning>
# Passes on: wf_hosts, wf_unreachable, wf_failed (see tasks/wf_step.yaml)
- name: <Human-readable description>
  hosts: "{{ wf_hosts | default(target_hosts | default('win_managed' if 'win_managed' in groups else 'lab_win')) }}"
  gather_facts: false
  tasks:
    - name: <Action>
      ansible.builtin.import_tasks: tasks/wf_step.yaml
      vars:
        wf_step: <name used in wf_failed>
        wf_step_tasks:
          - "<task>"
```

`wf_step.yaml` (its header documents every input): reachability gate
(`wf_connect_timeout`, 30 s), a rescue recording failing hosts, `set_stats` of
`wf_hosts`/`wf_unreachable`/`wf_failed`, then fails those hosts unless `wf_tolerant`.
Optional: `wf_wake` (Wake-on-LAN before the gate), `wf_step_mark`/`wf_step_unmark` (host
list passed on: `wf_locked`, `wf_wu_resumed`; `wf_step_mark_failed` adds the failed
hosts), `wf_step_publish` (+`wf_step_publish_keys`: a per-host fact passed on, e.g.
`wf_wu_report`, `wf_optimize`, `wf_sysinfo`), `wf_step_cleanup` (file in
`playbooks/tasks/` run after the tasks even when they fail:
`maint_wim_repair.yaml` → `wim_repair_cleanup.yaml`), `wf_step_report_only` (a failing
host is reported and passed on, not failed: `maint_wim_scan`), `wf_off_is_done` (a
silent host has done the step: `shutdown.yaml`).

Rules:
- `gather_facts: false`; `hosts` as above (`wf_hosts` from the previous step, else
  `-e target_hosts`, else the default group; `-l` narrows).
- No inline task logic: the work is win_workman task strings.
- Names of plays, blocks, tasks are plain text (`wf_failed` carries them; CI:
  `tools/check_task_names.py playbooks tests`).
- A task string built from a survey answer is checked first by an `assert`
  (`run_once: true`) against the values the role accepts.
- Surveys have no lists (text, number, choice, yes/no): take a comma-separated string
  and split it, or leave the list to the inventory.
- Variables passed on start with `wf_`: they win over the next step's survey.
- Wake with `wf_wake: true`, not a `wol` in `wf_step_tasks`: the gate runs before the
  tasks and would set a sleeping host aside.
- `wf_tolerant` belongs in the cockpit-fleet workflow's extra variables (ending with
  `wf_report.yaml`), not on its templates.

## win_wm.yaml (dispatcher)

Runs the task strings in `todo` (old name `t`; `todo` wins) on `win_managed` or
`target_hosts`; a `wol` anywhere becomes `wf_wake`; a list of only shutdown tasks counts
silent hosts as done. `ansible-playbook playbooks/win_wm.yaml -l students -e
"todo=chrome,vscode"`; via MCP `run_tasks`.

## tests/

Chain plays with `import_playbook` (example: **win-workman-pkg-test**, *A test
playbook*): `virsh.yaml` revert, `../playbooks/wol.yaml` with `target_hosts`, then the
dispatcher with `openssh-harden` first.
