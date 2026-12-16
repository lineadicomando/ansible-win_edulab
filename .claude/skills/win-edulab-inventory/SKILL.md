---
name: win-edulab-inventory
description: Use when reading, writing, or debugging inventory files for this project — covers multi-lab layout, group hierarchy, host_vars, group_vars split, and file naming conventions
---

# Inventories — win-edulab project

## Conventions

- All YAML files use the **`.yaml`** extension (never `.yml`)
- Default inventory is `inventories/school/hosts.yaml` (set in `ansible.cfg`)
- For any other lab always pass `-i inventories/<lab>/hosts.yaml` or `inventory=<lab>` via MCP

---

## Available labs

| Inventory | Description |
|-----------|-------------|
| `school`        | Default lab — local dev/test environment |
| `<site>_<lab>`  | Site inventories, one per lab (e.g. `siteA_info`, `siteA_ling`), kept by each site where its labs are operated (for example in cockpit-fleet) |
| `<site>_aule`   | Classroom PCs, not a lab: flat `aule` group, no teachers/students split, per-host `ansible_user` |

Only `school` is tracked by git; `.gitignore` excludes `inventories/*` and re-includes it.
Site inventories are never committed. A development checkout needs only `school`, plus throwaway inventories for a test.

---

## Structure of each inventory

```
inventories/<lab>/
├── hosts.yaml                          # hosts and groups
├── group_vars/
│   ├── all/
│   │   ├── vars.yaml                   # plaintext variables (shared across all hosts)
│   │   ├── vault.yaml                  # secrets encrypted with Ansible Vault
│   │   └── test_vms.yaml               # school only: test VM build settings
│   ├── teachers/
│   │   └── vars.yaml                   # variables specific to teacher PCs
│   ├── students/
│   │   └── vars.yaml                   # variables specific to student PCs
│   ├── win_managed/
│   │   └── vars.yaml                   # SSH/PowerShell connection settings for the Windows PCs
│   └── samba_dc/vars.yaml              # school only: the test DC fixture
└── host_vars/
    └── <HOSTNAME>.yaml                 # per-host overrides (school: dc01.yaml)
```

---

## Group hierarchy in hosts.yaml

```yaml
all:
  children:
    servers:          # Linux servers (dc01)
    teachers:         # teacher PC(s)
    students:         # student PCs
    lab_cad:          # vertical: the PCs of the CAD lab, listed directly
    lab_coding:       # vertical: the PCs of the coding lab, listed directly
    win_managed:      # transversal: every managed Windows PC, built from other groups
    samba_dc:         # school only: the test DC again (dc01), for tests/samba_dc*.yaml
```

Three kinds of group, each answering a different question:

- **Role** (`servers`, `teachers`, `students`) — what the machine is. Hosts are declared
  here, once, with `ansible_host` and `ansible_mac`.
- **Vertical** (`lab_cad`, `lab_coding`) — which lab the PC sits in. They list hosts
  directly; real labs rarely share machines.
- **Transversal** (`win_managed`) — every Windows PC that Ansible manages, wherever it
  sits: a lab, a classroom, an office. Built with `children`, never by repeating hosts. It
  carries the connection settings and is the default target of the playbooks and of
  `run_tasks`. It was called `lab_win` until the project reached PCs outside the labs;
  playbooks and MCP tools still fall back to that name in an inventory that lacks
  `win_managed`.

`school` builds `win_managed` from the labs:

```yaml
win_managed:
  children:
    lab_cad:
    lab_coding:
```

The site inventories hold one lab each, so they have no vertical groups and build it
from the roles:

```yaml
win_managed:
  children:
    teachers:
    students:
```

A classroom inventory (`<site>_aule`) holds classroom PCs, not a lab: no roles, and `win_managed` lists directly
the PCs that are ready for Ansible. A PC left out of it has no connection settings and is
treated as a POSIX host. There is no `windows11` group any more: its variables moved to
`group_vars/win_managed`. Add a version group only where a play really needs one.

Variables set on a child group win over those of its parents, so `teachers`/`students`
(or the lab groups) override `win_managed` on a clash.

---

## Required variables per host

Defined in `group_vars/all/vars.yaml`:

```yaml
ansible_user: maint
ansible_password: "{{ ansible_vault_password }}"
ansible_become_password: "{{ ansible_vault_become_password }}"
ansible_domain: "<domain>"
ansible_subnet: <lab subnet>
ansible_broadcast: <broadcast address>              # wol
ansible_ssh_private_key_file: ~/.ssh/id_ed25519      # used by ssh -i
ansible_ssh_pub_key_path: ~/.ssh/id_ed25519.pub      # written to the hosts by openssh and win_iso
ansible_ssh_common_args: "-o StrictHostKeyChecking=no ... -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
```

Keep `ServerAliveInterval`/`ServerAliveCountMax` in every inventory: a Windows host that
reboots after servicing can drop an SSH connection without closing it, and without
keepalives the controller waits on it forever. `pkg_utils` `restart` (v0.18.0) watches
the shutdown from the controller and bounds every remote command, but any other task can
still be caught by such a drop.

`win_workman_restart_timeout` is only the wait after the reboot, until the host is ready:
raise it for slow boots after updates. The shutdown has its own bound
(`win_workman_restart_shutdown_timeout`), and one held by stuck servicing fails after
`win_workman_restart_stuck_minutes`.

Keep the two key variables apart: `ansible_ssh_pub_key_path` is copied into
`administrators_authorized_keys` on the hosts (role `openssh`) and into the
installation ISO (role `win_iso`). Pointing it at the private key, or passing the
key with `-i` in `ansible_ssh_common_args`, puts the private key on every PC.

Sensitive values are always in the vault, never in plaintext in `vars.yaml`: referenced
from it (`ansible_password: "{{ ansible_vault_password }}"`) or defined there directly
(`win_workman_domain_admin_password`).

---

## Group-specific variables

`group_vars/teachers/vars.yaml`:
```yaml
win_workman_veyon_master: true
win_workman_veyon_labs:
  - win_managed
```

`group_vars/students/vars.yaml`:
```yaml
win_workman_veyon_master: false
```

---

## Adding a new host

1. Add it to `hosts.yaml` in the right group with `ansible_host` and `ansible_mac`
2. In an inventory with vertical groups, name it in its lab group too. `win_managed` picks it up through `children`
3. If needed, create `host_vars/<HOSTNAME>.yaml` for host-specific overrides

```yaml
# hosts.yaml — example: adding a student
students:
  hosts:
    student03:
      ansible_host: <IP in the lab subnet>   # see ansible_subnet in group_vars/all
      ansible_mac: <NIC MAC, needed by wol>
lab_coding:           # only where the inventory has lab groups
  hosts:
    student03:
```

---

## Adding a new inventory (new lab)

Copy the structure from an existing inventory and adapt:
1. `hosts.yaml` — real IPs and MACs for the machines
2. `group_vars/all/vars.yaml` — lab-specific variables (e.g. browser URL)
3. `group_vars/all/vault.yaml` — encrypt passwords with `ansible-vault encrypt <file>`

See the **win-edulab-vault** skill for secret management.
