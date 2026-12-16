---
name: win-workman-pkg-test
description: Use when testing win_workman package roles on the test VMs — preparing a VM (revert, wake, openssh-harden), the manual test command pattern, the standard action sequence for pkg role validation, writing a test playbook, testing a per-user (usr) role, troubleshooting install/uninstall results
---

# win_workman package role testing

Run each standard pkg action against a clean VM, checking that changes happen and that
the role is idempotent. VM lifecycle, resources, shutdown: skill `win-edulab-test-vms`
(and `CLAUDE.local.md`) first.

## Prepare a VM

```bash
ansible-playbook tests/virsh.yaml -e '{"vm":["teacher"],"cmd":"snapshot-revert","snapshot":"baseline"}'   # leaves it off
ansible-playbook -l teacher playbooks/win_wm.yaml -e '{"todo":"wol,openssh-harden"}'                      # wake, key-based SSH
```

- `openssh-harden` once after every revert.
- Windows VMs with `baseline`: `teacher`, `student01`. A change to shared code: test on
  both (the changed branch on one, regression on the other), one background `run_tasks`
  per VM, if memory allows.
- Look at the host with `run_powershell`; addresses and accounts from `get_inventory`.
  Never print a bare `ansible-inventory --host`: it shows vaulted passwords.

## Test command pattern

`run_tasks` (MCP), or from the shell:

```bash
ansible-playbook -l <host> playbooks/win_wm.yaml -e '{"todo":"<schema>[-<action>],..."}'
```

`todo` (old name `t`): comma-separated task strings; no action means `on`; a `wol` in
the list wakes the hosts first.

## Standard action sequence

Replace `chrome` with the schema under test.

| Step | Task | Expected |
|---|---|---|
| 1 | `chrome-info` | absent, no change |
| 2 | `chrome-download` | installer in the controller cache; target unchanged |
| 3 | `chrome-copy` | installer in `win_workman_remote_tmp` (`C:\Windows\Temp\ansible`); no install |
| 4 | `chrome` (= `chrome-on`) | installs, `changed=true` |
| 5 | `chrome` again | idempotent, `changed=false` |
| 6 | `chrome-info` | present, with version |
| 7 | `chrome-is_present` | passes |
| 8 | `chrome-off` | uninstalls, `changed=true` |
| 9 | `chrome-is_present` | **fails** (expected) |
| 10 | `chrome-info` | absent |
| 11 | filesystem check (`run_powershell`) | install dir, registry key, shortcuts, Start Menu folder gone |

**Step 11 is not optional**: `info` reads the uninstall entry, which
`cleanup_registry_key: true` deletes even when the uninstall did not finish (a role once
passed 9-10 leaving 400 MB on disk).

On the console (skill `win-edulab-vm-gui`): after step 4 log on and check the shortcut in
desktop and Start, start the program, its language and first-run dialogs; after step 8,
that they are gone. Per-user packages: log on as the test user.

## A test playbook in tests/

Revert, wake, then the dispatcher with `openssh-harden` first. Check the targets with
`ansible-playbook <test> --list-hosts`. Without `wol`, a host still booting past
`wf_connect_timeout` (30 s) is set aside and fails at the end.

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

## Testing a per-user (`usr`) role

Template: `tests/usr_zed.yaml` (needs `tests/requirements.yaml`; `-e vm_host=student01`,
default `teacher`). It imports `tests/samba_dc.yaml` (revert of DC and host, DC build,
test users, join), then asserts each step (list in its header): policy with an older
version → first logon of `SCHOOL\student-alice` by autologon → `usr-info` → upgrade
with `usr-on` + `usr-apply` → `usr-off` + `usr-apply` → `usr-purge` + `autologon-off` →
nothing left on disk. Copy it and change the schema.

- Test users: `student-alice`, `student-bob` (`Students`), `teacher-carol` (`Teachers`),
  password `ansible_vault_password`.
- Run it in the background (CLAUDE.md §3). Expected slowness: `docs/test-vms.md`,
  **Known behaviour**.
- Asserting on `DOMAIN\user`: a backslash literal in Jinja stays doubled, so match a
  regex: `selectattr('user', 'match', '(?i)^' ~ domain ~ '.' ~ user ~ '$')`.
- Only interactive logons trigger the agent; `usr-apply` needs the user logged on
  (explorer.exe owner). End with autologon off: it stores the password.

## Troubleshooting

- **`is_present` fails after `on`**: `searchName` does not match the installed entry.
- **`off` removes nothing**: several entries match; read them with `info`, set
  `product_id` or `version_like`.
- **`off` reports `changed=true`, files still there**: NSIS. `Uninstall.exe` relaunches
  from `%TEMP%` and exits 0 at once; set `uninstall_via_helper: true` (every NSIS role
  does). Find the engine without installing: grep the cached installer under
  `win_workman_storage_path` for `Nullsoft` (NSIS) or `Inno Setup` (not affected). If
  leftovers persist with the flag set, the uninstaller relaunches even under
  `Start-Process -Wait`: poll for its worker (`Un_A`, `uninstall`) in an
  `after_uninstall_ps_script` before judging.
- **`download` fetches every run**: wrong checksum (without one it fetches only a newer
  remote file).
- **`copy` fails**: no SSH or no remote tmp dir; run `openssh-harden`, check
  `ssh maint@<ip>`.
