# Test VMs (QEMU/KVM)

The playbooks in [`tests/`](../tests/README.md) run against local libvirt VMs: they
revert a VM to its `baseline` snapshot, wake it, then apply the role under test. Agent
procedures: skills `win-edulab-test-vms` (lifecycle) and `win-edulab-vm-gui` (console).

---

## Licensing

The project is open, experimental and non-commercial; the test VMs still run only on
software you are entitled to use. **This repository never ships Windows images, product
keys or activation workarounds.**

### Windows 11 Enterprise Evaluation

- Product page: [microsoft.com/evalcenter/evaluate-windows-11-enterprise](https://www.microsoft.com/en-us/evalcenter/evaluate-windows-11-enterprise)
  ([IT](https://www.microsoft.com/it-it/evalcenter/evaluate-windows-11-enterprise))
- Download: [microsoft.com/evalcenter/download-windows-11-enterprise](https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise)
  ([IT](https://www.microsoft.com/it-it/evalcenter/download-windows-11-enterprise))

Full product, **90 days**, no product key. The governing clause (Windows license terms,
*Limited rights versions*):

> **Evaluation.** For evaluation (or test or demonstration) use, you may not
> sell the software, use it in a live operating environment, or use it after the
> evaluation period.

- **In scope**: disposable targets that validate roles and playbooks before real
  hardware; no user served, no service run.
- **Out of scope**: promoting a VM to a working machine, a demo box left running for an
  audience, any server: a live operating environment.
- **At expiry** (black wallpaper, "not genuine", hourly shutdown) rebuild from a freshly
  downloaded ISO. Reverts reset the test state within the period; they do not keep an
  expired image alive. `slmgr /dlv` shows days and rearms left; `slmgr /rearm` is the
  stock Windows mechanism.

> **Fidelity:** the VMs run Windows 11 **Enterprise**, real labs run **Pro**. Package
> installs, Veyon and SEB behave the same; Enterprise-only policies, AppLocker and some
> Windows Update defaults do not.

### Debian 13 (domain controller)

Standard netinst image from [debian.org/distrib](https://www.debian.org/distrib/): free
software, no evaluation window.

---

## Host prerequisites

Linux control node with libvirt (not WSL2). Windows 11 needs UEFI Secure Boot and TPM
2.0, hence the firmware and swtpm packages:

```bash
# Fedora
sudo dnf install -y qemu-kvm libvirt virt-install virt-manager edk2-ovmf swtpm swtpm-tools \
                    xorriso openssl ImageMagick

# Debian / Ubuntu
sudo apt install -y qemu-system-x86 libvirt-daemon-system libvirt-clients \
                    virtinst virt-manager ovmf swtpm swtpm-tools xorriso openssl imagemagick
```

- The VMs live on `qemu:///system` (`test_vm_libvirt_uri`). The user needs the `libvirt`
  group, not sudo: `sudo systemctl enable --now libvirtd; sudo usermod -aG libvirt "$USER"`,
  then log in again.
- Build playbooks: `virt-install`, `xorriso` (Windows answer ISO), `openssl` (Debian
  password hash), Internet access for the guests.
- `tools/vm/vmgui.py`: `virsh`, ImageMagick 7 (`magick`, to convert screenshots), and
  PyYAML in the `python3` that runs it (for `vault`).

### Wake-on-LAN for libvirt domains

The tests wake VMs with `playbooks/wol.yaml`, exactly as on real PCs. A libvirt domain
has no firmware listening, so the host runs
[**virsh_wakeonlan**](https://github.com/lineadicomando/virsh_wakeonlan): a systemd
service that matches the packet's MAC to a defined domain and `virsh start`s it.

```bash
git clone https://github.com/lineadicomando/virsh_wakeonlan.git
cd virsh_wakeonlan && sudo make install
systemctl status virsh_wakeonlan.service
```

It listens on UDP `7`, `9`, `40000`; with firewalld open them in the zone of the libvirt
bridge (normally `libvirt`):

```bash
sudo firewall-cmd --get-zone-of-interface=virbr0
sudo firewall-cmd --zone=<zone> --add-port={7,9,40000}/udp --permanent
sudo firewall-cmd --reload
```

Without it the tests still revert, but the wake step waits 300 s on port 22 and fails
unless the VM is started by hand (`tests/virsh.yaml -e cmd=start`).

### Two channels: SSH and the console

Both are ordinary ways to test and develop on a running VM; a test is complete when its
effect is verified where it shows (skill `win-edulab-vm-gui`):

- **SSH**: `run_tasks`, `run_powershell`, test playbooks; automation and assertions as
  the inventory account, no desktop.
- **Console**: `tools/vm/vmgui.py <host>` (screenshots, keys, mouse via `virsh
  screenshot`, `virsh send-key`, QMP), nothing installed in the guest; graphical logon,
  a user's session, any VM state, SSH down included.

---

## Network and addressing

libvirt `default` NAT network `192.168.122.0/24`; the gateway `192.168.122.1` is also DNS
forwarder and NTP source (`inventories/school/group_vars/all/`).

| Host | Domain (`libvirt_domain`) | Address | OS |
|---|---|---|---|
| `dc01` | `win_edulab-samba-dc` | `.20` | Debian 13, Samba AD DC (group `samba_dc`) |
| `teacher` | `win_edulab-teacher` | `.21` | Windows 11 (`win_managed`) |
| `student01` | `win_edulab-student01` | `.22` | Windows 11 (`win_managed`) |

Everything describing a VM is in the inventory, read by the build playbooks,
`tests/virsh.yaml` and `vmgui.py`:

| Field | Where |
|---|---|
| `libvirt_domain`, `ansible_host`, `ansible_mac` | `hosts.yaml`, per host |
| `test_vm_*` (URI, network, pool, gateway, DNS, sizes, locale, timezone, optional `test_vm_openssh_msi`) | `group_vars/all/test_vms.yaml` |
| `ansible_user`, `ansible_password` (= `ansible_vault_password`), `ansible_subnet` | `group_vars/all/vars.yaml`, `vault.yaml` |
| `ansible_connection`, `ansible_shell_type`, `ansible_remote_tmp` | `group_vars/win_managed/vars.yaml` |
| `samba_dc_build_*` (DC address, interface, FQDN) | `group_vars/samba_dc/vars.yaml` |
| `test_vm_win11_iso`, `test_vm_debian_iso` | `local/test_vms.yaml` (untracked) or `-e` |

Renaming a VM or changing its address means editing the inventory and rebuilding.
Addresses are **static in each guest**, below the DHCP range (`.100`-`.200`). The MAC
matters: `wol` sends to `ansible_mac`, and `virsh_wakeonlan` starts the domain whose NIC
carries it; VMs of other projects on the same network need their own address and MAC.

---

## Building the VMs

`local/test_vms.yaml`, loaded by both playbooks when present:

```yaml
---
test_vm_win11_iso: /path/to/Win11_Enterprise_Eval.iso
test_vm_debian_iso: /path/to/debian-13-amd64-netinst.iso
```

Both playbooks stop if the domain exists; `-e rebuild=true` destroys it first with its
disks, NVRAM, TPM (Windows) and snapshot metadata (`virsh undefine --storage <its disks>`:
`--remove-all-storage` would also delete an ISO attached from a pool). Both check
`MemAvailable` against the memory of the VMs to build (Windows: the sum over the play).
Run them in the background with output in `logs/`.

### Windows: `tests/vm_build_windows.yaml` (20-40 min)

```bash
ansible-playbook tests/vm_build_windows.yaml -e vm=teacher    # a host or a group (win_managed)
```

The host must be in `win_managed` and have `libvirt_domain`. Steps:

1. Renders `tests/vm_build/autounattend.xml.j2` and `setup.ps1.j2` in a private `/tmp`
   directory, packs them with `xorriso` and uploads the ISO to the pool as
   `<domain>-unattend.iso` (it holds the password: never in the work tree).
2. `virt-install`: q35, UEFI Secure Boot with Microsoft keys, TPM 2.0 (crb), SMM, SATA
   disk, e1000e NIC with the inventory MAC (in-box drivers, no virtio ISO), QXL, USB
   tablet, evaluation ISO and answer ISO as CD-ROMs.
3. Presses Enter at "boot from CD or DVD" for ~15 s only (later Setup's Cancel has the
   focus).
4. Setup unattended: disk 0 wiped (EFI, MSR, Windows), image index 1, computer name =
   inventory host (upper case, 15 chars), `test_vm_win_*` locale and keyboard (Italian),
   OOBE hidden, local administrator `ansible_user`, one autologon.
5. `setup.ps1` at that logon (log `C:\Windows\Temp\edulab-setup.log`, marker `.done` or
   `.failed`): OpenSSH Server (capability, or the MSI of `test_vm_openssh_msi`),
   PowerShell as `DefaultShell`, firewall rule for 22; `ansible_remote_tmp` with the
   SYSTEM/Administrators ACL; no standby, no hibernation; autologon cleared;
   `ansible_user` password never expires (else SSH refuses it after 42 days, on every
   revert); network profile Private; static address, gateway and DNS.
6. Waits for SSH, fails on a missing `.done`, reports when the evaluation ends,
   `shutdown.exe /s /t 5 /f` (repeating ACPI shutdown every minute until `shut off`),
   ejects the media, deletes the answer volume, takes `baseline`.

### Domain controller: `tests/vm_build_dc.yaml` (~10 min)

```bash
ansible-playbook tests/vm_build_dc.yaml    # the samba_dc group (-e vm=<host> otherwise)
```

Debian 13 netinst with `tests/vm_build/preseed.cfg.j2` injected in the initrd: static
address, host name from `samba_dc_build_fqdn`, `ansible_user` with sudo (password hashed
with `openssl passwd -6`), no root login, SSH, `sudo`, `python3`, `qemu-guest-agent`;
virtio disk and NIC (`enp1s0`, asserted equal to `samba_dc_build_ifname`). Then it
prepares what `samba_dc_build` expects:

- the static stanza moves to `/etc/network/interfaces.d/<iface>` with the exact content
  the role writes (two stanzas for one interface collide at the role's `ifup`);
- `/etc/resolv.conf` names a nameserver (the role runs `apt` before rewriting it).

It reboots once to check the address, shuts down, ejects the media, takes `baseline`.
The domain is provisioned later by `tests/samba_dc_build.yaml` / `tests/samba_dc.yaml`,
which need `lineadicomando.samba_dc` ([`tests/README.md`](../tests/README.md#the-test-domain-controller)).

### From another project

The build playbooks, `tests/virsh.yaml` and `vmgui.py` take any inventory:

```bash
ansible-playbook -i /path/to/other/inventory.yaml tests/vm_build_windows.yaml -e vm=<host>
tools/vm/vmgui.py --inventory /path/to/other/inventory.yaml <host> shot
```

That inventory needs, per host, `libvirt_domain`, `ansible_host`, `ansible_mac`,
membership of `win_managed`; and `ansible_user`, `ansible_password`, `ansible_subnet`, the
`test_vm_*` variables of `group_vars/all/test_vms.yaml` and `test_vm_win11_iso`. Keep the
connection settings (`ansible_connection: ssh`, `ansible_shell_type: powershell`, the
password) under `win_managed`, not `all`: the playbooks also run plays on `localhost`.
The password may come from that project's `.env` with
`lookup('ansible.builtin.ini', 'KEY', type='properties', file=...)`; `vmgui.py ... secret
<file> KEY` types it (`vault` works only with an inventory under `inventories/`).

---

## The `baseline` snapshot

Taken by the build playbooks with the VM **shut off**: clean OS, the inventory account,
SSH, nothing else. A revert therefore leaves the VM off, and the tests wake it with
`wol` through `virsh_wakeonlan`, the same sequence as on real PCs. Without the listener:
`virsh snapshot-revert <domain> baseline --running`, or `tests/virsh.yaml -e cmd=start`.
Tests that do not revert: [`tests/README.md`](../tests/README.md#tests-1).
Rebuild rather than patch when the baseline itself must change (new Windows build,
another account) and at evaluation expiry.

The snapshot carries the whole domain XML, so a revert also restores memory and vCPUs.
To change them without a rebuild: `virsh snapshot-dumpxml --security-info <domain>
baseline > f.xml`, edit it, `virsh snapshot-delete <domain> baseline --metadata`,
`virsh snapshot-create <domain> f.xml --redefine --current` (a plain `--redefine` over
the existing snapshot is refused), then `setmaxmem`/`setmem --config`. No disk is
touched.

### Known behaviour

- **Shutdown**: a Windows VM may ignore ACPI `virsh shutdown` (lock screen, or a black
  screen still running after 10 minutes). Shut it down over SSH with the win_workman
  `shutdown` task (`run_tasks`; waits until the host is off, 30 s notice by default), or
  `shutdown.exe /s /f /t 3` via `run_powershell`. Wait for `shut off` (`terminato` in
  Italian) before starting the next VM; `virsh destroy` only as a last resort.
- **Domain-joined VMs: shut the DC down last.** The DC is their only DNS server: with it
  off, `sshd` accepts the connection but sends no banner (`Connection timed out during
  banner exchange`). If the DC is already off, start it again, or use the console
  (`Stop-Computer -Force`).
- **Expected slowness, not bugs**: TiWorker busy for a long time after a revert
  (`wait_installer` ignores it, `restart` waits for idle servicing on purpose); 10-20 s
  per `win_powershell` task on domain-joined VMs; a first domain logon about 5 min.
- **After a revert** the guest clock may be an hour behind: compare durations, not host
  times.
- **Right after a start** SSH may answer, then drop for a minute (`Connection timed out`,
  `#< CLIXML`): wait and rerun.
- **SSH unreachable, VM running**: diagnose from the console as `maint` before any
  `virsh destroy`: skill `win-edulab-vm-gui`, **When SSH does not answer**.
- **A blank or locked screen**: `vmgui.py <vm> move X Y` wakes it; on the lock screen any
  key shows the password field.
- **A VM that stays off after a wake**: `ip link show virbr0`; the zone of virbr0 must be
  `libvirt` (`sudo firewall-cmd --zone=libvirt --add-interface=virbr0 --permanent`);
  `journalctl -u virsh_wakeonlan.service`. `tcpdump` on virbr0 does not show the packet
  even when it arrives. `tests/virsh.yaml` starts an inactive libvirt network itself.
- **Snapshots**: on a shut-off qcow2 domain `virsh snapshot-create-as` makes internal
  snapshots; external ones are removed with `snapshot-delete --metadata`. Undefine with
  `--storage <disk target>`, not `--remove-all-storage` (see [Building](#building-the-vms)).
- **Reading a baseline without reverting**: `sudo qemu-nbd --read-only
  --connect=/dev/nbd0 <disk>.qcow2`, mount read-only, read, disconnect.

---

## Manual fallback

If an unattended build stops on a screen the answer file does not handle (a new OOBE
page, say), look at it (`virt-viewer` or `vmgui.py <host> shot`) and finish by hand.

### Windows

```bash
virt-install \
  --name win_edulab-teacher \
  --osinfo win11 \
  --memory 4096 --vcpus 2 --cpu host-passthrough \
  --machine q35 --features smm.state=on \
  --boot uefi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=yes,firmware.feature1.name=enrolled-keys,firmware.feature1.enabled=yes \
  --tpm backend.type=emulator,backend.version=2.0,model=tpm-crb \
  --disk size=128,format=qcow2,bus=sata \
  --network network=default,mac=52:54:00:ed:1a:21,model=e1000e \
  --cdrom /path/to/Win11_Enterprise_Eval.iso \
  --graphics spice --video qxl --input tablet,bus=usb
```

1. At OOBE choose **Sign-in options** → **Domain join instead** to get a local account,
   named `ansible_user`, with the vault password.
2. Prepare the host as in
   [Preparing the Managed Hosts](installation.md#preparing-the-managed-hosts-windows-11-pro)
   (OpenSSH Server, PowerShell as `DefaultShell`, port 22), and set the account's
   password to never expire.
3. Static IP of the inventory, `/24`, gateway and DNS `192.168.122.1`, computer name.
4. `ansible teacher -m ansible.windows.win_ping`, shut down, then
   `virsh snapshot-create-as win_edulab-teacher baseline --description "..."`.

### Debian

Netinst with SSH server and no desktop, `ansible_user` with sudo, the inventory address;
then the two fixes above (stanza in `/etc/network/interfaces.d/enp1s0`, nameserver in
`/etc/resolv.conf`) and a shut-off `baseline`.
