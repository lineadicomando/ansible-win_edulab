---
name: win-edulab-inventory
description: How an inventory of a lab of ansible-win_edulab is laid out -
  the groups teachers, students and win_managed, the variables each PC needs
  (address, MAC address for Wake-on-LAN), and where the lab's own settings go.
  Read it before reading, adding or changing hosts or variables of a lab.
---

# The inventory of a lab

One inventory per lab (or per set of classroom PCs), each a tree:

```
hosts.yaml                       hosts and groups
group_vars/all/vars.yaml         settings of the whole lab: account, keys, storage, URLs
group_vars/teachers/vars.yaml    the teacher's PC (Veyon master, ...)
group_vars/students/vars.yaml    the students' PCs
group_vars/win_managed/vars.yaml how Ansible connects to the Windows PCs (SSH, PowerShell)
host_vars/<HOST>.yaml            what one PC does differently
```

## Groups

- **Role groups** say what a PC is: `teachers` and `students`. Each PC is
  declared once, in its role group, with its address and MAC address.
- **`win_managed`** is every Windows PC Ansible manages, built from the role
  groups (`children`), never by repeating hosts. The playbooks run on it by
  default, and it carries the connection settings.
- A set of classroom PCs has no teacher/student split: one flat group, and
  `win_managed` lists the PCs ready for Ansible.
- Other groups may say something the playbooks read: a licence, a set of
  software (`win_edulab_software` in a group's vars), a spare PC, a lab
  (`lab_cad`, `lab_coding`, read by the playbooks of the same name).
- An older inventory may call `win_managed` `lab_win`: the playbooks fall
  back to it. Propose the rename, do not mix the two.

```yaml
all:
  children:
    teachers:
      hosts:
        DOC:
          ansible_host: 10.0.1.100
          ansible_mac: 00:11:22:33:44:55
    students:
      hosts:
        PC01:
          ansible_host: 10.0.1.101
          ansible_mac: 00:11:22:33:44:56
    win_managed:
      children:
        teachers:
        students:
```

## What a PC needs

- `ansible_host`: its address. Fixed: the labs work by address.
- `ansible_mac`: the MAC address of its wired card, for `wol.yaml`. Without
  it the PC cannot be woken, and is maintained only when found on.
- Its account and keys come from `group_vars/all`, its passwords from the
  credentials and secret variables of Fleet, never written in the files.

## The settings of the whole lab

`group_vars/all/vars.yaml` carries what every playbook reads:

- `ansible_user`: the maintenance account (a local administrator).
- `ansible_broadcast`: the broadcast address of the lab's network, where
  `wol.yaml` sends its packets.
- `ansible_ssh_private_key_file` and `ansible_ssh_pub_key_path`: never the
  same file; the public one is written to every PC.
- `win_workman_restart_timeout`: how long a restart may take before the PC
  fails (raise it for slow boots after updates).
- `win_workman_domain_*` for `domain_join.yaml`; the admin password is a
  secret.

## The connection

`group_vars/win_managed/vars.yaml` says how Ansible reaches the PCs:
`ansible_connection: ssh`, `ansible_shell_type: powershell` and
`ansible_remote_tmp: C:\Windows\Temp\ansible`, a folder only SYSTEM and
the administrators can write (installers and repair images are copied
there: in a folder users can write, one could swap them). Without
`win_managed` a PC has no connection settings and is treated as Linux.

`ansible_ssh_common_args` (in `group_vars/all` or `group_vars/win_managed`)
must carry keepalives, next to any other `-o` option:

```yaml
ansible_ssh_common_args: >-
  -o ServerAliveInterval=15
  -o ServerAliveCountMax=4
```

A PC that restarts after updates can drop its SSH connection without closing
it; without keepalives the run waits on it forever, and every run queued
behind it on the same inventory waits too. With them the connection is closed
in about a minute and the restart goes on. When reading an inventory that
lacks them, say so and propose adding them.

## Changing an inventory

- Adding a PC: one entry in its role group, with address and MAC address;
  `win_managed` picks it up by itself.
- A setting of the whole lab goes in `group_vars/all/vars.yaml`; one of a
  role in its group's file; one of a PC in `host_vars`. A child group wins
  over its parents (`students` over `win_managed`), and Ansible does not merge
  lists: a host in two groups that both set a list gets one of them.
- Variables are named after the role that reads them, `win_workman_<role>_*`
  (see the catalog of the skill win-workman).
- No passwords, keys or tokens in these files.
