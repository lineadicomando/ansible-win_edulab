# MCP Server — win-edulab

The `mcp/` directory contains an MCP (Model Context Protocol) server that exposes
this project to Claude Code. It lets you manage lab workstations in natural language:
"install Chrome on teacher", "run chkdsk on all students", and so on.

It works alongside the server of the win_workman collection, **win-workman**
(`run_tasks`, `get_role_info`), whose tools are documented here too, since they are
used together.

The domain controller is outside this project: win_edulab joins the PCs to any AD
domain. The Samba DC of the test VMs is built by cockpit-samba-dc
(`tests/requirements.yaml`), which ships its own MCP servers, `samba-dc` and
`addcctl`: see its README to add them next to these.

## Architecture

```
Claude Code
    │  MCP (stdio)
    ▼
mcp/server.py          ← MCP server: get_inventory, run_playbook, run_powershell,
                                     run_status, wait_run
    ├── ansible_runner.py   ← builds and runs ansible-playbook subprocesses
    ├── adhoc.py            ← builds ad-hoc win_powershell runs, renders their results
    ├── preflight.py        ← checks inventory, vault and SSH keys before a run
    ├── runlog.py           ← streams each run to a log file under logs/
    └── inventory.py        ← parses hosts.yaml, lists and checks inventory names
         │
         ▼
ansible-playbook ...   ← runs against the real managed hosts
```

The server communicates over **stdio** (stdin/stdout). Claude Code launches it as a
subprocess when the session starts and sends JSON-RPC messages over the pipe.

---

## Installation

The MCP server requires the `mcp`, `pyyaml` and `jsonschema` Python packages. They are declared in
`mcp/pyproject.toml` and must be installed in the Python interpreter that Claude Code
will invoke.

### Option A — virtual environment (recommended)

A dedicated venv keeps the dependencies isolated and avoids conflicts with
system packages. Install once, then point `.mcp.json` at the venv interpreter.

```bash
cd /path/to/ansible-win_edulab
python3 -m venv mcp/.venv
mcp/.venv/bin/pip install -e mcp/
```

Then update `.mcp.json` to use the venv interpreter (absolute path required):

```json
{
  "mcpServers": {
    "win-edulab": {
      "command": "/path/to/ansible-win_edulab/mcp/.venv/bin/python3",
      "args": ["/path/to/ansible-win_edulab/mcp/server.py"]
    }
  }
}
```

### Option B — user-level install

If you prefer to install globally for the current user:

```bash
pip install --user mcp pyyaml jsonschema
```

Keep `.mcp.json` as-is (`"command": "python3"`). This works as long as `~/.local/bin`
is on `PATH` and the user-site packages are visible to the system `python3`.

### Verifying the install

```bash
/path/to/mcp/.venv/bin/python3 -c "import mcp, yaml, jsonschema; print('OK')"
```

---

## Configuration files

### `.mcp.json` (project root)

Declares the servers to Claude Code. The file is gitignored because it holds
machine-specific absolute paths: copy it from `.mcp.json.example` and adjust them.

```bash
cp .mcp.json.example .mcp.json
```

```json
{
  "mcpServers": {
    "win-workman": {
      "command": "python3",
      "args": ["/path/to/ansible-collection-win_workman/mcp/server.py"],
      "env": {
        "ANSIBLE_PROJECT_ROOT": "/path/to/ansible-win_edulab"
      }
    },
    "win-edulab": {
      "command": "python3",
      "args": ["./mcp/server.py"]
    }
  }
}
```

The win-workman server can point at a separate checkout of the collection or at
the copy installed by `ansible-galaxy`, e.g.
`ansible_collections/lineadicomando/win_workman/mcp/server.py`. It finds the
inventories through `ANSIBLE_PROJECT_ROOT`, which must point at this project.

`args` can use paths relative to the project root, where Claude Code starts the
server; a client that starts it elsewhere needs the absolute path of `server.py`.

### `.claude/settings.json`

Contains `"enableAllProjectMcpServers": true`, which tells Claude Code to load
the server from `.mcp.json` without prompting for approval on every session start.
This file is already committed to the repository.

### Restart

After editing `.mcp.json` or installing dependencies, restart Claude Code (or the
current session) for the changes to take effect.

---

