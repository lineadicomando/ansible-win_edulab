---
name: win-edulab-vault
description: Use when adding, editing, or troubleshooting Ansible Vault secrets in this project — covers vault file location, password file, naming conventions, and encrypt/decrypt commands
---

# Ansible Vault — win-edulab

- One vault per inventory: `inventories/<name>/group_vars/all/vault.yaml` (gitignored;
  template `vault.yaml.example` beside it, tracked for `school`).
- Password file `.ansible-vault-pass.txt` at the project root (gitignored), set by
  `ansible.cfg` `vault_password_file`: no `--vault-password-file` needed.
- Secrets only in the vault, never in `vars.yaml`.

## Variables

| In the vault | Used as |
|---|---|
| `ansible_vault_password` | `ansible_password: "{{ ansible_vault_password }}"` (vars.yaml) |
| `ansible_vault_become_password` | `ansible_become_password` |
| `ansible_vault_<name>` | any other connection secret, referenced from vars.yaml |
| `win_workman_domain_admin_password` | defined under its role variable name; only for PCs that join a domain |

## Commands

```bash
ansible-vault view    inventories/<name>/group_vars/all/vault.yaml
ansible-vault edit    inventories/<name>/group_vars/all/vault.yaml
ansible-vault encrypt inventories/<name>/group_vars/all/vault.yaml   # after cp vault.yaml.example vault.yaml and filling it
ansible-vault create  inventories/<name>/group_vars/all/vault.yaml   # no example to copy
```

New inventory: copy the example, fill it, encrypt it. Details: `docs/installation.md`.

## Preflight (`mcp/preflight.py`, before `run_playbook`/`run_powershell`)

Refuses the run when a `vault.yaml.example` has no `vault.yaml` beside it, or when the
inventory holds a vault-encrypted file and the password file is unset or missing. It
does **not** check that `vault.yaml` is encrypted or decrypts it.

## Troubleshooting

| Problem | Cause / fix |
|---|---|
| `Decryption failed` | wrong or missing `.ansible-vault-pass.txt` |
| Variable empty or undefined | `vault.yaml` missing or wrong content: `ansible-vault view` |
| `vault.yaml` left in plaintext | `ansible-vault encrypt` it; never force-add it to git |
