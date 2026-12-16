# Architecture and Project Structure

The **ansible-win_edulab** project manages a didactic computer lab consisting of Windows 11 workstations, optionally joined to an Active Directory domain served by a DC this project does not manage.

Everything runs from a **Linux control node** — Ansible, the MCP servers, and the
QEMU/KVM test VMs that the playbooks in `tests/` revert and start through
`virsh`. A Windows control node under WSL2 is supported for compatibility, with
the test environment unavailable; see
[Installation](installation.md#preparing-the-control-node).

## Architecture

The automation is based on Ansible and one dedicated collection:

```
ansible-win_edulab                       ← this project (inventory + playbooks + MCP server)
    requires ↓
    lineadicomando.win_workman           ← Windows software & system management (+ MCP server)

tests/ only (tests/requirements.yaml) ↓
    lineadicomando.samba_dc              ← builds the Samba 4 AD DC of the test VMs
                                           (cockpit-samba-dc)
```

## Design decisions

Settled on evidence; reopen them only with new evidence.

- **SSH only.** win_workman refuses `ansible_connection` other than `ssh` (v0.25.0):
  WinRM and PSRP were never tested, and the readiness checks wait for `sshd`.
- **DISM and sfc diagnose, they do not gate.** `wim-scan`, `wim-check` and `sfc` run
  with a reboot pending, and an Ansible async timeout does not kill them. Only
  `wim-repair` waits for idle servicing and is time-bounded; `restart` waits for
  automatic repair, DISM and sfc.
- **No pause option in `wu-run`.** `win_workman_wu_unpause` lifts a pause; pausing
  again is a separate step of the workflow.
- **cockpit-fleet steps stay `linear`.** `playbooks/tasks/wf_step.yaml` aggregates its
  report with `run_once`; a tolerant step clears the hosts lost midway.
- **One `runlog.py` for both MCP servers.** `mcp/runlog.py` here and in the collection
  are byte-identical: change one, copy it to the other in the same session.
- **Public repositories.** No site, lab, host, domain, network or account name in
  tracked files or commit messages (`CLAUDE.md` §1).

## Project Structure

The organization of files and folders within the project is as follows:

```
.
├── ansible.cfg                         # Ansible configuration (default inventory: school)
├── requirements.yaml                   # Collection dependencies (git source)
├── .ansible-lint                       # Linting configuration
├── .gitea/workflows/, .github/workflows/  # CI: lint (cmdln runs it; GitHub is the mirror)
├── .mcp.json.example                   # MCP server config template (copy to .mcp.json)
├── CLAUDE.md                           # Directives for the Claude Code agent
├── .claude/
│   ├── settings.json
│   └── skills/                         # Claude Code skills
├── .fleet/skills/                      # Skills for the assistant of cockpit-fleet
├── inventories/
│   └── school/                         # Reference inventory (other inventories are gitignored)
│       ├── hosts.yaml                  # Lab host inventory
│       ├── group_vars/
│       │   ├── all/
│       │   │   ├── vars.yaml           # Global variables, lab network and DC parameters
│       │   │   ├── test_vms.yaml       # Sizes, network, locale of the test VMs
│       │   │   ├── vault.yaml          # Encrypted secrets (gitignored)
│       │   │   └── vault.yaml.example  # Template for vault.yaml
│       │   ├── teachers/vars.yaml      # Veyon master flag and lab groups
│       │   ├── students/vars.yaml      # Veyon client flag
│       │   ├── win_managed/vars.yaml   # SSH/PowerShell connection settings
│       │   └── samba_dc/vars.yaml      # The test DC (Debian, Samba AD)
│       └── host_vars/dc01.yaml
├── playbooks/                          # Shared, reusable playbooks (docs/playbooks.md)
├── local/                              # One-off playbooks and workstation files (gitignored)
├── mcp/
│   ├── server.py                       # MCP server entry point
│   ├── ansible_runner.py               # ansible-playbook subprocess wrapper
│   ├── adhoc.py                        # One-off PowerShell runs
│   ├── runlog.py                       # Run logs and background waiting
│   ├── preflight.py                    # Configuration checks before a run
│   ├── inventory.py                    # hosts.yaml parser
│   ├── pyproject.toml                  # Python dependencies
│   └── requirements.txt
├── bin/
│   └── wmlog                           # Follow a background MCP run
├── logs/                               # MCP run logs (gitignored)
├── tools/                              # vm/vmgui.py (test VM desktop), win_usb.sh (ISO to UEFI USB stick),
│                                       # check_task_names.py (+ task_names_allowed.txt, run by CI)
├── tests/                              # Test playbooks and VM lifecycle utilities (see tests/README.md)
├── docs/                               # Project documentation
│   ├── mcp.md                          # MCP server full documentation
│   ├── installation.md                 # Setup and requirements
│   ├── test-vms.md                     # Building the QEMU/KVM test VMs (and their licensing)
│   ├── playbooks.md                    # Available playbooks
│   ├── architecture.md                 # Project structure and layout
│   └── claude_code.md                  # Claude Code integration details
└── ansible_collections/                # Populated by ansible-galaxy (gitignored)
```