## Available tools

### `get_inventory`

Returns all hosts and groups from an inventory, with the host variables of its
`hosts.yaml` (address, MAC, `libvirt_domain`, …); no preflight.
Call this first when you need to discover which hosts or groups are available.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `inventory` | string | `school` | Inventory name under `inventories/` |

**Available inventories:** every directory under `inventories/` holding a `hosts.yaml`. Only `school` is
tracked by git; site-specific inventories next to it are gitignored.

**Example response** (the `school` inventory, abridged):

```json
{
  "hosts": {
    "dc01":      { "ansible_host": "192.168.122.20", "ansible_mac": "52:54:00:ed:1a:20", "libvirt_domain": "win_edulab-samba-dc" },
    "teacher":   { "ansible_host": "192.168.122.21", "ansible_mac": "52:54:00:ed:1a:21", "libvirt_domain": "win_edulab-teacher" },
    "student01": { "ansible_host": "192.168.122.22", "ansible_mac": "52:54:00:ed:1a:22", "libvirt_domain": "win_edulab-student01" }
  },
  "groups": {
    "servers":   ["dc01"],
    "teachers":  ["teacher"],
    "students":  ["student01"],
    "lab_cad":   ["teacher", "student01"],
    "lab_coding": ["teacher", "student01"],
    "win_managed":   ["teacher", "student01"],
    "samba_dc":  ["dc01"]
  }
}
```

---

### `run_tasks`

