# Available Playbooks

Each playbook in `playbooks/` does one thing, so that it can be a step of a
cockpit-fleet workflow, and runs the same from the command line and through
the `run_playbook` MCP tool.
`maintenance.yaml` is the exception: it chains a whole maintenance in one run,
for the command line and MCP.

```bash
ansible-playbook playbooks/<name>.yaml [-i inventories/<lab>/hosts.yaml] [-l <host|group>] [-e target_hosts=<group>]
```

## Conventions

**Target.** A playbook runs on `win_managed` (`lab_win` in an inventory that
still has the old name) unless its `hosts:` names another group (`lab_cad`,
`lab_coding`, `seb_classroom`). `-e
target_hosts=<group|host>` replaces it, `-l` narrows it, as does the limit of a
cockpit-fleet template. Inside a workflow, a step runs on the hosts the step
before it passed on (`wf_hosts`).

**One step, one shared body.** Every step playbook (all but `maintenance.yaml`, `wf_report.yaml`, `uup_wim_build.yaml`, `win_iso_build.yaml`) imports
`playbooks/tasks/wf_step.yaml`, which wraps its win_workman tasks:

1. a gate waits up to `wf_connect_timeout` seconds (30) for each host; one that
   does not answer is set aside as unreachable;
2. the tasks run in a block whose rescue records a host that fails, so that the
   other hosts carry on;
3. `set_stats` (`per_host: false`) passes on what the next steps need;
4. unless `wf_tolerant` is true, the hosts that did not complete the step fail
   at the end: a run by hand fails as it always did, with the reason in the
   output.

**Tolerant steps.** With `wf_tolerant: true` a step succeeds even when hosts
fail or are switched off, so one broken PC out of thirty does not stop the
maintenance of the others. Set it on the workflow, in its extra variables (or
in a variable set the workflow takes), which every step takes, and end the
workflow with `wf_report.yaml`, which fails if any host failed along the way.
Not on the job templates: a template launched alone would then succeed with
hosts failed, and nothing after it would say so. A workflow's own variables
need a cockpit-fleet released after 0.4.0.

**Hosts already off.** A step that switches hosts off sets `wf_off_is_done`: a
host that does not answer the gate has done the step, and goes on in `wf_hosts`
instead of `wf_unreachable`, without failing (the summary lists it as already
off). `shutdown.yaml` sets it, and so does `win_wm.yaml` when `todo` holds nothing
but `shutdown` tasks (`shutdown-no_wait`, `wol,shutdown`); a mixed `todo`
(`chrome,shutdown`) fails an off host as any other step. A PC on with sshd stopped
looks the same as one off.

**What steps pass on.** Names start with `wf_`, because what a step passes on
wins over the survey of the next one:

| Variable | Content |
|---|---|
| `wf_hosts` | hosts that completed the last step; the next step runs on them only |
| `wf_unreachable` | hosts that never answered, over all the steps |
| `wf_failed` | `{host: "step: reason"}`, over all the steps |
| `wf_locked` | hosts in maintenance mode: added by `maint_lock`, removed by `maint_unlock` |
| `wf_wu_scan`, `wf_wu_report`, `wf_sysinfo`, `wf_w32time` | per-host reports of `wu_scan`, `wu_run`/`wu_optional`, `sysinfo`, `time_check`/`time_sync` |

`set_stats` only travels between the steps of a workflow: plays chained with
`import_playbook` in one run (as in `tests/`) do not see it.
[`tests/wf_step.yaml`](../tests/wf_step.yaml) plays a workflow for that reason, one
`ansible-playbook` per step, and asserts what each step passes on.

**Survey.** The header of each playbook lists the variables worth asking at
launch, with type and default. A survey answer is text, a number, a choice or a
yes/no: list variables (`win_workman_chkdsk_volumes`) go in the inventory or in
the template's variables. Where a playbook builds a task string from an answer
(`wu_profile`, `wu_pause_for`, `restart_when`) it checks it first and stops on a
value it does not know.

