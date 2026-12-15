---
name: win-workman-pkg-utils
description: Use when working with pkg_utils task includes — where its reference is, how to call it from custom role actions, traps of the uninstall path, and the file map of the per-user install (usr)
---

# pkg_utils

Shared role of the collection: package workflow and the `tasks_from` toolbox. Schema
roles hold no install logic, and a new task file calls the toolbox before writing
PowerShell. The reference is one page, `docs/roles/core/pkg_utils.md` in
`ansible_collections/lineadicomando/win_workman/`; read the part you need:

```bash
P=ansible_collections/lineadicomando/win_workman/docs/roles/core/pkg_utils.md
sed -n '/^## Toolbox/,/^## Variables/p' $P          # every tasks_from: inputs → outputs
sed -n '/^## Package schema/,/^### Programs/p' $P   # schema fields
sed -n '/^## Per-user/,$p' $P                       # usr: design and variables
grep -n '^##' $P                                    # the rest
```

## Calling it

```yaml
- name: List the user sessions
  ansible.builtin.include_role:
    name: lineadicomando.win_workman.pkg_utils
    tasks_from: user_sessions          # inputs go in vars: of this include
```

`vars:` of an `include_role` outlive it in the play: guard on `win_workman_task.act`,
not on `win_workman_action`, after a dependency was included (**win-workman-new-role**).

## PowerShell traps, all silent

- `win_powershell` flattens nested results into type names at the default depth: `depth: 5`,
  or a flat structure.
- `ConvertFrom-Json` does not unroll arrays: right with one element, wrong with two.
  Iterate with `foreach ($x in (ConvertFrom-Json -InputObject $Json))`.
- `Start-Process -Wait` waits for every descendant and hangs on a stray helper: `-PassThru`
  + `WaitForExit(ms)` waits for the process alone (`start_process` with
  `win_workman_exec_wait_tree: false`). NSIS uninstallers depend on the tree wait.
- `win_regedit` with `data: []` does not empty a multistring: use `Set-ItemProperty`.
- `& native.exe 2>&1` under `$ErrorActionPreference = 'Stop'`: one stderr line becomes a
  terminating error. Run it under `'Continue'` and judge `$LASTEXITCODE`.
- `Start-Process -NoNewWindow -PassThru`: `ExitCode` is `$null` unless `$p.Handle` was
  read first.
- An offline `NTUSER.DAT`: paste `files/hive.ps1` and use `Mount-`/`Dismount-WinWorkmanHive`
  (a hive left loaded gives its user a temporary profile).
- `Stop-Process` returns before the process is gone: the `kill` include waits for it.

## Uninstall: what decides what

`pkg_act_off` detects, uninstalls (`win_package`, or the helper with
`uninstall_via_helper`), detects again, then each step reads the detect before it:
`cleanup_registry_key` → detect again if it removed something → `cleanup_paths` (only
when no longer detected) → leftovers (`unins*` only). Keep the order.

NSIS needs `uninstall_via_helper: true`: `Uninstall.exe` relaunches itself from `%TEMP%`
and `win_package` returns while it is still running.

## Per-user install (`usr`): file map

In `roles/pkg_utils/`:

| File | Does |
|---|---|
| `tasks/pkg_act_usr.yaml` | parse verb and targets, validate, build `win_workman_usr_policy_base`, include `pkg_usr_<verb>` |
| `tasks/pkg_usr_stage.yaml` | tree and ACL, agent, scheduled task |
| `tasks/pkg_usr_policy.yaml` | merge targets into `policies\<schema>.json`; names → SID and kind |
| `tasks/pkg_usr_{on,off,info,apply,purge}.yaml` | the verbs |
| `files/usr_agent.ps1` | runs as the user: install, upgrade, uninstall, receipt |

Results: `win_workman_usr_policy_result`, `win_workman_usr_info`,
`win_workman_usr_apply_result`, `win_workman_usr_purge_result` (all `.result`).
