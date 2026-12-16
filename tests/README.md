# Tests

This directory contains playbooks for testing roles and configurations.
Site-specific playbooks (real AD users, lab-specific configurations) do not
belong here — they go in `local/` (gitignored). The fictitious test accounts
created by `samba_dc_users.yaml` are part of the test environment and stay here.

## Structure

Three kinds of files live here. A test (most of them) reverts its VMs to `baseline`,
wakes them, runs, and asserts every step: a green run is a passing test.

**Tools** — drive and build the VMs, assert nothing:

| File | What it does |
|---|---|
| `virsh.yaml` | VM management via virsh: `snapshot-revert`, `start`, `shutdown`, `reboot`, `reset` |
| `vm_build_windows.yaml` | Builds a Windows test VM from scratch, unattended, up to its `baseline` |
| `vm_build_dc.yaml` | Builds the Debian VM of the DC from scratch, preseeded, up to its `baseline` |
| `vm_build/` | Answer file, first-logon script and preseed templates of the two above |

**Fixtures** — the test domain, built on the VMs for the tests that need one:

| File | What it does |
|---|---|
| `requirements.yaml` | Collections needed by the domain tests only (`lineadicomando.samba_dc`) |
| `samba_dc.yaml` | The whole environment: baseline revert, Samba AD DC, test users, domain join of the Windows hosts (`-e domain_hosts=teacher` for one) |
| `samba_dc_build.yaml` | The Samba AD DC alone, from its baseline |
| `samba_dc_provision.yaml` | The `samba_dc_build` role on the DC (imported by the two above) |
| `samba_dc_users.yaml` | Domain test users and groups (imported by `samba_dc.yaml` and `samba_share.yaml`) |

**Tests**:

| File | What it tests | VMs |
|---|---|---|
| `wf_step/` | `ghost.yaml`, `run_step.yaml`: plays included by `wf_step.yaml` | — |
| `wf_step.yaml` | The shared body of the playbooks as workflow steps: hosts that do not answer, hosts that fail, `wf_tolerant`, what is passed on; `maint_lock`, `maint_unlock` and `wf_report` on top of it | one Windows |
| `deploy.yaml` | A deployment playbook (`-e pb=veyon`, `seb_classroom`, `lab_coding`, `lab_cad`) installs what it lists | `win_managed`, or `-e test_hosts=` |
| `lock.yaml` | `lock`: on/off give back notice, last username setting, logon right and user list (logon screen restarted); repeated calls, fallback users, reset; about 40 minutes | one Windows |
| `web_lock.yaml` | `web_lock`: Internet cut by address and by name, lab network and DNS kept, allowed address, names refused, firewall profiles given back | one Windows |
| `vlc_history.yaml` | `vlc-rm-history` removes only VLC's recent media, Recent shortcuts and jump list in two profiles, idempotent; `vlc-history-off/on` write `vlcrc`, Default profile included | one Windows |
| `autoshutdown.yaml` | `autoshutdown`: schedule forms, validation, off; the task fires daily and weekly, and not on other days | one to three Windows |
| `w32time.yaml` | `w32time`: Windows defaults, NTP servers in client mode, idempotence, resync of +1 h, +2 days and -1 day, sync at service start, refusals, `off`; with `-e w32time_test=domain`, on a domain already up: domain hierarchy, `ntp` override, resync from the DC, policy, a DC without NTP (`w32time_shift.yaml` is its include) | one Windows; DC for `domain` |
| `shutdown_wait.yaml` | `shutdown` waits for the host to go offline, fails on a cancelled shutdown, returns at once with `win_workman_shutdown_wait=false` or `shutdown-no_wait`; every action skips a host already off without an error; no revert | one Windows |
| `shutdown_off.yaml` | `shutdown.yaml` and `win_wm.yaml` with only `shutdown` tasks count a host that does not answer as done, with no failure; a mixed `todo` still fails it; no revert | one Windows |
| `shutdown_if_nouser.yaml` | `shutdown-if-nouser`: stays on with an Active or Disconnected session, shuts down without | one Windows |
| `usr_zed.yaml` | Per-user deferred install (`usr` action) with domain users, on `zed`; builds the domain first | DC, one Windows |
| `samba_share.yaml` | Shared folders: SMB access per user, drive mapping at logon, revoke, delete; on a domain that is already up | DC, one Windows |

The roles under test belong to the `lineadicomando.win_workman` collection, which
has no VMs of its own: its tests that need a real Windows are here. The lifecycle
of a single package (`info`, `download`, `copy`, `on`, `is_present`, `off`) is not a
playbook of this directory: it is run task by task when the package is added or
updated.

`tests/wf_step.yaml` reads the outcome of each step from the `ansible.posix.json`
callback: the `ansible.posix` collection ships with the `ansible` package, and is
otherwise installed with `ansible-galaxy collection install ansible.posix`.

