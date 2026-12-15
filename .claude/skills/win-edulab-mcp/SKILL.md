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
`logoff`, `lock`) or when variables matter; `run_playbook` has no preview: confirm first.
Default inventory `school`; `l` defaults to `win_managed` (`all` also reaches the DC and
has to be asked for). Over a whole lab set `forks` to the number of hosts (default 5).

## Long runs: keep the chat free

Anything longer than a few seconds runs with `background=true` and is awaited from
outside the turn:

```
1. run_tasks(..., background=true)          → run id and log path
2. Bash, run_in_background:
     until [ -f logs/<run>.log.done ]; do sleep 10; done
3. the harness re-invokes on exit           → read the log, report
```

The sentinel holds the exit code and is written after the log is flushed. Never wait on
`pgrep -f` (it matches the watcher), never `wait_run` straight after the start (it blocks
the chat): only when the next action needs the result. The run is supervised by a
detached process: it survives a server restart or the end of the session. While it runs,
`<log>.pid` names that process; a run whose process died reads as ended (exit -1,
`runner gone`). A playbook outside `playbooks/` (`tests/`, `local/`): `ansible-playbook
… > logs/<stamp>-<name>.log 2>&1; touch logs/<stamp>-<name>.log.done`, same watcher.
Refused calls (unknown inventory or playbook, a path with `..`) come back `isError`.

How long: a restart takes 4-5 minutes on a Windows VM (the role waits for servicing to be
idle), `sfc` 2-4, a chain of `lock` actions 5-10, `tests/lock.yaml` about 40. A foreground
Bash is cut at 10 minutes and takes the run with it: chains go in the background.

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

`maintenance` runs wol, lock (logs users off), restart-if-pending, chkdsk, wim-scan, sfc,
optimize, then always unlock and restart; no Windows Update (`wu-run`).

```json
{ "t": ["wu-run-optional-upgrades", "wu-run"], "l": "win_managed", "preview": true }
```

A feature update offered as optional is listed by `wu-scan` under "Optional", and
`wu-run-upgrades` does not find it; the `wu-run` after it brings the new release's
cumulative.