**A host lost half-way.** A host that answers the gate and then drops its
connection during a task (Windows rebooting on its own to complete an update, a
restart from the teacher's console) cannot be rescued: Ansible hands no
unreachable host to a rescue, and takes it out of the play. It is recorded in
`wf_failed` ("connection lost during the step"). With `wf_tolerant` the step
then succeeds for the others, its unreachable state cleared at the end of the
play; without it, or when every host was lost, the step fails with exit code 4.
`maint_unlock`, linked with "always", still unlocks it once it is back.

**After Wake-on-LAN, let the PCs settle.** Windows completes at boot the updates
it prepared before the shutdown, and some take a second reboot that it makes on
its own a few minutes later, when sshd already answers: the next step loses
those PCs. `maint_restart` with `restart_when=settle` (`restart-settle`) waits
until servicing is idle, riding out those reboots, then restarts the PCs that
still have a reboot pending (a Fast Startup shutdown carries it over to the next
boot). A PC not ready within `win_workman_restart_settle_timeout` is set aside
in `wf_failed` with what Windows was doing.

## Catalogue

| Playbook | win_workman tasks | Survey |
|---|---|---|
| **Power and reachability** | | |
| `wol.yaml` | `wol`, then the gate | `win_workman_wol_timeout`, `wf_connect_timeout` |
| `maint_restart.yaml` | `restart`, `restart-if-pending` or `restart-settle` | `restart_when` (always, pending, settle), `win_workman_restart_settle_timeout` |
| `shutdown.yaml` | `shutdown`; a host already off completes the step | `win_workman_shutdown_wait`, `_wait_timeout` |
| **Maintenance** | | |
| `maint_lock.yaml` | `lock` | `win_workman_mode_title`, `_text`, `_force_logoff` |
| `maint_unlock.yaml` | `lock-off`, on `wf_locked` | `wf_connect_timeout` |
| `maint_chkdsk.yaml` | `chkdsk` | |
| `maint_wim_scan.yaml` | `wim-scan`, failing a PC whose scan outlasts the limit, with what held it back | `win_workman_wim_scan_fail_on_repairable`, `win_workman_wim_timeout` |
| `maint_wim_repair.yaml` | `wim-repair`, after Windows has finished its own servicing, restarting first when a reboot is pending | `win_workman_wim_repair_source`, `_limit_access`, `_edition`, `_servicing_wait`, `_timeout`, `win_workman_restart`; `wim_repair_image` |
| `maint_sfc.yaml` | `sfc`, restarting before and after the scan when needed; failing a PC whose scan outlasts the limit, with what held it back | `win_workman_restart`, `win_workman_sfc_timeout` |
| `maint_optimize.yaml` | `optimize` | `win_workman_optimize_defrag`, `win_workman_optimize_volumes` |
| `maintenance.yaml` | `wol`, `restart-settle`, `lock`, `chkdsk`, `wim-scan`, `sfc`, `optimize` in one run, then always `lock-off`, `restart` (no `wim-repair`) | |
| **Windows Update** | | |
| `wu_scan.yaml` | `wu-scan` | |
| `wu_run.yaml` | `wu-run-<profile>`, trying a round again when Windows was installing the same updates or a download timed out or stalled | `wu_profile` (security, full, upgrades, cat-…), `win_workman_wu_unpause`, `win_workman_wu_retries`, `_max_rounds`, `_reboot_timeout`, `_busy_timeout`, `_stall_timeout`, `win_workman_restart` |
| `wu_optional.yaml` | `wu-run-optional-<categories>` | `wu_categories` (upgrades, updates, drivers), `win_workman_wu_optional_timeout`, `_stall_timeout` |
| `wu_pause.yaml` | `wu-max_pause_days-…`, `wu-pause-…` | `wu_pause_for`, `wu_max_pause_days` |
| `wu_resume.yaml` | `wu-resume` | |
| `wu_sync_ui.yaml` | `wu-sync_ui` | |
| **Information** | | |
| `sysinfo.yaml` | `sysinfo-on[-<sections>]` | `sysinfo_sections`, `sysinfo_publish` |
| `time_check.yaml` | `w32time-info`: offset, source, last sync and a verdict per host; read only | `win_workman_w32time_max_offset` |
| `wf_report.yaml` | none: reads what the steps passed on | `wf_fail_on_unreachable` |
| **Software and configuration** | | |
| `software.yaml` | the survey's list, or `win_edulab_software` | `software` |
| `win_wm.yaml` | any task strings | `todo` (or the old `t`) |
| `lab_cad.yaml`, `lab_coding.yaml` | example package sets (default groups `lab_cad`, `lab_coding`) | |
| `veyon.yaml` | `veyon`, `veyon-config` | |
| `domain_join.yaml` | `domain-join` | |
| `gcpw.yaml` | `gcpw` | |
| `autologon.yaml` | `autologon` | `win_workman_autologon_restart` |
| `time_sync.yaml` | `w32time-on`: NTP servers on a workgroup host, the domain hierarchy on a member, then a resync | `win_workman_w32time_mode`, `w32time_servers`, `win_workman_w32time_poll_interval` |
| `seb_classroom.yaml` | `seb`, `seb-deploy` (default group `students`) | `win_workman_seb_account_chooser` |
| `uup_wim_build.yaml` | `uup_wim-<action>`, on `uup_wim_host` | not a step: a template of its own |
| `win_iso_build.yaml` | `win_iso` role, on `localhost` or `win_iso_host` | not a step: a template of its own, no limit |

`wu-reset` has no playbook on purpose: the role keeps it for a host stuck by
hand, through `run_tasks`.

## Workflows for cockpit-fleet

One job template per playbook, with the survey of its header and without
`wf_tolerant`; each workflow sets `wf_tolerant: true` in its own extra
variables. The steps below are linked "on success" unless marked. `wf_report`
has no limit (it runs on `localhost`).

**Monthly maintenance**

```
wol → maint_restart (settle) → maint_lock → maint_chkdsk → maint_wim_scan → maint_sfc → maint_optimize
                                                                                             │
      maint_unlock ◀── always ────────────────────────────────────────────────────────────────┘
          │ always
      maint_restart (always) ── always ──▶ wf_report
```

**Security updates**

```
wol → sysinfo (os) → wu_scan → maint_lock → wu_run (security)
                                               │ always
                                        maint_unlock → wu_pause (1-m) → sysinfo (os) ─ always ─▶ wf_report
```

With updates paused between runs, give `wu_run` `win_workman_wu_unpause: true`.

**Next Windows release (feature update offered as optional)**

```
wol → sysinfo (os-security-wu) → maint_lock → wu_optional (upgrades) → wu_run (security)
                                                                         │ always
                                                   maint_unlock ─ always ─▶ sysinfo (os) ─ always ─▶ wf_report
```

**Component store repair**, with an approval before the long step:

```
wol → maint_wim_scan (fail_on_repairable: false) → [approval] maint_wim_repair → maint_sfc ─ always ─▶ wf_report
```

**Clocks**, e.g. on Monday mornings or after the holidays:

```
wol → time_check → time_sync ─ always ─▶ wf_report
```

`time_sync` takes the servers from `win_workman_w32time_servers` in the lab's
`group_vars`, or from the survey's `w32time_servers` (commas). Domain members
ignore them and follow their DC. With `web_lock` on, a server outside the lab
network is blocked: use one inside it, or allow it in `win_workman_web_lock_allow`.

Every step after `maint_lock` that can fail should reach `maint_unlock` through
an "always" link, directly or through the steps after it: a workflow that stops
on a failure starts nothing more, and only a step linked for it runs.

---

### `wol.yaml` — Wake on LAN

Sends the magic packet to the hosts with `ansible_mac` (through the `wol` role
directly, since the dispatcher needs the host awake to set its remote temporary
directory) and waits until they answer. A host without `ansible_mac`, such as
a laptop on Wi-Fi, is only waited for.

```bash
ansible-playbook playbooks/wol.yaml
```

### `win_wm.yaml` — any win_workman task

Runs the task strings given in `todo`, on `win_managed` unless `target_hosts`
or `-l` say otherwise. The old name `t` is still accepted; `todo` wins when
both are given. A `wol` in the list wakes the hosts first, wherever it is.
The `run_tasks` MCP tool does not use it: it calls the collection's playbook.

```bash
ansible-playbook playbooks/win_wm.yaml -l teacher -e "todo=wol,chrome,python314"
ansible-playbook playbooks/win_wm.yaml -e "todo=firefox-off"
```

Task format: `<software>[-<action>]` — default action is `on` (install). The
full catalogue is the `roles/` directory of the win_workman collection, or the
`get_role_info` MCP tool. A template with a survey on `todo` hands an operator
every action of the collection: keep it for administrators.

### `software.yaml` — the software set of a lab

Installs the task strings of the survey's `software` (comma-separated), or
else `win_edulab_software` from the inventory, so that one template serves
every lab:

```yaml
# inventories/<lab>/group_vars/students/vars.yaml
win_edulab_software: [libreoffice, chrome, vscode, python314]
```

Ansible does not merge lists: a host in two groups that both set it gets one of
the two.

### `maintenance.yaml` — Routine maintenance in one run

Wakes the workstations, restarts those with a reboot pending once Windows servicing is
idle (`restart-settle`), logs users off and locks the logon screen with a maintenance
notice, then runs CHKDSK,
the component store scan (DISM ScanHealth), SFC and disk optimization. It does
not run Windows Update.

The unlock and the final restart run whatever the checks find: a workstation
that fails one of them skips the checks after it and shows as failed in the
recap, but is not left locked. Only a host that becomes unreachable half-way
stays locked; `maint_unlock.yaml` unlocks it once it is back.

```bash
ansible-playbook playbooks/maintenance.yaml
```

### `wu_run.yaml` and the other Windows Update steps

```bash
ansible-playbook playbooks/wu_scan.yaml -l students
ansible-playbook playbooks/wu_run.yaml -e wu_profile=full
ansible-playbook playbooks/wu_optional.yaml -l student01 -e wu_categories=upgrades
ansible-playbook playbooks/wu_pause.yaml -e wu_pause_for=2-m -e wu_max_pause_days=2-m
```

The notes of the `wu` role (`get_role_info("wu")`) explain why the optional
updates need their own step and why `TargetReleaseVersion` does not help.

On a lab in Wi-Fi give the `wu_run` template few hosts at a time (forks 5–8): every
host downloads the same cumulative at once, and with 27 laptops at forks 35 four of
them timed out (`0x8024401C`). `wu-run` tries such a download again, and stops one
that moves no byte for `win_workman_wu_stall_timeout` seconds (the agent would wait
for ever), but fewer hosts at once avoid the timeouts in the first place; do not run
it while large images are copied on the same network.

### `domain_join.yaml` — Join Windows hosts to the domain

Joins Windows 11 workstations to an Active Directory domain, through the
`domain` role of `lineadicomando.win_workman` (task `domain-join`): it points
the clients' DNS at the domain controllers, then joins. Any AD DC will do
(Samba, Windows Server, an existing school domain): this project does not
build or manage it. Variables: `win_workman_domain_*` in `group_vars/all`.

### `veyon.yaml` — Veyon classroom management

Installs and configures Veyon on all lab workstations. Teachers are
configured as Veyon masters, students as clients (`win_workman_veyon_master`
in `group_vars/teachers` and `group_vars/students`).

### `autologon.yaml` — Windows autologon

Configures Windows autologon on lab workstations and restarts them
(`-e win_workman_autologon_restart=false` to skip the restart). The account comes from
`win_workman_autologon_user` and `win_workman_autologon_password` (vaulted) in the
inventory: since win_workman v0.24.0 there is no default (it was the connection
account), and an account that administers the PC is refused unless
`win_workman_autologon_allow_admin` is true.

### `gcpw.yaml` — Google Credential Provider for Windows

Installs GCPW, so users can log on to the workstations with their Google
Workspace account. Set `win_workman_gcpw_domains_allowed_to_login` to the
allowed domain(s).

```bash
ansible-playbook playbooks/gcpw.yaml -e win_workman_gcpw_domains_allowed_to_login=school.edu
```

### `seb_classroom.yaml` — Safe Exam Browser for Google Classroom

Installs and deploys Safe Exam Browser pre-configured for Google Classroom,
with URL filtering that allows Google domains and blocks Gemini and NotebookLM.

```bash
ansible-playbook playbooks/seb_classroom.yaml -e win_workman_seb_account_chooser=school.edu
```

### `uup_wim_build.yaml` — Windows image for DISM repairs

Wrapper of the `uup_wim` role of win_workman (its doc,
`docs/roles/management/uup_wim.md` in the collection). On a Windows PC or VM set
apart, it makes from UUP dump an `install.wim` of the build of the PCs to repair,
and brings it to the controller; `maint_wim_repair.yaml` uses it as its source.

```bash
ansible-playbook playbooks/uup_wim_build.yaml -e uup_wim_host=teacher \
  -e uup_wim_action=search -e win_workman_uup_wim_build=26200
ansible-playbook playbooks/uup_wim_build.yaml -e uup_wim_host=teacher \
  -e win_workman_uup_wim_build=26200.10075
ansible-playbook playbooks/maint_wim_repair.yaml -l student01 \
  -e wim_repair_image=install-26200.10075-it-it-professional.wim
```

A Microsoft ISO of the build serves as it is: `wim_repair_image` names the `.iso` in
`win_workman_win_iso_root` (the `win_iso` folder of the storage), which is copied to
each PC and mounted there for the repair. The edition is the PC's own;
`win_workman_wim_repair_edition` (index, name or edition ID) picks another.

**With cockpit-fleet.** Templates of their own, with these extra vars in both:

```yaml
win_workman_storage_path: "{{ fleet_store }}"
win_workman_uup_wim_root: "{{ fleet_store }}/uup_wim"
```

Give the build a limit naming the host set apart, and survey: `uup_wim_host`,
`win_workman_uup_wim_build` (text), `uup_wim_action` (choice), optionally
`win_workman_uup_wim_lang` (default `it-it`) and `_edition` (`professional`). In the template of
the repair, leave `win_workman_wim_repair_source` out of the survey when
`wim_repair_image` is in it: an extra var, even empty, wins (the play checks). For an ISO
(in `win_iso` of the store) `win_workman_wim_repair_edition` (text) may join the survey.
Remove the image from the store when the PCs are repaired: 7 GB.

### `win_iso_build.yaml` — Windows installation ISO ready for Ansible

Wrapper of the `win_iso` role of win_workman (its doc,
`docs/roles/management/win_iso.md` in the collection, covers every variable).
From a Microsoft ISO put by hand in `win_workman_win_iso_root` (default: `win_iso` under
`win_workman_storage_path`), it builds an
ISO that installs unattended, keeps only Home, Pro, Education and Pro Education,
creates the local administrator of the inventory (`ansible_user`,
`ansible_password` from the vault) and has OpenSSH Server answering from the
first boot, with PowerShell as its shell and port 22 open. It also lifts the
TPM, Secure Boot and RAM checks and turns off automatic BitLocker encryption.
The output is `<name>-unattended.iso` next to the source.

OpenSSH Server comes either from the Win32-OpenSSH MSI installed during Setup
(`msi`, the default: only the controller is involved, but Windows Update does
not update it) or as the Windows capability integrated by DISM on a Windows host
(`dism`: needs the Languages and Optional Features ISO in the same folder and
about 40 GB free on the host; Windows Update keeps it updated). The DISM host must
be a PC nobody uses during the run: a user logged on could add files to the mounted
image (collection `docs/roles/management/win_iso.md`). Put it in maintenance mode
first (`lock-on`) and release it after (`lock-off`), as for any maintenance.

```bash
# MSI, credentials of the group all of the school inventory
ansible-playbook playbooks/win_iso_build.yaml \
  -e win_workman_win_iso_source=Windows11_Client_x64_it-it_26300_9457.iso
# DISM on the teacher VM; credentials of teacher
ansible-playbook playbooks/win_iso_build.yaml -e win_iso_host=teacher -e win_workman_win_iso_ssh=dism \
  -e win_workman_win_iso_source=Windows11_Client_x64_it-it_26300_9457.iso \
  -e win_workman_win_iso_fod_source=26100.1.240331-1435.ge_release_amd64fre_CLIENT_LOF_PACKAGES_OEM.iso
# The editions of an ISO, without building anything (win_iso_action: build, the default, or info)
ansible-playbook playbooks/win_iso_build.yaml -e win_iso_action=info -e win_workman_win_iso_source=<iso>
```

Through MCP the role runs as any win_workman task: `run_tasks(l=<host>,
t=["win_iso-build"] or ["win_iso-build-dism"], extra_vars={...}, background=true)`;
the host gives the credentials, so a host of another inventory makes the ISO of
that lab, and with `msi` it may be off.

`win_workman_win_iso_wipe_disk=true` erases disk 0 without asking: then a PC that
boots from a forgotten stick reinstalls itself. Write the ISO to a stick with
`tools/win_usb.sh` on a Linux machine (one FAT32 partition that boots in UEFI mode,
Secure Boot included, `install.wim` split below 4 GiB; the header of the script
lists what it needs), with Rufus, leaving its customisations unticked, or copy it
to a Ventoy stick. The ISO holds the account password in clear: keep it, and the
sticks, safe.

**With cockpit-fleet.** The playbook is not a workflow step but runs as a
template of its own. It knows nothing of fleet: the extra vars of the template
point the role to the store and to the scratch folder of the run.

```yaml
win_workman_storage_path: "{{ fleet_store }}"            # or a folder of it: "{{ fleet_store }}/packages"
win_workman_win_iso_root: "{{ fleet_store }}/win_iso"
win_workman_win_iso_work_dir: "{{ fleet_store | dirname }}/scratch"
win_workman_win_iso_authorized_key_file: "{{ fleet_store }}/win_iso/id_ed25519.pub"
```

Upload the Microsoft ISO to `win_iso/` in the store, run the template, download
`win_iso/<name>-unattended.iso`, then remove it from the store. The OpenSSH MSI is
downloaded into `win_workman_storage_path` on each run that does not find it there.

To write the ISO to a stick plugged into the controller, run `tools/win_usb.sh`
there, at a terminal: its menu lists the ISOs of `win_iso/` in the store, or give
one as `store:win_iso/<name>-unattended.iso`. It copies the ISO out with `fleet
store read` (the store is the service account's) into a private folder of
`/var/tmp` (`WIN_USB_TMPDIR`), removed when it ends, however it ends; over SSH it
attaches the ISO with sudo, as udisks serves only a desktop session. With this
project added to fleet as a git project, an administrator extracts the script
from fleet's copy, the revision runs use, into a home (`~/fleet/<project>/` by
default), executable:

```bash
fleet project extract <project> tools/win_usb.sh
~/fleet/<project>/tools/win_usb.sh
```

or "Extract" beside "Download" on the script in the project's files. It is not
updated by itself: `fleet project extracted` says when the project has changed it,
`fleet project extracted --update` takes the change after showing it. Extracting is
for administrators only: an operator runs the script from a clone of this
repository.

**Do not leave out `win_workman_win_iso_work_dir`**: the build tree holds the password
in clear, and by default it is made next to the output, in the store, where a run
that is killed leaves it. In `scratch/` fleet removes it when the run ends, however
it ends.

The template also needs:

- no limit, since `localhost` is not in the inventory and a limit leaves it out,
  or a limit naming `win_iso_host`;
- the vault credential of the inventory, because the ISO carries `ansible_password`;
- `win_workman_win_iso_authorized_key_file` set to a public key uploaded to the
  store, e.g. `{{ fleet_store }}/win_iso/id_ed25519.pub`. The run cannot read
  `~/.ssh`, and without the key the ISO only authorises the password (the play
  warns about it);
- survey: `win_workman_win_iso_source` (text), and optionally `win_iso_host`
  (text), `win_workman_win_iso_ssh` (choice `msi`/`dism`/`none`) and
  `win_workman_win_iso_fod_source`.

The fleet host needs what the `win_iso` role checks (`7z`, `genisoimage`,
`wimlib-imagex`, `blkid`; twice the ISO free: the collection's
`docs/roles/management/win_iso.md`). Whoever can download from the store can read the password
in the ISO: keep the store to the staff who manage the machines.