## Test environment

The test VMs (`teacher`, `student01`: Windows 11; `dc01`: Debian, the Samba DC) are
hosts of `inventories/school`, each naming its libvirt domain in `libvirt_domain`;
`win_managed`, `lab_cad` and `lab_coding` expand to the two Windows hosts. Host
packages, addresses, builds, the `baseline` snapshot and licensing:
[`docs/test-vms.md`](../docs/test-vms.md). Linux control node only (not WSL2).

Besides SSH, every VM is driven through its console with `tools/vm/vmgui.py`
(screenshots, keys, mouse, graphical logon): the way to check what a role leaves on the
desktop or in a user's session, and to try things interactively. Both are ordinary test
channels; see [`docs/test-vms.md`](../docs/test-vms.md), **Two channels**.

## The test domain controller

win_edulab works with any AD domain and does not build one. The domain of the test
VMs is a Samba AD DC built by the `lineadicomando.samba_dc` collection of
cockpit-samba-dc, which the project's `requirements.yaml` does not install. The
domain tests (`samba_dc*.yaml`, `samba_share.yaml`, `usr_zed.yaml`) need it:

```bash
ansible-galaxy collection install -r tests/requirements.yaml -p .
```

Without it they stop before running anything, with
`the role 'lineadicomando.samba_dc.samba_dc_build' was not found`.

The domain is described by `win_workman_domain_*` in `group_vars/all`, as on a real
site; the DC's own `samba_dc_build_*` variables are in `group_vars/samba_dc` and
follow from them. `test_domain_netbios` (`group_vars/all/test_vms.yaml`) is the
NetBIOS name, used by the tests on the PCs as the `DOMAIN\user` prefix.

## Domain test users

`samba_dc_users.yaml` creates these accounts on the DC, with the lab password
from the vault (`ansible_vault_password`). `samba_dc.yaml` imports it right
after building the DC, and `samba_share.yaml` before using them; it also runs on
its own against a DC that is already up, without reverting anything:

```bash
ansible-playbook tests/samba_dc_users.yaml
```

| Account | Group |
|---|---|
| `student-alice`, `student-bob` | `Students` |
| `teacher-carol` | `Teachers` |

User names carry dashes on purpose: win_workman task strings split on `-`, and
the per-user install (`<role>-usr-<verb>-<targets>`) must keep them intact. The
playbook is idempotent; an existing account keeps its password, which is set on
creation only.

## How tests work

Most tests start the same way, embedded, so no manual preparation is needed:

1. Revert the VMs to the `baseline` snapshot via `virsh.yaml`
2. Wake them via `playbooks/wol.yaml` (through `virsh_wakeonlan`, see
   [`docs/test-vms.md`](../docs/test-vms.md#wake-on-lan-for-libvirt-domains))
3. Run the steps under test, each followed by its assert (`openssh-harden` first in
   those that drive a PC over SSH for long: `deploy`, `lock`, `web_lock`, `wf_step`, …)

Revert nothing, on purpose: `shutdown_wait.yaml`, `shutdown_off.yaml`; `samba_share.yaml`,
`samba_dc_users.yaml` alone and `w32time.yaml -e w32time_test=domain`, which run on the
domain `samba_dc.yaml` or `usr_zed.yaml` left. `usr_zed.yaml` reverts through
`samba_dc.yaml`, which it imports.

To prepare a VM without running a test:

```bash
ansible-playbook tests/virsh.yaml -e vm=teacher -e cmd=snapshot-revert -e snapshot=baseline
ansible-playbook playbooks/wol.yaml -e target_hosts=teacher
```

## Running tests

```bash
# From the project root (default inventory is inventories/school/hosts.yaml)
ansible-playbook tests/<test-playbook>.yaml
```

A Windows VM takes 4 GiB and the DC 2 GiB: check the free memory of the host first,
and name fewer hosts when they do not all fit.

```bash
ansible-playbook tests/wf_step.yaml                              # teacher
ansible-playbook tests/lock.yaml -e vm_host=student01
ansible-playbook tests/web_lock.yaml                             # student01
ansible-playbook tests/vlc_history.yaml                          # student01
ansible-playbook tests/autoshutdown.yaml -e test_hosts=teacher,student01
ansible-playbook tests/deploy.yaml -e pb=veyon                   # teacher and student01
ansible-playbook tests/deploy.yaml -e pb=lab_coding -e test_hosts=teacher
ansible-playbook tests/usr_zed.yaml                              # DC and teacher
ansible-playbook tests/samba_dc.yaml -e domain_hosts=teacher && ansible-playbook tests/samba_share.yaml
```

Without VMs, the playbooks are checked with `ansible-lint` from the project root,
which also runs their syntax check, and `tools/check_task_names.py playbooks tests`
(both run in CI).
