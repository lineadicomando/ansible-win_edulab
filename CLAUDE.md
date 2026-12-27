# CLAUDE.md

Directives for the agent. Conversation in Italian; code, docs and commits in English.
Session start: `git pull` here and in the collection, then `TODO.local.md` §0. Session
end: update that §0 (where we are, what is next) and push both repos.

## 1. Scope: development, not operations

This repo and the collection win_workman (separate repo, pinned in `requirements.yaml`)
are developed and tested here against the test VMs of the `school` inventory. Real labs
are operated from cockpit-fleet, which runs a clone of what is pushed: never run tasks
on real lab hosts from here, keep no site data in this workspace.

The repos are public. Tracked files and commit messages never name a real site, lab,
host, domain, network or account; examples use `school`, its test VMs or generic names
(`lab_a`, `PC01`, `<inventory>`). Commit messages do not name the test hosts either
("a Windows test VM").

## 2. MCP first, also as a health check

- Tasks: `run_tasks` (win-workman). One-off PowerShell: `run_powershell` (win-edulab),
  never `ansible -m win_shell` (it inherits the inventory's credentials, logs under
  `logs/`, keeps `sensitive_parameters` out of the log). Playbooks: `run_playbook`
  (`playbooks/` only). Hosts and groups: `get_inventory`.
- Roles and actions: `get_role_info`; check a role exists before running it.
- Lookups go through MCP too: each call tests the services. A failing call is a real
  issue to diagnose, not a reason to read the files around it. Shell Ansible only for
  what MCP cannot do.
- The Samba DC of the test VMs is a fixture (`tests/requirements.yaml`): prefer the
  `samba-dc`/`addcctl` servers of cockpit-samba-dc when configured.

## 3. Long runs in the background

Anything longer than a few seconds starts with `background=true`; then wait from a
backgrounded Bash on the sentinel, `until [ -f logs/<run>.log.done ]; do sleep 10; done`,
and report when re-invoked. Never `wait_run` straight after the start (it blocks the
chat), never `pgrep -f` (it matches the watcher). `wait_run` inline only when the next
step needs the result; `run_status` reads without waiting. A shell run (`tests/`,
`local/`) writes the same way: `> logs/<stamp>-<name>.log 2>&1; touch <log>.done`.
The watcher stops after 30 min unless given `timeout` (up to 2 h). The log is written
in blocks (a task header appears with its result): to act while a task runs, watch the
host. Details: skill `win-edulab-mcp`, **Long runs**.

## 4. Missing configuration: stop and say what is missing

Before `run_tasks`, check that the inventory exists (default `school`), its vault is
initialised with its password file and its SSH key files exist (`mcp/preflight.py`
checks this for `run_playbook` and `run_powershell` only). If something is missing,
name it ("Inventory 'lab_a' not found. Available: school"), point to the skills
`win-edulab-inventory` / `win-edulab-vault`, and wait for the user before any
workaround.

## 5. Commits

English, imperative subject (`Add the display_scale role for display scaling`), body
with the reasoning. Grep diff and message for site data (§1) before committing. Push
only to `origin`. A collection release goes through its `tools/release.sh` (atomic push
of branch and tag, then the pin here; collection pushed, both trees clean): skill
`win-workman-pkg-update`. A change to `mcp/runlog.py` is copied byte-identical to the
collection's in the same session.

CI (`lint.yml`) runs on both remotes after a push: `origin` (Gitea, `tea actions runs
list --repo source/<repo>`; conclusion via `tea api --login cmdln
/repos/source/<repo>/actions/runs`) and the GitHub mirror (`gh run list -R
lineadicomando/<repo>`). A failure within ~20 s is the Galaxy install step, not the
lint: rerun once Galaxy answers.

## 6. local/ for one-off files

`local/` is gitignored: one-off diagnostics and workstation files (`local/test_vms.yaml`,
ISO paths for the VM builds). `playbooks/` is the public, reusable catalogue: promote a
playbook only when generalised (no hardcoded hosts or paths, parameters as variables).
`run_playbook` cannot run `local/` playbooks: `ansible-playbook local/<name>.yaml`.

## 7. Test VMs

Build, start, revert: skill `win-edulab-test-vms`. Test through SSH (MCP) and through
the console (screenshots, keys, mouse, graphical logon), both ordinary channels: verify
an effect where it shows (skill `win-edulab-vm-gui`). This workstation's machines,
ISOs, resources and standing permissions: `CLAUDE.local.md` (untracked; if missing,
ask). Names, addresses, MACs: the `school` inventory. Check free memory before every
start; ask before building, rebuilding, deleting or reverting; never touch libvirt
domains the inventory does not name.

## Where things are

`docs/architecture.md` (layout, design decisions), `docs/installation.md`, `docs/mcp.md`
(servers, tools, logs), `docs/playbooks.md` (catalogue, cockpit-fleet workflows),
`docs/test-vms.md`, `tests/README.md` (test playbooks), `docs/claude_code.md` (skills).
Open work: `TODO.local.md` here (index; detail in `local/todo/`), `TODO.md` in the
collection (detail in its `docs/todo/`). What a release changes for users: the
collection's `CHANGELOG.md`. Field observations (Windows Update, Veyon, …): the
collection's role pages and `docs/roles/*/notes/`.
