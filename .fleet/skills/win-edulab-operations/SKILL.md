---
name: win-edulab-operations
description: Operating the Windows PCs of school labs with the playbooks of
  ansible-win_edulab - waking them, installing software, Windows Update,
  maintenance (lock, chkdsk and its repair at boot, sfc, DISM, optimize, unlock), clocks, Veyon,
  shutdown - as job templates and workflows of Fleet. Read it before launching
  any of them, to choose which one does what is asked, or to read what a run
  of them passed on.
---

# Operating the labs

Every playbook of `playbooks/` does one thing on the Windows PCs of an
inventory (a lab), so that it can be a job template of its own or a step of a
workflow. A template's description names its playbook: match the work to the
playbook below, then to the template that runs it on the inventory wanted
(one template may run on several inventories, chosen at launch). Creating or
changing those templates and workflows: [templates.md](templates.md).

## The playbooks

The survey variables are named as the template asks them; each playbook's
header lists them all with type and default.

| Playbook | Does | Asks at launch |
|---|---|---|
| **Power** | | |
| `wol.yaml` | wakes the PCs (Wake-on-LAN) and waits until they answer | `win_workman_wol_timeout` (300 s), `wf_connect_timeout` (30 s) |
| `maint_restart.yaml` | restarts them: always, only those with a reboot pending, or settle (waits until Windows has finished completing at boot the updates it prepared, then restarts where a reboot is pending) | `restart_when` (`always`, `pending`, `settle`), `win_workman_restart_settle_timeout` (1800 s) |
| `shutdown.yaml` | shuts them down and waits until they are off; hosts already off count as done, a cancelled or stuck shutdown fails the PC | |
| **Maintenance** | | |
| `maint_lock.yaml` | maintenance mode: logs users off, logon restricted to administrators, a notice on the logon screen | `win_workman_mode_title`, `win_workman_mode_text`, `win_workman_mode_force_logoff` (true) |
| `maint_unlock.yaml` | gives back what `maint_lock` saved, on the hosts in `wf_locked`; the user list is back on the logon screen without a restart | `wf_connect_timeout`: raise it after steps that restart PCs |
| `maint_chkdsk.yaml` | online disk check (`chkdsk /scan`), no restart; errors it can fix are fixed online; a volume needing an offline repair fails the PC | volumes: a list, in the inventory or the template's variables |
| `maint_chkdsk_fix.yaml` | that offline repair: scheduled at boot only on the volumes that need it, a restart, a new scan; a spotfix takes seconds, nobody at the PC can skip it | `chkdsk_fix_restart` (true; false: repaired at the PC's next boot, unchecked), `chkdsk_fix_force` (false; true: a full check on healthy volumes too, minutes to hours) |
| `maint_wim_scan.yaml` | DISM /ScanHealth of the component store; a *Repairable* PC, or one whose scan runs past the timeout, is reported and goes on to the next steps | `win_workman_wim_scan_fail_on_repairable` (false), `win_workman_wim_timeout` (2700 s), `wim_scan_report_only` (false; true after updates: a PC whose scan fails is reported, not failed) |
| `maint_wim_repair.yaml` | DISM /RestoreHealth: long, up to an hour a PC | `wim_repair_image` or `win_workman_wim_repair_source` (empty: Windows Update), skill win-edulab-wim-repair |
| `maint_sfc.yaml` | sfc /scannow, says which files it repaired; restarts a PC with a reboot pending, and again when the repair needs it | `win_workman_restart` (true; false avoids both restarts), `win_workman_sfc_timeout` (3600 s) |
| `maint_optimize.yaml` | what Windows does by media type: retrim on SSDs, analysis *and* defragmentation on HDDs (long); there is no analysis alone | `win_workman_optimize_defrag` (false): true defragments SSDs too (not recommended); false does not spare HDDs |
| `uup_wim_build.yaml` | an image for that repair, built on a Windows PC set apart (skill win-edulab-wim-repair); not a workflow step | `uup_wim_host`, `win_workman_uup_wim_build`, `uup_wim_action` (`search`, `build`, `clean`) |
| `win_iso_build.yaml` | an unattended installation ISO from a Microsoft ISO in the store (on the controller, or DISM on a Windows PC nobody uses); the ISO holds the password of the account in clear: keep it to the staff | `win_workman_win_iso_source`, `win_iso_host`, `win_workman_win_iso_ssh` (`msi`, `dism`, `none`) |
| **Windows Update** | | |
| `wu_scan.yaml` | lists the updates offered, those `wu_run` installs and the optional ones; changes nothing | |
| `wu_run.yaml` | installs updates, restarting as needed; a download that stops moving is stopped and tried again; fails a PC where an update reported as installed was not applied | `wu_profile` (`security`, `full`, `upgrades`, or `cat-<a>+<b>` as `cat-security+drivers`), `win_workman_wu_unpause` (false), `win_workman_wu_stall_timeout` (900 s) |
| `wu_optional.yaml` | the optional ones, which `wu_run` does not see: feature update, preview cumulative, drivers; chain `wu_run` after it for the cumulative of the new release | `wu_categories` (`upgrades`, `updates`, `drivers`, joined by `+`) |
| `wu_pause.yaml` | pauses Windows Update, on the hosts in `wf_wu_resumed` too | `wu_pause_for` (`1-m`; also `10`, `10-d`, `2-w`), `wu_max_pause_days` (needed beyond 35 days, same form) |
| `wu_resume.yaml` | resumes it, marking the hosts for `wu_pause` | `wu_pause_after` (true) |
| `wu_sync_ui.yaml` | brings the Settings page in line with what is installed (session of the logged-on user) | |
| **Clock** | | |
| `time_check.yaml` | read-only: clock offset, time source, last sync, a verdict per PC (`ok`, `offset`, `stale`, `cmos`, `dc_not_found`, `secure_channel`, `dc_no_ntp`, `policy`, ...) | `win_workman_w32time_max_offset` (2 s) |
| `time_sync.yaml` | sets the time source (domain DC or NTP servers) and resyncs; any offset is corrected | `win_workman_w32time_mode` (`auto`, `ntp`, `domain`), `w32time_servers`, `win_workman_w32time_poll_interval` |
| **Information** | | |
| `sysinfo.yaml` | edition, release, build, identity, hardware, disks, network, update state, on request TPM and Secure Boot; changes nothing | `sysinfo_sections` (sections joined by `-`: `os`, `os-wu`, `os-security-wu`; empty: all but security), `sysinfo_publish` (`os`) |
| `wf_report.yaml` | the last step of a workflow: says which PCs failed along the way, and fails if any did | `wf_fail_on_unreachable` (false: a PC off is reported, not a failure) |
| **Software and configuration** | | |
| `software.yaml` | installs or removes software: the list asked, or the lab's own `win_edulab_software` | `software` (task strings joined by commas; empty: the lab's list) |
| `win_wm.yaml` | any task strings of win_workman (skill win-workman of the collection); a template for administrators | `todo` |
| `veyon.yaml` | Veyon: teachers as masters, students as agents (skill win-workman, role `veyon`) | |
| `lab_cad.yaml`, `lab_coding.yaml` | example package sets (default groups `lab_cad`, `lab_coding`) | |
| `domain_join.yaml`, `gcpw.yaml` | domain join (`win_workman_domain_*` in the inventory, the admin password a secret), Google login (`win_workman_gcpw_*`) | |
| `autologon.yaml` | autologon, then a restart | `win_workman_autologon_restart` (true); needs `win_workman_autologon_user` and its secret password in the inventory; an administrator account is refused |
| `seb_classroom.yaml` | Safe Exam Browser locked on Google Classroom | `win_workman_seb_account_chooser` |

