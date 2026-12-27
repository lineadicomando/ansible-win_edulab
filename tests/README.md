# Tests

Tests, fixtures and VM tools for the `school` test VMs. Site-specific playbooks go in
`local/` (gitignored); the fictitious domain test accounts belong here. The tests of
win_workman roles that need a real Windows live here too; a single package's lifecycle
(`info`, `download`, `copy`, `on`, `is_present`, `off`) is run task by task, not as a
playbook.

A test asserts every step: a green run is a passing test.

## Tools (assert nothing)

| File | What it does |
|---|---|
| `virsh.yaml` | `-e vm=<host, group, list or a,b> -e cmd=` `snapshot-revert` (with `snapshot=`), `start`, `shutdown`, `reboot`, `reset` |
| `vm_build_windows.yaml` | Windows 11 test VM from scratch, unattended, to `baseline` (`-e vm=`, `rebuild=true`) |
| `vm_build_dc.yaml` | Debian VM of the DC from scratch, preseeded, to `baseline` (`-e vm=`, default `samba_dc`; `rebuild=true`) |
| `vm_build/` | `autounattend.xml.j2`, `setup.ps1.j2` (first logon), `preseed.cfg.j2` |

Building the VMs: [`docs/test-vms.md`](../docs/test-vms.md).

## Fixtures (the test domain)

| File | What it does |
|---|---|
| `requirements.yaml` | `lineadicomando.samba_dc`, for the domain tests only |
| `samba_dc.yaml` | Reverts DC and `domain_hosts` (default `win_managed`), builds the DC, users, domain join |
| `samba_dc_build.yaml` | `dc01` alone, from its baseline |
| `samba_dc_provision.yaml` | `samba_dc_build` role on `target_hosts` [samba_dc] (imported by the two above) |
| `samba_dc_users.yaml` | Test users on `target_hosts` [samba_dc] (imported by `samba_dc.yaml`, `samba_share.yaml`; runs alone on a DC that is up) |

## Tests

Host variable: `vm_host` unless noted; default host in brackets.

| File | What it tests | Hosts |
|---|---|---|
| `wf_step.yaml` | `playbooks/tasks/wf_step.yaml`: unanswered and failing hosts, `wf_tolerant`, what is passed on, a host lost half-way; `maint_lock`, `maint_unlock`, `wu_resume`, `wu_pause`, `wf_report` on top. Includes `wf_step/run_step.yaml` (one step as its own `ansible-playbook`, read through the `ansible.posix.json` callback) and `wf_step/ghost.yaml` (hosts `ghost`, never answers, and `lost`) | [teacher] |
| `deploy.yaml` | `-e pb=` `veyon` (default), `seb_classroom`, `lab_coding`, `lab_cad` (long): what the playbook lists is installed | `test_hosts` [win_managed] |
| `lock.yaml` | `lock` on/off, repeated calls, fallback users, `lock-reset`; about 40 min | [teacher] |
| `autologon_logon.yaml` | `autologon-logon`: logon at the logon screen and over another user, idempotent, refusals, wrong password, legal notice, a kept `autologon-on`; local test user | [teacher] |
| `web_lock.yaml` | `web_lock`: Internet cut by address and name, lab network and DNS kept, allowed address, refusals, firewall given back | [student01] |
| `recent_items.yaml` | `recent_items-off/on`: documents recorded or not, by 64-bit and 32-bit programs; idempotent. No snapshot; the Ansible account logged on at the console | [student01] |
| `vlc_history.yaml` | `vlc-history-rm` (two profiles, idempotent), `vlc-history-off/on` (`vlcrc`, Default profile), `vlc-data-rm` (history off kept) | [student01] |
| `autoshutdown.yaml` | `autoshutdown`: validation, schedules, off; fires daily/weekly, not on other days (one scenario per host, three cover all) | `test_hosts` [teacher] |
| `autoshutdown_nouser.yaml` | `autoshutdown` in `nouser` mode: script directory ACL, idempotent; the task keeps the host on with an Active or Disconnected session, shuts it down with none; `info` log, `off`. No revert | [teacher] |
| `w32time.yaml` | `w32time` on a workgroup host; `-e w32time_test=domain` on a joined host: hierarchy, `ntp` override, policy, `dc_no_ntp`, `dc_not_found`, `secure_channel`. Includes `w32time_shift.yaml` | `test_host` [teacher]; DC for `domain` |
| `shutdown_wait.yaml` | `shutdown` waits for offline, fails when cancelled, `no_wait`; every action skips a host already off | [teacher] |
| `shutdown_off.yaml` | `shutdown.yaml` and shutdown-only `win_wm.yaml` count an off host as done (`wf_off_is_done`); a mixed `todo` fails it | [teacher] + ghost |
| `shutdown_if_nouser.yaml` | `shutdown-if-nouser`: stays on with an Active or Disconnected session | [teacher] |
| `usr_zed.yaml` | per-user deferred install (`usr`) on `zed` with domain users; runs `samba_dc.yaml` for its host first | DC + [teacher] |
| `usr_purge.yaml` | `usr-purge` on `zed`: refused with copies installed or a locked hive, forced, without a policy, clean; about 8 min. No snapshot, domain or desktop session. Includes `usr_purge/refused.yaml` | [student01] |
| `samba_share.yaml` | shared folders: SMB rights, drive mapping at logon, revoke, delete | DC + [teacher] |

