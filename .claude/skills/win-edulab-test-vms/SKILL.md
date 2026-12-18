---
name: win-edulab-test-vms
description: Test VMs (QEMU/KVM) — memory check, unattended builds (tests/vm_build_windows.yaml, vm_build_dc.yaml), stalled builds, tests/virsh.yaml start/revert/shutdown, baseline and snapshots, evaluation expiry
---

# Test VMs — build and lifecycle

Test VMs = hosts of `inventories/school` with `libvirt_domain` (`dc01`, `teacher`,
`student01`). Reference (host packages, inventory fields, build steps, known behaviour,
licence, manual fallback): `docs/test-vms.md`. This workstation's machines, ISOs, other
projects' VMs, VM state and standing permissions: `CLAUDE.local.md`, read first.

When a VM disagrees with the inventory, fix or rebuild the VM, not the inventory.

## Before starting any VM: resources

```bash
free -m; virsh -c qemu:///system list
virsh -c qemu:///system dominfo <domain> | grep -Ei 'memor|cpu'
```

Running VMs + the ones to start must fit `available` (Windows 4 GiB, DC 2 GiB);
otherwise start fewer and say so. Shut down what you started.

## Building

Ask before building or passing `-e rebuild=true` (destroys disk, NVRAM, TPM,
snapshots). Both playbooks stop if the domain exists and check free memory. In the
background (`CLAUDE.md` §3):

```bash
ansible-playbook tests/vm_build_windows.yaml -e vm=teacher > logs/<stamp>-vm_build_teacher.log 2>&1; touch logs/<stamp>-vm_build_teacher.log.done   # 20-40 min
ansible-playbook tests/vm_build_dc.yaml > logs/<stamp>-vm_build_dc01.log 2>&1; touch logs/<stamp>-vm_build_dc01.log.done                      # ~10 min
```

- Never start parallel builds together: while one uploads a volume, `virt-install` of
  another fails with "pool 'default' has asynchronous jobs running". Start the next once
  the previous reached "Wait for the first phase" (Windows) or created its domain (DC).
- After a build, write the date and the reported evaluation end in `CLAUDE.local.md`.
- DC: the domain is *not* provisioned; `tests/samba_dc_build.yaml` / `tests/samba_dc.yaml`
  do it from `baseline` (`lineadicomando.samba_dc` from `tests/requirements.yaml`; or the
  samba-dc MCP server, `CLAUDE.md` §2). Its guest agent runs commands as root when the
  network is broken: `virsh qemu-agent-command <domain> '{"execute":"guest-exec",...}'`.
- Another project: `-i <its inventory>`; `docs/test-vms.md`, **From another project**.

### When a build stalls

Look first: `tools/vm/vmgui.py <host> shot`, read the PNG (**win-edulab-vm-gui**; the
Debian installer is a text console, readable the same way).

| Screen / symptom | Cause | What to do |
|---|---|---|
| UEFI shell or "No bootable device" | Enter not received in time | `virsh destroy`, rerun with `rebuild=true` (ask) |
| Setup asks for language or disk | answer file not found or rejected | second CD attached? (`virsh domblklist`); an XML typo makes Setup ignore it |
| "This PC can't run Windows 11" | TPM or Secure Boot missing | `<tpm>` and firmware features in `virsh dumpxml` |
| OOBE page waiting for input | a page `autounattend.xml.j2` does not hide | finish it with vmgui, note it, extend the template |
| Desktop, port 22 closed | `setup.ps1` failed | `C:\Windows\Temp\edulab-setup.log` (vmgui: Win+R, `notepad <path>`) |
| Port 22 on the DHCP address only | static IP step failed | same log; `Get-NetIPAddress` |
| Debian installer stops on a question | the preseed lacks that answer | screenshot, extend `tests/vm_build/preseed.cfg.j2` |

Automation keeps failing: `docs/test-vms.md`, **Manual fallback**, guiding the user.

## Lifecycle: tests/virsh.yaml

```bash
ansible-playbook tests/virsh.yaml -e '{"vm":["teacher"],"cmd":"snapshot-revert","snapshot":"baseline"}'
ansible-playbook tests/virsh.yaml -e vm=teacher,student01 -e cmd=start
```

- `vm`: inventory hosts or groups, a list or a comma-separated string; each host needs
  `libvirt_domain`. `cmd`: `snapshot-revert` (needs `snapshot`), `start`, `shutdown`,
  `reboot`, `reset`. Starts inactive libvirt networks first. No sudo.
- `snapshot-revert` discards the current state: ask first, unless the user asked for a
  test that starts from `baseline`.
- A revert leaves the VM off: wake it with `playbooks/wol.yaml -e target_hosts=<host>`
  (needs `virsh_wakeonlan`) or `cmd=start`, then `openssh-harden` before key-based SSH.
- **Shut down** a Windows VM over SSH (`shutdown` task with `run_tasks`, or
  `shutdown.exe /s /f /t 3` via `run_powershell`), not ACPI `cmd=shutdown`, which it may
  ignore. Domain tests: Windows VMs first, **the DC last**. Other quirks:
  `docs/test-vms.md`, **Known behaviour**; SSH down: **win-edulab-vm-gui**, *When SSH
  does not answer*.

## Snapshots

- `baseline`: clean OS, the inventory account, SSH; shut off; taken by the build.
- An experiment outside a test playbook: snapshot first, revert at the end, delete it.
  Take it shut off (SSH shutdown, wait for `terminato`, then `virsh
  snapshot-create-as`): after an ignored ACPI shutdown it would capture a half-shut guest.
- Layered snapshots across VMs (DC provisioned + Windows joined) are reverted together:
  Windows rotates its machine account password, and a DC reverted alone rejects it.

## Evaluation licence

90 days from installation; the build reports the end date. Near it, rebuild from a fresh
ISO (`rebuild=true`, ask) rather than rearm (`docs/test-vms.md`, **Licensing**).