`maintenance.yaml` does a whole maintenance in one run, for the command line:
in Fleet the same work is the workflow below, step by step.

`win_wm.yaml` reaches every action of the collection: prefer the playbook of
one step when there is one (`software.yaml` to install, `wu_run.yaml` to
update), and `win_wm.yaml` for what no playbook does. Its `todo` takes task
strings joined by commas: `chrome,vscode`, `firefox-off`, `wol,openssh-harden`.
A `wol` in it wakes the PCs first, wherever it is; a `todo` of shutdown tasks
alone (`shutdown-no_wait`) counts a PC already off as done.

## Before launching

- **The PCs may be off.** A PC that does not answer is *unreachable*, not
  broken: start with `wol.yaml`, or put `wol` first in a `todo`. A PC with no
  `ansible_mac` in the inventory (a laptop on Wi-Fi) cannot be woken.
- **Just woken, Windows may restart on its own** to finish updates it had
  prepared, losing the PC to the next step: `maint_restart` with `settle`
  right after `wol`, before checks and updates.
- **Read first, change after.** `sysinfo.yaml`, `wu_scan.yaml`,
  `time_check.yaml` and the `-info` task strings change nothing: use them to
  find out the state before proposing a change, and to compare after it.
- **Narrow the hosts** to those that need it (the limit of the launch): a
  group (`students`, `teachers`) or some PCs, not a whole lab by default.
  `wf_report.yaml` runs on the controller: no limit, or one that keeps
  `localhost`.