Every test reverts its VMs to `baseline` (`virsh.yaml`), wakes them (`playbooks/wol.yaml`
via `virsh_wakeonlan`: [`docs/test-vms.md`](../docs/test-vms.md#wake-on-lan-for-libvirt-domains))
and, except `w32time` and the domain tests, runs `openssh-harden` first. Exceptions that revert
nothing: `shutdown_wait`, `shutdown_off`, `recent_items`, `usr_purge`, `samba_share`, `samba_dc_users` alone,
`w32time -e w32time_test=domain` (they run on what `samba_dc.yaml` or `usr_zed.yaml`
left); `usr_zed` reverts through `samba_dc.yaml`.

## Running

```bash
ansible-playbook tests/<name>.yaml                  # inventory school by default
ansible-playbook tests/lock.yaml -e vm_host=student01
ansible-playbook tests/autoshutdown.yaml -e test_hosts=teacher,student01
ansible-playbook tests/deploy.yaml -e pb=lab_coding -e test_hosts=teacher
ansible-playbook tests/samba_dc.yaml -e domain_hosts=teacher && ansible-playbook tests/samba_share.yaml
# prepare a VM without a test
ansible-playbook tests/virsh.yaml -e vm=teacher -e cmd=snapshot-revert -e snapshot=baseline
ansible-playbook playbooks/wol.yaml -e target_hosts=teacher
```

A Windows VM takes 4 GiB, the DC 2 GiB: check free memory first and name fewer hosts.Without VMs: `ansible-lint` (includes the syntax check) and
`tools/check_task_names.py playbooks tests`, both run in CI. `wf_step.yaml` needs
`ansible.posix` (shipped with the `ansible` package).

## Test environment

Hosts of `inventories/school`: `teacher`, `student01` (Windows 11; `win_managed`,
`lab_cad`, `lab_coding`), `dc01` (Debian, Samba DC); Linux control node only. Addresses,
builds, `baseline`, licensing, SSH and console (`tools/vm/vmgui.py`):
[`docs/test-vms.md`](../docs/test-vms.md).

## The test domain controller

win_edulab works with any AD domain and builds none. The test domain is a Samba AD DC
built by `lineadicomando.samba_dc` (cockpit-samba-dc), not in the project's
`requirements.yaml`. The domain tests (`samba_dc*.yaml`, `samba_share.yaml`,
`usr_zed.yaml`) stop without it (`the role 'lineadicomando.samba_dc.samba_dc_build'
was not found`):

```bash
ansible-galaxy collection install -r tests/requirements.yaml -p .
```

The domain is described by `win_workman_domain_*` in `group_vars/all`, as on a site; the
DC's `samba_dc_build_*` in `group_vars/samba_dc` follow from them.
`test_domain_netbios` (`group_vars/all/test_vms.yaml`) is the `DOMAIN\user` prefix the
tests use.

Users created by `samba_dc_users.yaml`, password `ansible_vault_password` of the vault,
set on creation only (idempotent):

| Account | Group |
|---|---|
| `student-alice`, `student-bob` | `Students` |
| `teacher-carol` | `Teachers` |

Names carry dashes on purpose: task strings split on `-`, and the per-user install
(`<role>-usr-<verb>-<targets>`) must keep them intact.
