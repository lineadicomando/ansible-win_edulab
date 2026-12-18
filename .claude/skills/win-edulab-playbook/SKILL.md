---
name: win-edulab-playbook
description: Use when writing or reviewing playbooks for this project — covers file naming, gather_facts, target_hosts pattern, role-based style, playbooks vs tests directory distinction
---

# Playbooks — win-edulab

Where: `playbooks/` reusable and generalised (public catalogue, run by cockpit-fleet);
`tests/` test sequences on the test VMs (`tests/README.md`); `local/` one-off or
site-specific (`CLAUDE.md` §6). Catalogue, `wf_*` variables, workflows:
`docs/playbooks.md` (list every new playbook there).

## Step playbook

Every playbook of `playbooks/` except `maintenance`, `wf_report`, `uup_wim_build`,
`win_iso_build` is one workflow step importing `playbooks/tasks/wf_step.yaml`:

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
(`wf_connect_timeout`, 30 s), a rescue that records failing hosts, `set_stats` of
`wf_hosts`/`wf_unreachable`/`wf_failed`, then fails those hosts unless `wf_tolerant`.
Optional inputs: `wf_wake` (Wake-on-LAN first), `wf_step_mark`/`wf_step_unmark` (host
list passed on as `wf_locked`, `wf_wu_resumed`; `wf_step_mark_failed` marks the failed
hosts too), `wf_step_publish` (+`wf_step_publish_keys`; per-host fact
passed on as `wf_wu_report`), `wf_step_cleanup` (tasks file in `playbooks/tasks/`
run after the tasks also when they fail: `maint_wim_repair.yaml` removes its image), `wf_step_report_only` (a failing host is
reported, passed on, not failed: `maint_wim_scan` after updates),
`wf_off_is_done` (a silent host has done the step:
`shutdown.yaml`).

Rules:
- `gather_facts: false`; `hosts` with the pattern above (`wf_hosts` from the previous
  step, else `-e target_hosts`, else the default group; `-l` narrows).
- No inline task logic: the work is win_workman task strings.
- Names of plays, blocks, tasks are plain text, no templates (`wf_failed` carries them;
  CI: `tools/check_task_names.py playbooks tests`).
- A task string built from a survey answer is checked first by an `assert`
  (`run_once: true`) against the values the role accepts.
- Surveys have no lists (text, number, choice, yes/no): take a comma-separated string
  and split it, or leave the list to the inventory.
- Variables passed on start with `wf_`: they win over the next step's survey.
- Never `wol` through the dispatcher (it sets the remote tmp ACL first, host must be
  awake): `wf_wake: true`.

## win_wm.yaml (dispatcher)

Runs the task strings in `todo` (old name `t`; `todo` wins) on `win_managed` or
`target_hosts`; a `wol` anywhere becomes `wf_wake`; a list of only shutdown tasks counts
silent hosts as done.

```bash
ansible-playbook playbooks/win_wm.yaml -l students -e "todo=chrome,vscode"
```

Via MCP use `run_tasks` (skill **win-edulab-mcp**).

## tests/

Chain plays with `import_playbook`:

```yaml
- name: Revert to baseline
  ansible.builtin.import_playbook: virsh.yaml
  vars: { vm: teacher, cmd: snapshot-revert, snapshot: baseline }
- name: Wake host
  ansible.builtin.import_playbook: ../playbooks/wol.yaml
  vars: { target_hosts: teacher }
- name: Test packages
  hosts: teacher
  gather_facts: false
  roles:
    - role: lineadicomando.win_workman.dispatcher
      vars:
        win_workman_tasks: [openssh-harden, "<role>"]
```

`wf_tolerant` belongs in the cockpit-fleet workflow's extra variables, not on its
templates.
