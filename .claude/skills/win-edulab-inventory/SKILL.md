---
name: win-edulab-inventory
description: Use when reading, writing, or debugging inventory files for this project — covers multi-lab layout, group hierarchy, host_vars, group_vars split, and file naming conventions
---

# Inventories — win-edulab

- `.yaml`, never `.yml`. Default `inventories/school/hosts.yaml` (`ansible.cfg`); others:
  `-i inventories/<name>/hosts.yaml`, or `inventory=<name>` via MCP.
- Only `school` is tracked (`.gitignore`: `inventories/*`, `!inventories/school`): the
  example and the home of the test VMs. Site inventories live where labs are operated
  (cockpit-fleet), never here; a throwaway one for a test is fine.
- Kinds: `school`; one lab per inventory (`<site>_<lab>`); a classroom inventory
  (`<site>_aule`: flat `aule` group of classroom PCs, no teachers/students, per-host
  `ansible_user`).

## Layout

```
inventories/<name>/
├── hosts.yaml
├── group_vars/
│   ├── all/vars.yaml           # plaintext, shared
│   ├── all/vault.yaml          # secrets, encrypted (gitignored; template vault.yaml.example)
│   ├── all/test_vms.yaml       # school only: test VM build settings
│   ├── win_managed/vars.yaml   # connection: ssh, powershell, remote_tmp
│   ├── teachers/vars.yaml      # win_workman_veyon_master: true, win_workman_veyon_labs: [win_managed]
│   ├── students/vars.yaml      # win_workman_veyon_master: false
│   └── samba_dc/vars.yaml      # school only: the test DC fixture
└── host_vars/<HOST>.yaml       # per-host overrides (school: dc01.yaml)
```

## Groups

| Kind | Groups | Rule |
|---|---|---|
| Role | `servers`, `teachers`, `students` | what the machine is; each host declared **once**, here, with `ansible_host`, `ansible_mac` (wol, veyon) and, for a test VM, `libvirt_domain` |
| Vertical | `lab_cad`, `lab_coding` | which lab; list hosts directly (school's two Windows VMs are in both) |
| Transversal | `win_managed` | every managed Windows PC; built with `children`, never by repeating hosts; carries the connection settings; default target of the playbooks and `run_tasks` |
| Fixture | `samba_dc` | school only: dc01 again, for `tests/samba_dc*.yaml` |

`win_managed` children: the lab groups in `school`; `teachers` + `students` in a
one-lab inventory; in a classroom inventory it lists the ready PCs directly (a PC left
out has no connection settings and is treated as POSIX). Old name `lab_win`: playbooks
and MCP tools fall back to it when `win_managed` is missing. No version groups (the
old `windows11` moved to `group_vars/win_managed`) unless a play needs one. A child
group's variables win over its parents'.

## `group_vars/all/vars.yaml`

```yaml
ansible_user: maint
ansible_password: "{{ ansible_vault_password }}"
ansible_become_password: "{{ ansible_vault_become_password }}"
ansible_domain: "<domain>"
ansible_subnet: <lab subnet>
ansible_broadcast: <broadcast>                   # wol
ansible_ssh_private_key_file: ~/.ssh/id_ed25519  # checked by mcp/preflight.py
ansible_ssh_pub_key_path: ~/.ssh/id_ed25519.pub  # copied to hosts (openssh) and ISO (win_iso)
ansible_ssh_common_args: >-
  -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o UpdateHostKeys=no
  -o LogLevel=ERROR -o ServerAliveInterval=15 -o ServerAliveCountMax=4
win_workman_restart_timeout: 600
win_workman_domain_name: <domain>                # domain_join; admin password in the vault
win_workman_domain_admin_user: <user>
win_workman_domain_dns_servers: [<DC address>]
```

- Keep `ServerAliveInterval`/`ServerAliveCountMax` everywhere: a Windows host rebooting
  after servicing can drop the connection without closing it, and the run would hang.
- `ansible_ssh_pub_key_path` must be the `.pub` file: it is written to every PC.
- `win_workman_restart_timeout` is the wait after the reboot only (raise for slow boots
  after updates); the shutdown has `win_workman_restart_shutdown_timeout`, stuck
  servicing `win_workman_restart_stuck_minutes`.
- Secrets only in the vault: referenced (`{{ ansible_vault_password }}`) or defined
  there (`win_workman_domain_admin_password`). Skill **win-edulab-vault**.

## Adding

- **Host**: one entry under its role group (`ansible_host`, `ansible_mac`), plus its lab
  group where the inventory has them; `win_managed` follows via `children`.
  `host_vars/<HOST>.yaml` only for overrides.
- **Inventory**: copy `school` (minus `test_vms.yaml`, `samba_dc`, `libvirt_domain`),
  set real addresses and MACs, adapt `group_vars/all/vars.yaml`, create the vault.
  Setup steps: `docs/installation.md`.
