---
name: win-workman-pkg-test
description: Use when testing win_workman package roles on the test VMs — VM lifecycle (snapshot revert, wake-on-LAN, SSH), the manual test command pattern, the standard action sequence for pkg role validation
---

# win_workman Package Role Testing

## Overview

Testing a package role means running each standard pkg action against a known-clean VM,
verifying both that changes happen and that the role is idempotent. All commands go
through `playbooks/win_wm.yaml` via the `-l <host>` limit and `-e '{"todo":"<task>"}'` extra var.

---

## VM lifecycle

The test VMs, their resources check, `tests/virsh.yaml` and the `baseline` snapshot are
covered by the skill `win-edulab-test-vms`; read it (and `CLAUDE.local.md`) before
starting VMs. The short version for a package test:

### 1. Revert to baseline snapshot

```bash
ansible-playbook tests/virsh.yaml -e '{"vm":["teacher"],"cmd":"snapshot-revert","snapshot":"baseline"}'
```

`vm` accepts inventory hostnames or group names; each host names its VM in the inventory
(`libvirt_domain`). After revert the VM is powered off.

**Two Windows VMs carry a `baseline` snapshot:** `teacher` and `student01`. When a change
touches shared code, test on both — one for the branch you modified, the other for
regression on roles that must be unaffected — and start one `run_tasks` per VM in the
background so the lifecycles run in parallel, if the host has the memory for both.

### 2. Power on (Wake-on-LAN)

```bash
ansible-playbook -l teacher playbooks/win_wm.yaml -e '{"todo":"wol"}'
```

### 3. Authorize SSH key access

Run once after each snapshot revert to set up key-based SSH so subsequent plays do not
prompt for credentials:

```bash
ansible-playbook -l teacher playbooks/win_wm.yaml -e '{"todo":"openssh-harden"}'
```

### Looking at the host

`run_powershell`; addresses and accounts come from `get_inventory`. Never print a bare
`ansible-inventory --host`: it renders the vaulted passwords in clear text.

---

## Test command pattern

```bash
ansible-playbook -l <host> playbooks/win_wm.yaml -e '{"todo":"<schema>[-<action>]"}'
```

- `-l <host>` — limit to a single inventory host (e.g., `teacher`, `student01`)
- `todo` (old name `t`) — task string forwarded to the dispatcher; omitting the action defaults to `on`

Multiple tasks in one run (comma-separated):

```bash
ansible-playbook -l teacher playbooks/win_wm.yaml -e '{"todo":"chrome-download,chrome-copy,chrome"}'
```

---

## Standard action test sequence for a package role

Run in this order to exercise the full pkg lifecycle. Replace `chrome` with the schema
under test.

| Step | Command | Expected result |
|------|---------|-----------------|
| 1 | `chrome-info` | Reports absent; no changes |
| 2 | `chrome-download` | Downloads installer to controller cache; target unchanged |
| 3 | `chrome-copy` | Copies installer to `C:\Windows\Temp\ansible`; no install |
| 4 | `chrome` (= `chrome-on`) | Installs; `changed=true` |
| 5 | `chrome` again | Idempotent; `changed=false` |
| 6 | `chrome-info` | Reports present + installed version |
| 7 | `chrome-is_present` | Passes (software is installed) |
| 8 | `chrome-off` | Uninstalls; `changed=true` |
| 9 | `chrome-is_present` | **Fails** (expected — software is absent) |
| 10 | `chrome-info` | Reports absent; no changes |
| 11 | *(check the target filesystem)* | Install dir, registry key, shortcuts and Start Menu folder really gone |

> **Step 11 is not optional.** `info` reads the uninstall registry entry, and a role
> with `cleanup_registry_key: true` deletes that entry whether or not the uninstall
> finished. `embarcadero_devcpp` passed steps 9 and 10 while leaving 5862 files
> (406 MB) on disk. Verify with `run_powershell`, not with `info`.

What a user meets is checked on the console (skill `win-edulab-vm-gui`): after step 4,
log on and see the shortcut on the desktop and in Start, start the program, check its
language and first-run dialogs; after step 8, that they are gone. For a per-user
package, log on as the test user.

---

