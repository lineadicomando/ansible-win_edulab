# Architecture and project structure

Inventory, playbooks and an MCP server for Windows 11 lab PCs, run from a Linux control
node (WSL2 only for compatibility, without the test VMs: [installation](installation.md#preparing-the-control-node)).

```
ansible-win_edulab                  ← this project (inventory, playbooks, MCP server win-edulab)
    requires (requirements.yaml, pinned tag)
    lineadicomando.win_workman      ← the Windows roles (+ MCP server win-workman)
tests/ only (tests/requirements.yaml)
    lineadicomando.samba_dc         ← builds the Samba AD DC of the test VMs (cockpit-samba-dc)
```

## Design decisions

Settled on evidence; reopen them only with new evidence.

- **SSH only.** win_workman refuses `ansible_connection` other than `ssh` (v0.25.0):
  WinRM and PSRP were never tested, and the readiness checks wait for `sshd`.
- **DISM and sfc diagnose, they do not gate.** `wim-scan`, `wim-check` and `sfc` do not
  wait for idle servicing and run with a reboot pending (`sfc` restarts first unless
  `win_workman_restart: false`); past their timeout (`win_workman_wim_timeout`,
  `win_workman_sfc_timeout`) the host fails, saying what servicing was doing, and the
  process is not killed. Only `wim-repair` waits for idle servicing
  (`win_workman_wim_repair_servicing_wait`); `restart` waits for automatic repair, DISM
  and sfc.
- **No pause option in `wu-run`.** `win_workman_wu_unpause` lifts a pause; pausing
  again is a separate workflow step (`wu_pause.yaml`), which reaches the hosts that
  failed in between through `wf_wu_resumed`, as `maint_unlock` through `wf_locked`.
- **cockpit-fleet steps stay `linear`.** `playbooks/tasks/wf_step.yaml` aggregates its
  report with `run_once`, and a tolerant step clears the hosts lost midway with
  `clear_host_errors` + `end_play`.
- **One `runlog.py` for both MCP servers**: byte-identical here and in the collection
  (`CLAUDE.md` §5).

## Layout

```
.
├── ansible.cfg                  # collections_path = ., default inventory school, vault password file
├── .ansible-vault-pass.txt      # vault password (gitignored)
├── requirements.yaml            # win_workman, git tag
├── .ansible-lint
├── .gitea/workflows/lint.yml    # CI: ansible-lint + tools/check_task_names.py
├── .github/workflows/lint.yml   #   same, on the GitHub mirror
├── .mcp.json.example            # copy to .mcp.json
├── CLAUDE.md
├── .claude/settings.json, .claude/skills/   # Claude Code skills (docs/claude_code.md)
├── .fleet/skills/               # skills for the cockpit-fleet assistant
├── inventories/
│   └── school/                  # reference inventory and test VMs; other inventories gitignored
│       ├── hosts.yaml
│       ├── host_vars/dc01.yaml
│       └── group_vars/
│           ├── all/vars.yaml            # connection account, SSH keys, storage, domain, browser defaults
│           ├── all/test_vms.yaml        # test VM sizes, network, locale, test_domain_netbios
│           ├── all/vault.yaml(.example) # secrets (vault.yaml gitignored)
│           ├── teachers/vars.yaml       # Veyon master, labs
│           ├── students/vars.yaml       # Veyon agent
│           ├── win_managed/vars.yaml    # ssh + PowerShell connection
│           └── samba_dc/vars.yaml       # the test DC
├── playbooks/                   # steps and tasks/wf_step.yaml (docs/playbooks.md)
├── tests/                       # tests, fixtures, VM tools (tests/README.md)
├── local/                       # one-off playbooks, workstation files (gitignored)
├── mcp/                         # server.py, ansible_runner.py, adhoc.py, runlog.py,
│                                # preflight.py, inventory.py, pyproject.toml, requirements.txt (docs/mcp.md)
├── bin/wmlog                    # follow a background MCP run
├── logs/                        # MCP run logs (gitignored)
├── tools/                       # vm/vmgui.py (VM console), win_usb.sh (ISO to UEFI stick),
│                                # check_task_names.py + task_names_allowed.txt (CI)
├── docs/                        # see README.md; archive/ for history
└── ansible_collections/         # ansible-galaxy installs (gitignored)
```
