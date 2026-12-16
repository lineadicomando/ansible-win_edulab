# Installation and Initial Setup

Requirements and steps to set up a control node and start managing a lab with Ansible.

## Requirements

### Control node

- **Linux** (reference: Debian 13, Fedora, or another current distribution). Windows only
  through WSL2, for compatibility and without the test VMs: see
  [Preparing the Control Node](#preparing-the-control-node).
- **ansible-core >= 2.20** (what the win_workman roles declare), **Git**
- **Python >= 3.12** (ansible-core 2.20; the MCP servers need >= 3.11)
- **sshpass**, when the managed hosts are reached with a password
- An **SSH key** (`ansible_ssh_private_key_file` / `ansible_ssh_pub_key_path` in
  `inventories/school/group_vars/all/vars.yaml`, default `~/.ssh/id_ed25519`; create it
  with `ssh-keygen -t ed25519` if missing)
- **QEMU/KVM with libvirt**: optional, required by the test playbooks in `tests/`

### Managed hosts

- **Windows 11 Pro** (preparation below)
- **Debian 13** for a Samba domain controller, if any

---

## Preparing the Control Node

The machine Ansible runs from; the MCP servers and the test VMs live there too.

### Linux (reference platform)

1. Base packages and Ansible from PyPI with `pipx` (distribution packages are usually
   older than 2.20):

   ```bash
   sudo apt update && sudo apt install -y git python3 python3-pip python3-venv sshpass pipx   # Debian/Ubuntu
   sudo dnf install -y git python3 python3-pip sshpass pipx                                    # Fedora

   pipx install --include-deps ansible
   ansible --version   # core 2.20 or newer
   ```

2. Test VMs (optional): packages, `libvirt` group, the `virsh_wakeonlan` listener, ISOs
   and licence terms in [Test VMs](test-vms.md#host-prerequisites); the tests in
   [`tests/README.md`](../tests/README.md).
3. MCP servers for Claude Code (optional): [MCP](mcp.md) (Python dependencies,
   `.mcp.json` from `.mcp.json.example`).

### Windows 11 via WSL2 (compatibility)

Ansible runs in a Linux distribution under WSL2; the test VMs are not available there.
WSL2 needs hardware virtualization enabled in the firmware (nested virtualization if the
control node is itself a VM). Install WSL and the distribution in two steps, with a
restart in between: a single `wsl --install` interrupted by the restart may never
register the distribution.

#### 1. Install WSL

PowerShell **as Administrator**:

```powershell
wsl --install --no-distribution
Restart-Computer
```

<details>
<summary>If <code>wsl --install</code> only replies that WSL is not installed</summary>

The stub `wsl.exe` cannot download WSL in some contexts (remote SSH session, no
Microsoft Store). Install the package from its GitHub release instead:

```powershell
Enable-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform -All -NoRestart
$rel = Invoke-RestMethod https://api.github.com/repos/microsoft/WSL/releases/latest
$msi = "$env:TEMP\wsl.x64.msi"
Invoke-WebRequest -UseBasicParsing -OutFile $msi `
    -Uri ($rel.assets | Where-Object name -like '*.x64.msi').browser_download_url
Start-Process msiexec.exe -ArgumentList "/i `"$msi`" /qn /norestart" -Wait
Restart-Computer
```

</details>

After the restart: `wsl --version`, `wsl --status` (default version 2).

#### 2. Install Ubuntu

A regular PowerShell, as the Windows account that will run Ansible (distributions are
registered per user). **Ubuntu 24.04 or newer**: 22.04 ships Python 3.10.

```powershell
wsl --install -d Ubuntu-24.04 --no-launch
wsl --list --verbose                         # Ubuntu-24.04 ... Stopped  2
```

#### 3. Create the Linux user

`--no-launch` leaves only `root`. Create a user (`ansible` here) and make it the default:

```powershell
wsl -d Ubuntu-24.04 -u root --exec useradd -m -s /bin/bash -G sudo ansible
wsl -d Ubuntu-24.04 -u root --exec passwd ansible
wsl --manage Ubuntu-24.04 --set-default-user ansible
wsl --terminate Ubuntu-24.04
```

> Keep commands passed from PowerShell plain: Windows PowerShell 5.1 mangles quotes and
> backslashes, and without `--exec` the Linux shell expands `$` again.

#### 4. Install Ansible

`wsl -d Ubuntu-24.04 --cd ~`, then:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git python3-pip python3-venv sshpass pipx
pipx install --include-deps ansible
exit   # ~/.local/bin enters PATH at the next login
```

Open the shell again and check `ansible --version` (core 2.20 or newer). Clone the
repository inside the Linux file system (`~/...`), not under `/mnt/c/`: much faster.

If Ubuntu is missing from the Start menu (not needed: `wsl -d Ubuntu-24.04` opens the
same shell), `wsl --version` saying "not installed" means step 1 did not complete, `wsl
--list --verbose` saying "no installed distributions" means rerun step 2.

---

## Preparing the Managed Hosts (Windows 11 Pro)

From an administrator PowerShell on each PC:

1. A local administrator account for Ansible, `maint` by default (`ansible_user`), not a
   Microsoft account; its password is `ansible_vault_password` of the vault.
2. OpenSSH Server, started automatically, with PowerShell as its shell:

   ```powershell
   Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
   Set-Service -Name sshd -StartupType Automatic
   Start-Service sshd
   New-ItemProperty -Path "HKLM:\SOFTWARE\OpenSSH" -Name DefaultShell -PropertyType String -Force `
       -Value "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
   ```

3. Port 22 open: the capability creates the firewall rule "OpenSSH SSH Server (sshd)".

The test VMs get the same through `tests/vm_build/setup.ps1.j2` ([Test VMs](test-vms.md)).

---

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/lineadicomando/ansible-win_edulab.git
cd ansible-win_edulab
```

### 2. Vault password file and vault

`ansible.cfg` reads the vault password from `.ansible-vault-pass.txt` (gitignored):

```bash
$EDITOR .ansible-vault-pass.txt && chmod 600 .ansible-vault-pass.txt
cp inventories/school/group_vars/all/vault.yaml.example inventories/school/group_vars/all/vault.yaml
$EDITOR inventories/school/group_vars/all/vault.yaml
ansible-vault encrypt inventories/school/group_vars/all/vault.yaml   # later: ansible-vault edit
```

| Variable | Description |
|---|---|
| `ansible_vault_password` | SSH password of `ansible_user` (`maint`) |
| `ansible_vault_become_password` | sudo password (usually the same) |
| `win_workman_domain_admin_password` | domain account that joins the PCs (AD only) |

### 3. Install the collections

```bash
ansible-galaxy collection install -r requirements.yaml -p .         # win_workman, at the pinned tag
ansible-galaxy collection install -r tests/requirements.yaml -p .   # domain tests only (Samba DC)
```

They land in `./ansible_collections/` (gitignored). `ansible-galaxy` skips a collection
already present: after a pin changes, add `--force`.

### 4. Customize the inventory

Edit `inventories/school/hosts.yaml` with the lab's machines. Group names matter: each
playbook has a default group.

```yaml
all:
  children:
    servers:
      hosts:
        dc01:                            # the AD domain controller, if any
          ansible_host: <DC-IP>
    teachers:
      hosts:
        teacher:
          ansible_host: <teacher-IP>
          ansible_mac: <teacher-MAC>     # used by Wake-on-LAN
    students:
      hosts:
        student01:
          ansible_host: <student1-IP>
          ansible_mac: <student1-MAC>
    lab_cad:         # one group per lab, listing its PCs directly
      hosts: { teacher:, student01: }
    win_managed:     # every managed Windows PC: default target of many playbooks,
      children:      # and holder of the SSH/PowerShell connection settings
        lab_cad:
```

Each host is declared once, with its address, under `servers`, `teachers` or `students`;
lab groups only name PCs, and `win_managed` is built from the labs (a single-lab
inventory may build it from `teachers` and `students`). The old name `lab_win` is still
used as a fallback when an inventory has no `win_managed`. Inventory layout: skill
`win-edulab-inventory`.

Then set the SSH key path and collection settings in
`inventories/school/group_vars/all/vars.yaml`.

> **Security:** `ansible_ssh_common_args` disables host key verification for an isolated
> lab network; the same file shows the strict alternative. Keep `ServerAliveInterval`
> and `ServerAliveCountMax` in any variant: they detect a connection a rebooting host
> dropped without closing.

### 5. Active Directory domain (optional)

Describe the domain with the `domain` role variables in `group_vars/all/vars.yaml` (the
password in `vault.yaml`). Any AD DC works; this project does not build one.

```yaml
win_workman_domain_name: school.internal      # DNS name of the domain
win_workman_domain_admin_user: admin          # account that joins the PCs
win_workman_domain_dns_servers:               # the DCs: set on the PCs before joining
  - <DC-IP>
```

Join the PCs with `ansible-playbook playbooks/domain_join.yaml`. A Samba AD DC on Debian:
[cockpit-samba-dc](https://github.com/lineadicomando/cockpit-samba-dc), also the
fixture of the test VMs (`tests/requirements.yaml`).
