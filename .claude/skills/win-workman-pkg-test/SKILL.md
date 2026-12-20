---
name: win-workman-pkg-test
description: Testing win_workman package roles on the test VMs — revert, wake, openssh-harden, the standard action sequence, a test playbook in tests/, per-user (usr) tests, console checks
---

# win_workman package role testing

Run each standard action against a clean VM, checking that changes happen and that the
role is idempotent. VM lifecycle, resources, shutdown: **win-edulab-test-vms** first.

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

Tasks: `run_tasks`, or `ansible-playbook -l <host> playbooks/win_wm.yaml -e
'{"todo":"<schema>[-<action>],..."}'` (comma-separated; a `wol` wakes the hosts first).

## Standard action sequence

| Step | Task | Expected |
|---|---|---|
| 1 | `chrome-info` | absent, no change |
| 2 | `chrome-download` | installer in `win_workman_storage_path` on the controller; target unchanged |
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
`cleanup_registry_key: true` deletes even when the uninstall did not finish (roles have
passed 9-10 leaving hundreds of MB on disk). A green `download` proves the checksum.
Failures: **win-workman-schema**, *Mistakes*; `copy` fails: no SSH or remote tmp, run
`openssh-harden`.

On the console (**win-edulab-vm-gui**): after step 4 log on and check the shortcut in
desktop and Start, start the program, its language and first-run dialogs; after step 8,
that they are gone. Per-user packages: log on as the test user.

## Shared code and edge cases

- A `pkg_utils` branch no role reaches: a one-off `local/` playbook that loads a role's
  vars (`include_vars: "{{ playbook_dir }}/../ansible_collections/lineadicomando/win_workman/roles/<role>/vars/main.yaml"`)
  and includes `pkg_utils` `tasks_from: pkg_workflow` with `win_workman_action` and
  `win_workman_schema: "{{ ... | combine({...}) }}"` (examples: `local/test_*.yaml`).
- An older release installed: set `DisplayName`/`DisplayVersion` of its Uninstall key
  back, then `info`, `on` (upgrade), `off`.
- A program left open (`kill_processes`): start it from a SYSTEM scheduled task, which
  outlives the SSH session (browsers with `--headless=new`), then `off`.
- A detected condition with an override variable (`win_workman_winfsp_virtio_guest`):
  set it to test the other branch on the same VM.

## A test playbook in tests/

Revert, wake, then the dispatcher with `openssh-harden` first. Check the targets with
`ansible-playbook <test> --list-hosts`. Without the wake, a host still booting past
`wf_connect_timeout` (30 s) is set aside and fails at the end.

```yaml
---
# tests/<role>.yaml
- ansible.builtin.import_playbook: virsh.yaml
  vars: { vm: ["teacher"], cmd: snapshot-revert, snapshot: baseline }

- name: Wake target VM
  ansible.builtin.import_playbook: ../playbooks/wol.yaml
  vars: { target_hosts: teacher }

- name: Lifecycle test — <schema>
  hosts: teacher
  gather_facts: false
  roles:
    - role: lineadicomando.win_workman.dispatcher
      vars:
        win_workman_tasks: [openssh-harden, <schema>-info, <schema>-download, <schema>-copy,
                            <schema>, <schema>-info, <schema>-is_present, <schema>-off, <schema>-info]
```

List it in `tests/README.md`.

## Testing a per-user (`usr`) role

Template: `tests/usr_zed.yaml` (needs `tests/requirements.yaml`; `-e vm_host=student01`,
default `teacher`). It imports `tests/samba_dc.yaml` (revert of DC and host, DC build,
test users, join), then asserts each step (list in its header): policy with an older
version → first logon of `SCHOOL\student-alice` → `usr-info` → upgrade with `usr-on` +
`usr-apply` → `usr-off` + `usr-apply` → `usr-purge` + `autologon-off` → nothing left on
disk. Copy it and change the schema.

- Test users: `student-alice`, `student-bob` (`Students`), `teacher-carol` (`Teachers`),
  password `ansible_vault_password`.
- Run it in the background (`CLAUDE.md` §3). Expected slowness: `docs/test-vms.md`,
  **Known behaviour**.
- Asserting on `DOMAIN\user`: match a regex (**ansible-jinja2**, backslashes):
  `selectattr('user', 'match', '(?i)^' ~ domain ~ '.' ~ user ~ '$')`.
- Only interactive logons trigger the agent; `usr-apply` needs the user logged on
  (explorer.exe owner). End with autologon off: it stores the password.
