# MCP servers

Two stdio MCP servers expose the project to Claude Code:

| Server | Source | Tools |
|---|---|---|
| **win-edulab** | `mcp/` (this repo) | `get_inventory`, `run_playbook`, `run_powershell`, `run_status`, `wait_run` |
| **win-workman** | `mcp/` of the win_workman collection | `run_tasks`, `get_role_info`, `run_status`, `wait_run` |

The Samba DC of the test VMs comes from cockpit-samba-dc (`tests/requirements.yaml`),
which ships its own servers `samba-dc` and `addcctl` (see its README). How the agent
uses the tools: skill `win-edulab-mcp`. Design notes: [archive/mcp-design.md](archive/mcp-design.md).

```
mcp/server.py          tools of win-edulab
├── ansible_runner.py  builds/validates ansible-playbook commands (playbook name, forks, sensitive vars)
├── adhoc.py           ad-hoc win_powershell command, host count, folded results
├── preflight.py       inventory, vault and SSH key checks before a run
├── runlog.py          per-run logs under logs/ (byte-identical copy in the collection)
└── inventory.py       parses hosts.yaml, lists and validates inventory names
```

## Installation

Dependencies `mcp`, `pyyaml`, `jsonschema` (`mcp/pyproject.toml`, `mcp/requirements.txt`;
Python >= 3.11), in the interpreter `.mcp.json` names:

```bash
python3 -m venv mcp/.venv && mcp/.venv/bin/pip install -e mcp/   # or: pip install --user mcp pyyaml jsonschema
cp .mcp.json.example .mcp.json                                    # gitignored: machine paths
```

`.mcp.json.example`: `win-edulab` runs `python3 ./mcp/server.py` (relative paths work
because Claude Code starts it from the project root; with a venv put its
`mcp/.venv/bin/python3` in `command`, absolute). `win-workman` runs the collection's
`mcp/server.py` (a separate checkout or `ansible_collections/lineadicomando/win_workman/mcp/server.py`)
and needs `env.ANSIBLE_PROJECT_ROOT` = this project, or it fails at the first run.
`.claude/settings.json` (tracked) sets `"enableAllProjectMcpServers": true`. Restart the
session after changing `.mcp.json`, the dependencies or the servers' code: a running
server keeps the code it started with (`/mcp reconnect` is not available in every
session; until then, call the new code from a script, e.g. `local/probe/`).

## Tools

Defaults: `inventory` = `school`; `forks` omitted = Ansible's value (5; `ansible.cfg`
sets none), 1..100. Every tool refuses arguments its schema does not declare. Refusals and
errors come back `isError` with text starting `Error:`; a run that failed on a host is
a result, not an error.

### `get_inventory` (win-edulab)

`inventory`. Hosts with their `hosts.yaml` variables (`ansible_host`, `ansible_mac`,
`libvirt_domain`) and groups with their resolved members. No preflight. An inventory is
a directory of `inventories/` holding `hosts.yaml`; only `school` is tracked.

### `run_tasks` (win-workman)

Runs `ansible-playbook lineadicomando.win_workman.win_workman -i … [-l l] -e '{"todo": "<t joined by ,>"}'`.

