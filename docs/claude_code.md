# Claude Code integration

Claude Code develops and tests the playbooks and the win_workman roles through two MCP
servers, **win-edulab** (`mcp/`) and **win-workman** (the collection): setup and tools
in [mcp.md](mcp.md). Agent directives: `CLAUDE.md`.

## Skills (`.claude/skills/`)

| Skill | Covers |
|---|---|
| `win-edulab-mcp` | Operating the MCP servers, long runs in the background |
| `win-edulab-inventory` | Inventory layout, groups, variables |
| `win-edulab-playbook` | Writing playbooks; `playbooks/` vs `tests/` |
| `win-edulab-vault` | Vault secrets: location, naming, encrypt/decrypt |
| `win-edulab-test-vms` | Building, starting, reverting and snapshotting the test VMs |
| `win-edulab-vm-gui` | A test VM through its console: screenshots, keys, mouse, graphical logon |
| `win-workman-task-syntax` | Task strings and the dispatcher |
| `win-workman-schema` | Package schema templates and mistakes |
| `win-workman-new-role` | Adding a software role to win_workman |
| `win-workman-pkg-utils` | `pkg_utils` task includes |
| `win-workman-pkg-update` | Bumping a package role to a newer upstream version |
| `win-workman-pkg-test` | Testing package roles on the test VMs |
| `win-workman-seb-config` | Safe Exam Browser client settings |
| `veyon-deploy`, `veyon-reference` | Veyon deployment, access control and LDAP |
| `ansible-jinja2` | Jinja2 and type safety in ansible-core 2.20 |

## Skills for cockpit-fleet (`.fleet/skills/`)

Same format, for the assistant of [cockpit-fleet](https://github.com/lineadicomando/cockpit-fleet),
which runs this project through job templates and workflows, not these MCP servers:
`win-edulab-operations` (operating the labs with the playbooks), `win-edulab-inventory`,
`win-edulab-wim-repair` (component store repair from an image), `win-edulab-reports`
(reporting in Fleet's documents). The role catalogue is the collection's own
`.fleet/skills/win-workman`. No site data. Keep them in step with
`docs/playbooks.md` when a playbook changes.
