---
name: win-edulab-mcp
description: Use when operating the win-edulab and win-workman MCP servers — run_tasks, run_playbook, run_powershell, get_inventory, get_role_info, long runs in the background, multi-role operations
---

# win-edulab MCP — operating guide

Parameters are in the tool schemas; setup, logs and troubleshooting in `docs/mcp.md`.

| Tool (server) | Use |
|---|---|
| `get_inventory` (win-edulab) | hosts, groups, addresses, before any operation |
| `get_role_info` (win-workman) | a role's actions, variables, notes; `install_scopes`, `usr_actions` for per-user ones. Skip it for a plain package (`vlc`) |
| `run_tasks` (win-workman) | anything a role does |
| `run_playbook` (win-edulab) | playbooks of `playbooks/`; `local/` ones: `ansible-playbook local/<name>.yaml` |
| `run_powershell` (win-edulab) | one-off diagnosis or fix with no role behind it |
| `run_status`, `wait_run` (both) | read a background run / block until it ends |

`preview=true` (`run_tasks` only) before destructive operations (`-off`, `shutdown`,
`restart`, `logoff`, `lock`, `wim-repair`) or when variables matter; `run_playbook` and
`run_powershell` have none: describe the call and confirm first.
Default inventory `school`. `l`: `run_tasks` defaults to `win_managed` (`all` also
reaches the DC and has to be asked for); `run_playbook` passes `all` and leaves the
target to the playbook's `target_hosts`; `run_powershell` has none. Over a whole lab set
`forks` to the number of hosts (default 5).

## Long runs: keep the chat free

The pattern is `CLAUDE.md` §3 (`background=true`, then a backgrounded Bash on
`logs/<run>.log.done`; never `pgrep -f`, never `wait_run` right after the start). The
sentinel holds the exit code, written after the log is flushed. The run survives a
server restart or the end of the session; a run whose runner died reads as ended (exit
-1, `runner gone`): `docs/mcp.md`. Refused calls (unknown inventory or playbook, a path
with `..`) come back `isError`.

How long: a restart takes 4-5 minutes on a Windows VM (the role waits for servicing to be
idle), `sfc` 2-4, a chain of `lock` actions 5-10, `tests/lock.yaml` about 40, `wu-run`
from `baseline` 50-60 (two restarts). A foreground Bash is cut at 10 minutes and takes
the run with it: chains go in the background; a backgrounded watcher needs `timeout`
past 30 minutes.

A `run_powershell` loop in the background (a watcher on the host) keeps running on the
host when its local process is killed: stop it there too (`Stop-Process` on its
`powershell.exe`). From a network logon the WUA COM objects (`Microsoft.Update.*`) are
denied: use a SYSTEM scheduled task, or read the System events of
`Microsoft-Windows-WindowsUpdateClient` (43 install started, 44 download started, 19/20
installed/failed).

## Variables and secrets

Prefer the task string (`zed-usr-on-student-alice`); other role variables go in
`extra_vars` (`e` in `run_playbook`). Secrets only in `sensitive_vars`, or
`sensitive_parameters` of `run_powershell`:

```json
{ "t": ["autologon-on"], "l": "students",
  "extra_vars": { "win_workman_autologon_user": "studente" },
  "sensitive_vars": { "win_workman_autologon_password": "..." } }
```

## run_powershell

- Windows PowerShell 5.1: no ternary, no `ConvertFrom-Json -AsHashtable`, no `Get-Error`.
- Return objects, or set `$Ansible.Result`; project with `Select-Object` (4 KB per host,
  24 KB in all). Nested results: raise `depth` a little (default 3).
- Values in `parameters` with a `param()` block, never built into the text.
- `read_only=false` for a script that changes the host, or the run reports a lie.
- `l` is required; more than 3 hosts needs `confirm=true`; Windows only.
- A script written twice is a missing role: **win-workman-new-role**.

## Playbooks

Catalogue: `docs/playbooks.md`. Through MCP `run_tasks` is the shorter way to the same
task; the step playbooks matter for the gate (hosts that do not answer are set aside) or
a checked answer (`wu_profile`, `wu_pause_for`). `target_hosts` goes in `e`:
`{ "playbook": "veyon", "e": { "target_hosts": "teacher" } }`.

`maintenance` runs wol (hosts with `ansible_mac`), restart-settle, lock (logs users
off), chkdsk, wim-scan, sfc, optimize, then always lock-off and restart; no `wu-run`.

```json
{ "t": ["wu-run-optional-upgrades", "wu-run"], "l": "win_managed", "preview": true }
```

A feature update offered as optional is listed by `wu-scan` under "Optional", and
`wu-run-upgrades` does not find it; the `wu-run` after it brings the new release's
cumulative.
