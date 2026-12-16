# MCP and Claude Code Integration

Two **MCP** (Model Context Protocol) servers expose the project to Claude Code, which uses them to develop and test the playbooks and the win_workman roles.

## Claude Code Skills

The skills located in `.claude/skills/` are loaded by Claude Code when a user's task matches them. `CLAUDE.md` contains the project directives that the agent follows.

| Skill | Covers |
|---|---|
| `win-edulab-mcp` | Operating the MCP servers, long runs in the background |
| `win-edulab-inventory` | Multi-lab inventory layout and conventions |
| `win-edulab-playbook` | Writing playbooks; `playbooks/` vs `tests/` vs `local/` |
| `win-edulab-vault` | Vault secrets: location, naming, encrypt/decrypt |
| `win-edulab-test-vms` | Building, starting, reverting and snapshotting the test VMs |
| `win-edulab-vm-gui` | Testing and developing on a test VM through its console: screenshots, keys, mouse, graphical logon, PowerShell in a user session |
| `win-workman-task-syntax` | Task strings and the dispatcher |
| `win-workman-schema` | Package schema templates and mistakes |
| `win-workman-new-role` | Adding a software role to win_workman |
| `win-workman-pkg-utils` | `pkg_utils` task includes |
| `win-workman-pkg-update` | Bumping a package role to a newer upstream version |
| `win-workman-pkg-test` | Testing package roles on the test VMs |
| `win-workman-seb-config` | Safe Exam Browser client settings |
| `veyon-deploy`, `veyon-reference` | Veyon deployment, access control and LDAP |
| `ansible-jinja2` | Jinja2 expressions and type safety in ansible-core 2.20 |

## Available MCP Servers

The MCP servers that expose the project to Claude Code are:

- **win-edulab** — this project's server, in `mcp/`
- **win-workman** — shipped with the `lineadicomando.win_workman` collection

The domain controller is outside this project. The Samba DC of the test VMs comes
from cockpit-samba-dc, whose own MCP servers (`samba-dc`, `addcctl`) can be added
next to these: see its README.

For complete documentation on how to install, configure, and extend the MCP servers, refer to the [mcp.md](mcp.md) file.

## Skills for cockpit-fleet

`.fleet/skills/` holds skills in the same format for the assistant of
[cockpit-fleet](https://github.com/lineadicomando/cockpit-fleet), which runs
this project from its own interface: how to operate the labs with the
playbooks (`win-edulab-operations`), how an inventory is laid out
(`win-edulab-inventory`), how a component store is repaired from an image
(`win-edulab-wim-repair`) and how interventions are reported in Fleet's
documents (`win-edulab-reports`). They speak of Fleet's job templates and
workflows, not of the MCP servers above, and hold nothing of a real site;
the collection win_workman brings its own skill, with the catalog of its
roles. Keep them in step with `docs/playbooks.md` when a playbook changes.
