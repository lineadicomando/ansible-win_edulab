---
name: win-workman-pkg-utils
description: pkg_utils of win_workman — tasks_from toolbox reference, calling it from a role, silent PowerShell traps, uninstall order, per-user (usr) file map
---

# pkg_utils

Shared role: package workflow and the `tasks_from` toolbox. Schema roles hold no install
logic; a new task file calls the toolbox before writing PowerShell. Reference: one page,
read only the part you need:

```bash
P=ansible_collections/lineadicomando/win_workman/docs/roles/core/pkg_utils.md
sed -n '/^## Toolbox/,/^## Variables/p' $P          # every tasks_from: inputs → outputs
sed -n '/^## Variables/,/^## Remote/p' $P           # global variables
sed -n '/^## Per-user/,$p' $P                       # usr: design and variables
grep -n '^##' $P                                    # the rest (schema: skill win-workman-schema)
```

```yaml
- name: List the user sessions
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: user_sessions          # inputs go in vars: of this include
```

`vars:` of an `include_role` outlive it in the play: after a dependency was included,
guard on `win_workman_task.act`, not `win_workman_action` (**win-workman-new-role**).

## PowerShell traps, all silent

- `win_powershell` flattens nested results into type names at the default depth:
  `depth: 5`, or a flat structure.
- `ConvertFrom-Json` does not unroll arrays (right with one element, wrong with two):
  `foreach ($x in (ConvertFrom-Json -InputObject $Json))`.
- `Start-Process -Wait` waits for every descendant and hangs on a stray helper:
  `-PassThru` + `WaitForExit(ms)` waits for the process alone (`start_process` with
  `win_workman_exec_wait_tree: false`). NSIS uninstallers depend on the tree wait.
- `win_regedit` with `data: []` does not empty a multistring: `Set-ItemProperty`.
- `& native.exe 2>&1` under `$ErrorActionPreference = 'Stop'`: one stderr line is a
  terminating error. Run it under `'Continue'` and judge `$LASTEXITCODE`.
- `Start-Process -NoNewWindow -PassThru`: `ExitCode` is `$null` unless `$p.Handle` was
  read first.
- An offline `NTUSER.DAT`: paste `files/hive.ps1`, use `Mount-`/`Dismount-WinWorkmanHive`
  (a hive left loaded gives its user a temporary profile).
- `Stop-Process` returns before the process is gone: the `kill` include waits for it.

## Uninstall: what decides what

`pkg_act_off` detects, uninstalls (`win_package`, or the helper with
`uninstall_via_helper`), detects again, then each step reads the detect before it:
`cleanup_registry_key` → detect again if it removed something → `cleanup_paths` (only
when no longer detected) → leftovers (`unins*` only). Keep the order. NSIS needs
`uninstall_via_helper: true` (**win-workman-schema**, *Mistakes*).

## Per-user install (`usr`): file map (`roles/pkg_utils/`)

| File | Does |
|---|---|
| `tasks/pkg_act_usr.yaml` | parse verb and targets, validate, build `win_workman_usr_policy_base`, include `pkg_usr_<verb>` |
| `tasks/pkg_usr_stage.yaml` | tree and ACL, agent, scheduled task |
| `tasks/pkg_usr_policy.yaml` | merge targets into `policies\<schema>.json`; names → SID and kind |
| `tasks/pkg_usr_{on,off,info,apply,purge}.yaml` | the verbs |
| `files/usr_agent.ps1` | runs as the user: install, upgrade, uninstall, receipt |

Results: `win_workman_usr_policy_result`, `win_workman_usr_info`,
`win_workman_usr_apply_result`, `win_workman_usr_purge_result` (all `.result`).