*Server: win-workman.* Runs one or more `win_workman` tasks on a host or group via
the collection playbook `lineadicomando.win_workman.win_workman`.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `t` | string[] | yes | — | Task list, e.g. `["chrome"]` or `["chkdsk", "sfc"]` |
| `l` | string | no | `win_managed` | Ansible limit: hostname or group name |
| `inventory` | string | no | `school` | Inventory name under `inventories/` |
| `extra_vars` | object | no | — | Role variables passed as Ansible extra vars; `t`, `todo`, the task list variables and `ansible_*` are refused. Strings are passed `!unsafe`: data, never templated |
| `sensitive_vars` | object | no | — | Role variables that are secrets: merged with `extra_vars`, kept off the command line and masked in the log (see [Secrets](#secrets)) |
| `forks` | integer | no | — | Hosts worked on in parallel (`-f`); omitted, Ansible's configured value applies (5 by default) |
| `preview` | boolean | no | `false` | Return the command without executing it |
| `background` | boolean | no | `false` | Return a run id instead of waiting; follow with `wait_run` or `run_status` |

The playbook runs on `hosts: all` and the tool narrows it with `-l`. The default,
`win_managed`, is the group of the managed Windows PCs (`lab_win` in an inventory that
still has only the old name); `all` would also reach the domain
controller and has to be asked for explicitly.

A task is `<role>[-<action>]`, the action defaulting to the role's own (`on` for a
package): the actions are in the collection's `docs/architecture.md`, and
`get_role_info` gives those of one role. The roles are read from the installed
collection at server startup. Several tasks run in sequence.

#### The `preview` flag

Set `preview: true` to get the exact `ansible-playbook` command that would run,
without executing it. Use this to show the user what will happen before confirming.

```
Tool call:  run_tasks(t=["chrome"], l="teacher", preview=true)

Response:
  Command to run:

    ansible-playbook lineadicomando.win_workman.win_workman \
      -i '/path/to/ansible-win_edulab/inventories/school/hosts.yaml' \
      -l 'teacher' \
      -e '{"todo": !unsafe "chrome"}'

  No command executed.
```

---

### `run_playbook`

Runs a standalone playbook from the `playbooks/` directory.
Use for playbooks that have their own logic and are not dispatched through
the `win_workman` role (e.g. `veyon`, `wol`, `seb_classroom`, `autologon`).

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `playbook` | string | yes | — | Name of a file in `playbooks/` without `.yaml`; a path or an unknown name is refused with the list of playbooks |
| `l` | string | no | `all` | Ansible limit |
| `e` | object | no | `{}` | Extra vars, e.g. `{"target_hosts": "students"}`; strings passed `!unsafe` (data, never templated) |
| `sensitive_vars` | object | no | — | Extra vars that are secrets: merged with `e`, kept off the command line and masked in the log (see [Secrets](#secrets)) |
| `inventory` | string | no | `school` | Inventory name; checked like `run_powershell`'s (below) before running |
| `forks` | integer | no | — | Hosts worked on in parallel (`-f`); omitted, Ansible's configured value applies (5 by default) |
| `background` | boolean | no | `false` | Return a run id instead of waiting; follow with `wait_run` or `run_status` |

The playbooks are listed in [playbooks.md](playbooks.md). Names resolve against `playbooks/` only: playbooks in `local/` must be run with
`ansible-playbook local/<name>.yaml`.

---

### `run_powershell`

Runs a PowerShell script on Windows hosts through `ansible.windows.win_powershell`,
using the inventory's addresses, vault credentials and SSH arguments. This is the
supported way to run a one-off command on a lab PC: it keeps the run in `logs/` and
keeps its secrets out of them, which a hand-typed `ansible -m win_shell` does not.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `script` | string | yes | — | The PowerShell script |
| `l` | string | yes | — | Host, group or comma-separated pattern; no default by design |
| `parameters` | object | no | `{}` | Values for the script's `param()` block, passed typed |
| `sensitive_parameters` | array | no | `[]` | `{name, value}` or `{name, username, password}`, passed as SecureString/PSCredential and redacted from the log |
| `read_only` | bool | no | `true` | Appends `$Ansible.Changed = $false` so a query is not reported as a change |
| `depth` | int | no | `3` | Serialisation depth of returned objects |
| `error_action` | string | no | `stop` | `$ErrorActionPreference`: `stop`, `continue`, `silently_continue` |
| `chdir` | string | no | — | PowerShell location to set first |
| `confirm` | bool | no | `false` | Required when the pattern selects more than 3 hosts |
| `inventory` | string | no | `school` | Inventory name |
| `forks` | int | no | — | Hosts worked on in parallel (`-f`); omitted, Ansible's configured value applies (5 by default) |
| `timeout` | int | no | `300` | Seconds before the run is killed; ignored with `background=true` (open in the collection's `docs/todo/mcp-server.md`) |
| `background` | bool | no | `false` | Return a run id instead of waiting; follow with `wait_run` or `run_status`. The output is the raw one, not folded per host |

Why this module rather than `win_shell`: it returns **objects**, not console text. The
script can set `$Ansible.Result` to state its answer exactly, `$Ansible.Changed` to
report honestly whether it changed anything, and error records come back with their
exception details instead of being guessed from an exit code.

```json
{ "script": "Get-Service -Name Veyon* | Select-Object Name, Status", "l": "teacher" }
{ "script": "param([String]$Path)\nTest-Path $Path", "l": "students",
  "parameters": { "Path": "C:\\Program Files\\Veyon" }, "confirm": true }
```

Two constraints worth knowing before writing a script:

- it runs in **Windows PowerShell 5.1**, not pwsh 7 — no ternary operator, no
  `ConvertFrom-Json -AsHashtable`, no `Get-Error`;
- serialised objects are open-ended in size, so project them with `Select-Object`.
  Output past 4 KB per host, or 24 KB in total, is truncated with a note.

Results from hosts that answered identically are folded into a single entry, so a lab
of 25 PCs reads as a few lines instead of 25 JSON blobs.

Before running, the tool checks the inventory exists (a directory of `inventories/`
with a `hosts.yaml`, named without a path), that its vault is initialised and
its vault password file present, and that the SSH key files its `group_vars` reference
exist — and refuses with that list rather than letting it surface as a connection
error per host. `run_playbook` runs the same check (`mcp/preflight.py`); `run_tasks`
does not: win-workman checks only the inventory name. A pattern that matches no host is
refused; the host count behind `confirm` ignores `!`/`&` exclusions, so it errs high.

Every refusal and every error of the tools comes back marked `isError`, with a text that
starts `Error:`; a run that went ahead and failed on a host is a result, not an error.

---

### `get_role_info` (win-workman)

`role` (string, required; the tool description lists the roles): display name, common
actions (`handled_by`: `pkg_utils` or the role when it reimplements one; `default:
true` on the default one; empty for a role outside the package workflow), custom
actions, `install_scopes` and `usr_actions` (per-user syntax, targets, verbs), variables
(`defaults`) and notes, from the role's `meta/mcp.yaml`. Check a role and its actions
here before running it.

All tools refuse arguments their schema does not declare.

### `run_status` and `wait_run`

Read a run started with `background=true`. `run_status` returns the output so far and
whether the run is still going; `wait_run` blocks until the run ends. Both servers that
start runs (win-edulab and win-workman) expose them. See
[Waiting for a background run](#waiting-for-a-background-run).

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `run` | string | no | `latest` | Run id returned by the background call |
| `since_line` | int | no | `0` | Line to resume from, as reported by the previous call |
| `max_lines` | int | no | `200` | Most lines returned in one call |
| `timeout` | int | no | `900` | `wait_run` only: seconds to wait, clamped to 5..3600 |

---

### Domain membership of the Windows PCs

*Server: win-workman.* `run_tasks` with `t: ["domain"]` reports whether each host is
joined to an AD domain or a workgroup, and which one (the `domain` role of
win_workman, read-only); `domain-join` and `domain-leave` change it. Joining the
managed PCs with this project's variables (`win_workman_domain_*`) is the
`domain_join` playbook.

---

## Confirmation pattern

For destructive or slow operations (uninstalls, reboots, mass targets), show the
command and ask the user to confirm before executing: `run_tasks` has `preview`; for
`run_playbook` and `run_powershell` describe the call.

```
User:   shut down all students
Agent:  Command to run:

          ansible-playbook lineadicomando.win_workman.win_workman \
            -i '/path/to/ansible-win_edulab/inventories/school/hosts.yaml' -l 'students' \
            -e '{"todo": !unsafe "shutdown"}'

        Proceed?
User:   yes
Agent:  [runs — PLAY RECAP: student01 ok=3 changed=1 ...]
```

This pattern is especially important when `l` is a group name (affects multiple
hosts) or the action is `-off`, `shutdown`, `restart`, `logoff`, `lock` or `wim-repair`.

---

## Run logs

Every tool call that runs `ansible-playbook` streams its output to a log file under
`logs/` **while the playbook is still running**, so you can watch it progress instead
of waiting for the tool call to return. The directory is gitignored.

```
logs/
├── 20260910-095603-veyon-students.log
├── 20260910-095603-veyon-students.log.done
├── 20260910-100112-win_wm-chrome-teacher.log
├── 20260910-100112-win_wm-chrome-teacher.log.pid
└── latest.log -> 20260910-100112-win_wm-chrome-teacher.log
```

A run is detached from the server (its own session and supervisor process): it
survives a server restart or the end of the Claude Code session. `latest.log` points at
a run as soon as it is started, background runs included. While
a run goes, `<log>.pid` names the process writing it (pid and start time); it is
removed with the end marker. A log without its end marker whose runner is gone (killed,
out of memory, the machine restarted) reads as ended, exit code -1, `runner gone`,
instead of running forever; `wait_run` returns on it.

Leave a terminal open on the symlink and you see whatever starts next, from any of the
MCP servers that run Ansible:

```bash
tail -F logs/latest.log
```

`-F` rather than `-f`: it follows the file *by name*, so it picks up the next run when
`latest.log` is repointed.

File names are `<timestamp>-<label>.log`, where the label identifies the call
(`veyon-students`, `win_wm-chrome-info-teacher`, `win_wm-chrome-info_chrome-on-teacher`
for two tasks, `ps-teacher` for `run_powershell`); two runs in the same second get
`.2.log`. The first line of each log is the exact command that ran, the last is its exit
code. The path is also appended to the tool result as `[log] …`, so the agent can point
you at it. `run_playbook` and `run_tasks` have no timeout (only `run_powershell` does).

Only the newest 50 logs are kept (with their `.done` and `.pid`); older ones are dropped
as new runs start. Set `ANSIBLE_MCP_LOG_DIR` to write them somewhere else, the same for
both servers, so that `run_status`, `wait_run` and `latest` see the runs of either.
`bin/wmlog [<run>]` follows a background run until its sentinel; it reads `WMLOG_DIR`
(default `logs/`), not `ANSIBLE_MCP_LOG_DIR`.

### Secrets

The first line of a log is the command that ran, so that a run can be repeated by
hand. A secret passed as an extra var would sit there, and in the process list of the
control node for as long as the run lasts. The tools keep it out of both:

| Tool | Where the secret goes |
|------|-----------------------|
| `run_tasks`, `run_playbook` | `sensitive_vars`, never `extra_vars` or `e` |
| `run_powershell` | `sensitive_parameters` |

A run that carries one hands its extra vars to Ansible through a temporary file only
its owner can read, removed when the run ends, and the log shows the command with the
value replaced by `********`. The same masking applies to the output of the run and to
a `preview`. `run_powershell` masks its `sensitive_parameters` in the log, but they
still travel on the command line of `ansible`.

`logs/` is created `0700` and each log `0600`: a log also records what the hosts
answered.

### Waiting for a background run

`background=true` returns a run id straight away, which leaves someone with the job of
noticing when the run ends. MCP has no way to interrupt a client later: a notification
only exists while a request is in flight, so nothing the server sends after the call
returns can wake an agent that has moved on. There are two ways to close that gap, and
they are for two different waiters.

**`wait_run`** — for the agent. It blocks until the run's log carries its end marker and
then returns the output, so a background run cannot be started and forgotten. While it
waits it keeps sending progress notifications, which is what stops a client from timing
the call out mid-playbook.

```json
{ "run": "20260910-100112-win_wm-chrome-teacher.log", "timeout": 900 }
```

`timeout` (5..3600 seconds, default 900) bounds the wait, not the run: when it expires
the result comes back still marked `running`, with the line to resume from. Call again
to keep waiting. `run_status` remains the way to read a run *without* waiting for it.

**`<log>.done`** — for everything else. When a run ends, its exit code (with a note,
e.g. `-1 (timed out after 300s)`) is written to a sentinel file next to the log, after
the log has been flushed: whoever the sentinel
wakes finds the log complete. A shell, an editor or an agent harness can wait on one
file instead of guessing at process state:

```bash
until [ -f logs/20260910-100112-win_wm-chrome-teacher.log.done ]; do sleep 5; done
```

Prefer this over watching for the `ansible-playbook` process: a `pgrep -f` pattern
matches the watcher's own command line as well, so the loop never ends and the wait
looks indistinguishable from a run that is still going.

### Why the output streams

Ansible does not flush its own stdout — it leaves that to the system and flushes at
shutdown — so over a pipe its output would only arrive in blocks. The runners launch it
with `PYTHONUNBUFFERED=1`, which restores line-by-line output. They also give the
playbook `stdin=DEVNULL`: the MCP server's own stdin is the JSON-RPC stream, and must
never be handed to a playbook that decides to prompt.

---

## Troubleshooting

### Server does not load / tools not available

1. Check that dependencies are installed in the correct Python interpreter:
   ```bash
   python3 -c "import mcp, yaml, jsonschema; print('OK')"
   ```
2. Check the server starts without errors:
   ```bash
   echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"0"}}}' \
     | python3 mcp/server.py
   ```
   You should receive a JSON response, not a traceback.
3. Verify `.claude/settings.json` contains `"enableAllProjectMcpServers": true`.
4. Restart the Claude Code session after any change to `.mcp.json`.

### `ModuleNotFoundError: No module named 'mcp'`

The `mcp` package is not installed in the Python interpreter that Claude Code is
invoking. Install it or switch `.mcp.json` to point at a venv (see
[Installation](#installation)).

### `ImportError: cannot import name 'Server' from partially initialized module 'mcp.server'`

Python is resolving `mcp.server` to the local file `mcp/server.py` instead of the
installed `mcp` package. This happens when `python3` is run from inside the `mcp/`
directory. Claude Code runs the server from the project root, so this should not
occur in normal use; it only appears when testing manually from inside `mcp/`.

To test manually from the project root:

```bash
python3 mcp/server.py
```

### Ansible command not found

`ansible-playbook` must be on the `PATH` of the shell environment in which Claude
Code is running. If you use a virtual environment for Ansible, activate it in your
shell before launching Claude Code.

---

## Source layout

The modules are in [Architecture](#architecture); `pyproject.toml` and `requirements.txt`
list the dependencies (mcp, pyyaml, jsonschema).
`runlog.py` is kept byte-identical with the copy in the win_workman collection
(`mcp/runlog.py`), whose server has its own command builder.