| Parameter | Default | Notes |
|---|---|---|
| `t` | required | task strings `<role>[-<action>]`, run in sequence |
| `l` | `win_managed` | `lab_win` if the inventory has only that; `all` also reaches the DC |
| `inventory`, `forks` | | only the inventory name is checked, no vault/SSH preflight |
| `extra_vars` | | role variables; `t`, `todo`, `todo_list`, `win_workman_tasks`, `_*` and `ansible_*` refused |
| `sensitive_vars` | | secrets, same rules as `extra_vars`: see [Secrets](#secrets) |
| `preview` | `false` | return the command (secrets masked), run nothing |
| `background` | `false` | return a run id |

Roles and actions (`get_role_info`, or the collection's `docs/architecture.md`) are read
from the checkout `.mcp.json` names; runs use `./ansible_collections/`: keep them the same.

### `get_role_info` (win-workman)

`role` (required): display name, common actions (`handled_by`, `default: true` on the
default one), custom actions, `install_scopes`, `usr_actions`, variables (`defaults`) and
notes, from the role's `meta/mcp.yaml`.

### `run_playbook` (win-edulab)

| Parameter | Default | Notes |
|---|---|---|
| `playbook` | required | file name in `playbooks/` without `.yaml`; a path or unknown name is refused with the list |
| `l` | `all` | `all` adds no `-l`: the playbook's `hosts` decides (`target_hosts`, default `win_managed`, or the lab or role group of `lab_cad`, `lab_coding`, `seb_classroom`) |
| `e` | `{}` | extra vars, e.g. `{"target_hosts": "students"}` |
| `sensitive_vars`, `inventory`, `forks`, `background` | | as above; preflight runs |

Catalogue: [playbooks.md](playbooks.md). `local/` playbooks: `ansible-playbook local/<name>.yaml`.

### `run_powershell` (win-edulab)

`ansible <l> -m ansible.windows.win_powershell` with the inventory's addresses, vault
credentials and SSH arguments.

| Parameter | Default | Notes |
|---|---|---|
| `script` | required | logged verbatim |
| `l` | required | host, group or comma-separated pattern; matching no host is refused |
| `parameters` | `{}` | typed values for the script's `param()` block |
| `sensitive_parameters` | `[]` | `{name, value}` → SecureString, `{name, username, password}` → PSCredential |
| `read_only` | `true` | appends `$Ansible.Changed = $false`; `false` for a script that changes the host |
| `depth` | `3` | serialisation depth |
| `error_action` | `stop` | `stop`, `continue`, `silently_continue` |
| `chdir` | | location set first |
| `confirm` | `false` | required above 3 hosts (count ignores `!`/`&` exclusions, so errs high) |
| `inventory`, `forks` | | preflight runs |
| `timeout` | `300` | seconds, then killed; with `background=true` only when set (unbounded otherwise). Kills ansible on the controller, not what the script started on the host |
| `background` | `false` | raw output instead of the folded summary |

Windows PowerShell 5.1 (no ternary, `ConvertFrom-Json -AsHashtable`, `Get-Error`).
Results come back as objects (`$Ansible.Result`, `$Ansible.Changed`, error records with
exception details); hosts with identical results are folded into one entry; output is
cut at 4000 characters per host and 24000 in total.

### `run_status` / `wait_run` (both servers)

| Parameter | Default | Notes |
|---|---|---|
| `run` | `latest` | log name, with or without `.log` |
| `since_line` | `0` | resume from the `since_line` the previous call reported |
| `max_lines` | `200` | |
| `timeout` | `900` | `wait_run` only, clamped to 5..3600; bounds the wait, not the run |

`run_status` reads without waiting; `wait_run` blocks until the end marker (sending
progress notifications), else returns still `running` with the line to resume from.

Size of a result: `run_tasks`, `run_playbook`, `run_status` and `wait_run` carry at most
40000 characters of output and 4000 of one line. The first two leave out the middle and
say so; the others stop before `max_lines` and give the `since_line` to go on from. The
log is always complete.

### Preflight (`mcp/preflight.py`, `run_playbook` and `run_powershell`)

Refuses the run, listing every problem, when:
- the inventory name is invalid or has no `hosts.yaml` (`Inventory 'x' not found. Available: …`);
- a `vault.yaml.example` has no `vault.yaml` beside it;
- some `*.yaml` is vault-encrypted and `ansible.cfg`'s `vault_password_file` is unset or missing;
- an SSH key in `group_vars/*/vars.yaml` (`ansible_ssh_private_key_file`, `-i` in
  `ansible_ssh_common_args`; plain `{{ var }}` of the same file resolved, other templates
  skipped) does not exist.

## Run logs

Every run (foreground or background, any server) streams to `logs/` (gitignored,
`0700`, logs `0600`; `ANSIBLE_MCP_LOG_DIR` moves it, set the same for both servers).

| File | Content |
|---|---|
| `<YYYYmmdd-HHMMSS>-<label>.log` | line 1 the command (secrets masked), last `--- exit code N [note] ---`; a second run in the same second gets `.2.log` |
| `<log>.pid` | pid and start time of the runner while the run goes (a background run's supervisor, else the server) |
| `<log>.done` | `<exit code> [note]` (e.g. `-1 (timed out after 300s)`), written after the log is flushed |
| `latest.log` | symlink to the newest run, repointed at start |

Labels: `<playbook>-<l>`, `win_wm-<tasks joined by _>-<l>`, `ps-<l>` (non `[A-Za-z0-9._-]`
→ `_`, max 60 chars). Only the newest 50 logs are kept. Tool results end with `[log] <path>`;
background starts also give `[done] <path>`.

- A background run is detached (`runlog.py --supervise` in its own session): it survives
  a server restart or the end of the session. A log with no end marker whose runner is
  gone reads as ended, exit `-1`, `runner gone`.
- Only `run_powershell` has a timeout; in the background only when the call sets it. The
  log ends `exit code -9 (timed out after <n>s)`; the script's PowerShell and its children
  go on running on the host until they end (seen with an external program, 2026-12-19):
  stop them there if they must not finish.
- Follow by hand: `tail -F logs/latest.log` (`-F` follows the repointed symlink), or
  `bin/wmlog [<run>|-l]`, which exits at the sentinel (reads `WMLOG_DIR`, not
  `ANSIBLE_MCP_LOG_DIR`). Wait from a shell: `CLAUDE.md` §3.

**Known issue: stopping a background run.** Killing the supervisor pid (`<log>.pid`)
leaves `ansible-playbook`/`ansible` running, writes no `.done`, and the run reads as
`runner gone` while it goes on. Kill the playbook process too (a child of the
supervisor: `pgrep -P <pid>`), then `touch logs/<run>.log.done`. A backgrounded
`run_powershell` also keeps its `powershell.exe` running on the host.

### Secrets

`run_tasks`, `run_playbook`: `sensitive_vars`, never `extra_vars`/`e`. The extra vars then
go through an owner-only temp file, removed at the end, and the values show as `********`
in log, output and `preview`. `run_powershell`: `sensitive_parameters`, masked in the log
but on `ansible`'s command line (visible in the process list). All string extra vars are
passed `!unsafe`: data, never templated.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Tools missing | `python3 -c "import mcp, yaml, jsonschema"` with the interpreter of `.mcp.json`; check `enableAllProjectMcpServers`; restart the session |
| Server start | from the project root: `echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"t","version":"0"}}}' \| python3 mcp/server.py` must print JSON |
| `ModuleNotFoundError: mcp` | install the deps in that interpreter, or point `.mcp.json` at the venv |
| `cannot import name 'Server' … mcp.server` | started from inside `mcp/`: run from the project root |
| `ansible-playbook` not found | it must be on the `PATH` Claude Code was started with |
| win-workman `ANSIBLE_PROJECT_ROOT … not set` | add it to the server's `env` in `.mcp.json` |