- **Users see it.** `maint_lock`, `maint_restart`, `maint_sfc`, `maint_chkdsk_fix`, `shutdown`,
  `autologon`, `wu_run` and `wu_optional` log users off or restart PCs: not
  during lessons unless the person says so. A lock is always paired with an
  unlock, a resume with a pause.
- **Wi-Fi.** `wu_run` on laptops on Wi-Fi: few at a time (forks 5-8), since
  each downloads the same cumulative; not while large images are copied on
  the same network.
- **Long runs.** Windows Update, DISM scan and repair, sfc take tens of
  minutes and restart the PCs: launch, then follow the run (its result tells
  host by host), rather than waiting in one call.

## Workflows

The steps pass on to each other which hosts are left (`wf_hosts`: the next
step runs on them only), which never answered (`wf_unreachable`), which
failed and why (`wf_failed`, `{host: "step: reason"}`), and which are still
locked (`wf_locked`) or have Windows Update resumed (`wf_wu_resumed`, by
`wu_resume` or `wu_run` with `win_workman_wu_unpause`). Some steps pass on
reports too, which `wf_report` prints: `wf_wu_scan`, `wf_wu_report` (build
before and after, updates installed and failed), `wf_wu_pause_end`,
`wf_sysinfo`, `wf_w32time`. With `wf_tolerant: true` in the workflow's extra
variables (not in the templates, whose runs alone would then pass with PCs
failed), a step succeeds even when some PCs fail, so one broken PC does not
stop the others, and `wf_report.yaml` at the end fails if any did, naming
them, or if PCs were left locked or resumed. Typical chains (links "on
success" unless marked):

- **Monthly maintenance**: `wol` → `maint_restart` (settle) → `maint_lock`
  → `maint_chkdsk` → `maint_wim_scan` → `maint_sfc` → `maint_optimize`;
  then, *always*, `maint_unlock` → `maint_restart` (always) → `wf_report`.
- **Security updates** (updates kept paused between runs): `wol` →
  `sysinfo` (os) → `wu_scan` → `maint_lock` → `wu_run` (security, with
  `win_workman_wu_unpause: true`) → `maint_wim_scan` (report only); then,
  *always*, `maint_unlock` → `wu_pause` (1-m) → `sysinfo` (os) → `wf_report`.
- **Updates without maintenance mode**: `wol` → `maint_restart` (settle) →
  `wu_resume` → `wu_run` (full) → `maint_wim_scan` (report only); then,
  *always*, `wu_pause` (6-m, `wu_max_pause_days` 6-m) → `wf_report`.
  `wu_pause` runs on the PCs in `wf_wu_resumed`, those that failed `wu_run`
  included; without `wu_max_pause_days` a pause beyond 35 days is shortened
  (`wf_report` prints each PC's pause end).
- **Next Windows release**: `wol` → `sysinfo` (os-security-wu) → `maint_lock` →
  `wu_optional` (upgrades) → `wu_run` (security) → `maint_wim_scan` (report
  only); then, *always*, `maint_unlock` → `sysinfo` (os) → `wf_report`.
- **Component store repair**: `wol` → `maint_wim_scan` → [approval]
  `maint_wim_repair` → `maint_sfc`; *always* `wf_report`.
- **Disk repair**, for the PCs `maint_chkdsk` failed ("needs an offline
  repair"): `wol` → `maint_restart` (settle) → `maint_chkdsk_fix`; *always*
  `wf_report`. Not a step after `maint_chkdsk`: the PCs it fails leave
  `wf_hosts`. A repair scheduled by mistake: `win_wm.yaml` with `chkdsk-cancel`.
- **Clocks** (Monday mornings, after holidays): `wol` → `time_check` →
  `time_sync`; *always* `wf_report`.

`maint_wim_scan` (report only) is a template with `wim_scan_report_only:
true` in its extra variables; a *Repairable* PC it shows goes to the repair
workflow. When such a workflow exists, launch it rather than its steps one
by one: steps launched alone do not pass on `wf_locked`, and an unlock or a
pause launched by hand then runs on the limit given, not on what was locked.

## After a run

- Say how it went host by host: done, failed (with the reason), unreachable.
  A PC that was off is not a failure of the work. Read it from the output of
  `wf_report` (or of the step), not from the workflow's status alone.
- A PC failed with "connection lost during the step" dropped half way
  (Windows restarting on its own): run the step again on it.
- Hosts left locked (`wf_locked` in `wf_report`) need `maint_unlock.yaml`
  limited to them; hosts left resumed (`Windows Update left resumed`) need
  `wu_pause.yaml` limited to them.
- Write what was done in a report, as the skill win-edulab-reports says.
