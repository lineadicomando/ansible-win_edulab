# EduLab Management

Ansible project for the Windows 11 workstations of school computer labs, optionally
joined to an Active Directory domain. Its playbooks are steps that
[cockpit-fleet](https://github.com/lineadicomando/cockpit-fleet) runs as job templates
and workflows; they run the same from the command line. The roles come from the
collection [`lineadicomando.win_workman`](https://github.com/lineadicomando/ansible-collection-win_workman).

The control node is **Linux** (Debian, Fedora or equivalent), preferably with
**QEMU/KVM** for the test VMs; WSL2 on Windows is a compatibility option. Two **MCP
servers** and a set of **Claude Code skills** expose the project to Claude Code for
development and testing.

> **Status:** early development, demonstrative scope. Production use requires adapting it
> to each environment's infrastructure, security policies and operations.

## Documentation

| Document | Content |
|---|---|
| [docs/installation.md](docs/installation.md) | Requirements, control node (and WSL2), Windows 11 Pro hosts, getting started |
| [docs/playbooks.md](docs/playbooks.md) | Playbook catalogue, `wf_*` workflow variables, cockpit-fleet workflows |
| [docs/architecture.md](docs/architecture.md) | Dependencies, design decisions, directory layout |
| [docs/test-vms.md](docs/test-vms.md) | Building the test VMs, licensing of the Windows evaluation, SSH and console channels |
| [tests/README.md](tests/README.md) | Test playbooks, fixtures, how to run them |
| [docs/claude_code.md](docs/claude_code.md) | Claude Code skills, cockpit-fleet assistant skills (`.fleet/skills/`), MCP overview |
| [docs/mcp.md](docs/mcp.md) | MCP servers: setup, tools, logs |
| [docs/archive/](docs/archive/) | History and rationale not needed day to day |

## Author

Alessandro Gagliano — [lineadicomando.it](https://lineadicomando.it)

## License

GNU General Public License v3.0 — see [`LICENSE`](LICENSE).

## Disclaimer

This project is provided "as is", without warranty of any kind, express or
implied. The author makes no representations about the suitability of this
software for any purpose and assumes no liability for damages, data loss,
security incidents, or malfunctions arising from its use in any context,
including but not limited to production environments, educational institutions,
or critical infrastructure. Use at your own risk.