## Writing a test playbook in tests/

For a full lifecycle test that can be re-run cleanly, follow this structure:

> **Wake** with `../playbooks/wol.yaml` and `target_hosts`, or put `wol` in the `todo`
> of `win_wm.yaml` (it honours `target_hosts` too, default `win_managed`, and waits
> as `wol.yaml` does; without `wol` a host still booting past `wf_connect_timeout`,
> 30 s, is set aside and fails at the end). Run `openssh-harden` inside the test
> play. Check with `ansible-playbook <test> --list-hosts`.

```yaml
---
# tests/<role>.yaml
- ansible.builtin.import_playbook: virsh.yaml
  vars:
    vm: ["teacher"]
    cmd: snapshot-revert
    snapshot: baseline

- name: Wake target VM
  ansible.builtin.import_playbook: ../playbooks/wol.yaml
  vars:
    target_hosts: teacher

- name: Lifecycle test — <schema>
  hosts: teacher
  gather_facts: false
  roles:
    - role: lineadicomando.win_workman.dispatcher
      vars:
        win_workman_tasks:
          - openssh-harden
          - <schema>-info
          - <schema>-download
          - <schema>-copy
          - <schema>
          - <schema>-info
          - <schema>-is_present
          - <schema>-off
          - <schema>-info
```

---

## Testing a per-user (`usr`) role

`tests/usr_zed.yaml` is the template (needs `tests/requirements.yaml` installed): it imports `tests/samba_dc.yaml` (baseline revert of the DC
and of the host under test, DC build, test users from `tests/samba_dc_users.yaml`, domain join), then on that
host asserts every step: policy targets/kinds → autologon of `SCHOOL\student-alice` with
restart → agent log `end exit=0` → `usr-info` → `usr-off` + `usr-apply` → `usr-purge` +
`autologon-off` → nothing left on disk. Copy it and change the schema name.

- Test users: `student-alice`, `student-bob` (group `Students`), `teacher-carol` (`Teachers`),
  password `ansible_vault_password`.
- Run it in the background (Bash `run_in_background`, output to `logs/`): the DC build plus
  a first domain logon take long.
- Expected slowness, not bugs: a first domain logon can take ~5 min before the installer
  finishes; each `win_powershell` task costs 10-20 s on the domain-joined VMs.
- Asserting on `DOMAIN\user` names: a backslash literal in Jinja stays doubled
  (`"\\"` → `\\`), so compare with a regex instead —
  `selectattr('user', 'match', '(?i)^' ~ domain ~ '.' ~ user ~ '$')`.
- Only interactive logons trigger the agent; `usr-apply` needs the user logged on
  (explorer.exe owner). Leave autologon off at the end: it stores the password.

---

## Troubleshooting

- **`is_present` fails unexpectedly after `on`** — `searchName` does not match the
  installed entry.
- **`off` does not remove the package** — read the entry with `info`: several matches need
  `product_id` or `version_like`.
- **`off` reports `changed=true` but the files are still there** — the installer is
  NSIS. Its `Uninstall.exe` relaunches itself from `%TEMP%` and exits rc 0 at once, so
  `win_package` calls it done and the detached child dies with the Ansible session.
  Set `uninstall_via_helper: true` in the schema, as every NSIS role in the collection
  does. Identify the engine without installing: grep the cached installer under
  `win_workman_storage_path` for `Nullsoft` (NSIS) or `Inno Setup` (not affected).
  The helper was enough for `dbeaver`, `embarcadero_devcpp` and `orwell_devcpp`, verified
  on disk. It is not enough for every NSIS uninstaller: some relaunch the temp copy even
  under `Start-Process -Wait`, so the helper returns while the removal is still going. If
  leftovers persist with the flag already set, poll for the worker process (`Un_A`,
  `uninstall`) in an `after_uninstall_ps_script` before judging the result (no role
  carries it today: `redpanda_cpp` dropped its loop).
- **`download` re-downloads every run** — the checksum is wrong (without one it only
  fetches a newer remote file).
- **`copy` fails** — `win_workman_remote_tmp` dir does not exist or SSH not accessible;
  run `openssh-harden` task first and confirm connectivity with `ssh maint@<ip>`.
