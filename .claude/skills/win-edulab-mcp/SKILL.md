---
name: win-edulab-mcp
description: Use when operating the win-edulab and win-workman MCP servers — run_tasks, run_playbook, run_powershell, get_inventory, get_role_info, long runs in the background, multi-role operations
---

# win-edulab MCP — operating guide

Parameters: the tool schemas. Defaults, preflight, logs, troubleshooting: `docs/mcp.md`.

| Tool (server) | Use |
|---|---|
| `get_inventory` (win-edulab) | hosts, groups, addresses, before any operation |
| `get_role_info` (win-workman) | a role's actions, variables, notes, per-user syntax; skip for a plain package (`vlc`) |
| `run_tasks` (win-workman) | anything a role does; no preflight (`CLAUDE.md` §4) |
| `run_playbook` (win-edulab) | `playbooks/` only; `local/`: `ansible-playbook local/<name>.yaml` |
| `run_powershell` (win-edulab) | one-off diagnosis or fix with no role behind it |
| `run_status`, `wait_run` (both) | read a background run / block until it ends |

- Confirm first for destructive or mass runs (`-off`, `shutdown`, `restart`, `logoff`,
  `lock`, `wim-repair`, a group): `run_tasks` has `preview=true`; for the others describe
  the call.
- `l`: `run_tasks` defaults to `win_managed` (`all` also reaches the DC: only on
  request); `run_playbook` defaults to `all` = the playbook's `target_hosts`;
  `run_powershell` has no default.
- Over a whole lab set `forks` to the number of hosts (default 5).

## Long runs

Pattern: `CLAUDE.md` §3. The sentinel `logs/<run>.log.done` holds the exit code; runs
survive a server restart; a dead runner reads as exit -1 `runner gone`. `run_powershell`
`timeout` (300) does not apply with `background=true`.

Durations on a Windows VM: restart 4-5 min (waits for idle servicing), `sfc` 2-4, a
chain of `lock` actions 5-10, `tests/lock.yaml` ~40, `wu-run` from `baseline` 50-60 (two
restarts). A foreground Bash dies at 10 min with its run: chains go in the background; a
watcher past 30 min needs `timeout`.

A backgrounded `run_powershell` loop keeps running on the host when its local process is
killed: `Stop-Process` its `powershell.exe` there too.

## Variables and secrets

Prefer the task string (`zed-usr-on-student-alice`); other role variables in
`extra_vars` (`e` for `run_playbook`). Secrets only in `sensitive_vars` /
`sensitive_parameters`:

```json
{ "t": ["autologon-on"], "l": "students",
  "extra_vars": { "win_workman_autologon_user": "studente" },
  "sensitive_vars": { "win_workman_autologon_password": "..." } }
```

## run_powershell

- Windows PowerShell 5.1: no ternary, `ConvertFrom-Json -AsHashtable`, `Get-Error`.
- Return objects or set `$Ansible.Result`; project with `Select-Object` (cut at 4000
  chars per host, 24000 total); nested results: raise `depth` a little.
- Values via `parameters` + `param()`, never built into the text (the script is logged).
- `read_only=false` for a script that changes the host.
- More than 3 hosts needs `confirm=true`; Windows hosts only.
- WUA COM objects (`Microsoft.Update.*`) are denied from a network logon: use a SYSTEM
  scheduled task, or the System events of `Microsoft-Windows-WindowsUpdateClient`
  (43 install started, 44 download started, 19/20 installed/failed).
- A script written twice is a missing role: **win-workman-new-role**.

## Playbooks

Catalogue and `maintenance` contents: `docs/playbooks.md`. Via MCP `run_tasks` is the
shorter way to the same task; use the step playbooks for the reachability gate or a
checked survey answer (`wu_profile`, `wu_pause_for`). `target_hosts` goes in `e`:
`{ "playbook": "veyon", "e": { "target_hosts": "teacher" } }`.

A feature update offered as optional is listed by `wu-scan` under "Optional" and missed
by `wu-run-upgrades`: `["wu-run-optional-upgrades", "wu-run"]` (the `wu-run` brings the
new release's cumulative).
