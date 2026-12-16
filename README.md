# EduLab Management

Ansible project for managing the Windows 11 workstations of didactic computer
labs, optionally joined to an Active Directory domain (the Samba 4 DC of the test
environment comes from cockpit-samba-dc). Its playbooks are steps that
[cockpit-fleet](https://github.com/lineadicomando/cockpit-fleet) runs as job
templates and workflows; they run the same from the command line.

The control node is a **Linux** machine (Debian, Fedora, or an equivalent
current distribution), preferably with **QEMU/KVM** available for the test VMs
used by the playbooks in `tests/`. Running the control node on Windows through
WSL2 is documented as a compatibility option, not as the reference setup.

Two **MCP servers** (Model Context Protocol) expose the project to Claude Code
for development and testing. A set of **Claude Code skills** embedded in the project assists in
writing playbooks, roles, and configurations following project conventions —
both are first-class features of the project alongside the Ansible automation.

> **Status:** This project is in early development and currently has a
> demonstrative scope. Production use requires substantial adaptation and
> customization to match the specific infrastructure, security policies, and
> operational requirements of each environment.

---

## Documentation

The complete documentation for the project is divided into thematic sections in the `docs/` folder:

- **[Installation and Initial Setup](docs/installation.md)**
  Requirements, Linux control node preparation (plus the WSL2 fallback), Windows 11 Pro
  host preparation, and Getting Started instructions for the lab setup.
- **[Test VMs (QEMU/KVM)](docs/test-vms.md)**
  How to build the Windows and Debian test VMs, with the download links and the
  licensing terms that apply to the Windows evaluation images; testing on them through
  SSH and through the console (`tools/vm/vmgui.py`).
- **[Tests](tests/README.md)**
  The test playbooks, what each asserts and how to run them.
- **[Available Playbooks](docs/playbooks.md)**
  Details, default targets, and usage examples for all available playbooks.
- **[Architecture and Project Structure](docs/architecture.md)**
  Architecture diagram and full directory tree layout.
- **[MCP and Claude Code Integration](docs/claude_code.md)**
  List of Claude Code skills, the skills for the assistant of cockpit-fleet
  (`.fleet/skills/`) and an overview of the integrated MCP servers.
- **[MCP Server Documentation](docs/mcp.md)**
  Comprehensive technical manual for installing, configuring, and using the tools provided by the MCP servers.

---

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
