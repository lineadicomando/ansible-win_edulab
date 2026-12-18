---
name: win-edulab-operations
description: Operating the Windows PCs of school labs with the playbooks of
  ansible-win_edulab - waking them, installing software, Windows Update,
  maintenance (lock, chkdsk, sfc, DISM, optimize, unlock), Veyon, shutdown -
  as job templates and workflows of Fleet. Read it before launching any of
  them, or to choose which one does what is asked.
---

# Operating the labs

Every playbook of `playbooks/` does one thing on the Windows PCs of an
inventory (a lab), so that it can be a job template of its own or a step of a
workflow. A template's description names its playbook: match the work to the
playbook below, then to the template that runs it on the inventory wanted
(one template may run on several inventories, chosen at launch).

## The playbooks

| Playbook | Does | Asks at launch |
|---|---|---|
| **Power** | | |
| `wol.yaml` | wakes the PCs (Wake-on-LAN) and waits until they answer | `win_workman_wol_timeout` |
| `maint_restart.yaml` | restarts them: always, only those with a reboot pending, or settle (waits until Windows has finished its pending work, restarting as needed) | `restart_when` (always, pending, settle) |
| `shutdown.yaml` | shuts them down and waits until they are off; hosts already off count as done | |
| **Maintenance** | | |
| `maint_lock.yaml` | maintenance mode: logs users off, logons restricted, a notice on the logon screen | title, text, force logoff |
| `maint_unlock.yaml` | gives back what `maint_lock` saved; the user list is back on the logon screen without a restart | |
| `maint_chkdsk.yaml` | online disk check, no restart | |
| `maint_wim_scan.yaml` | DISM /ScanHealth of the component store; a *Repairable* PC is reported and goes on to the next steps | fail on repairable (false; true stops such a PC); report only (false; true after updates: a PC whose scan fails is reported, not failed) |
| `maint_wim_repair.yaml` | DISM /RestoreHealth: long, up to an hour a PC | source, or `wim_repair_image` (skill win-edulab-wim-repair) |
| `maint_sfc.yaml` | sfc /scannow, says which files it repaired; restarts a PC with a reboot pending, and again when the repair needs it | `win_workman_restart`: false avoids both restarts |
| `maint_optimize.yaml` | what Windows does by media type: retrim on SSDs, analysis *and* defragmentation on HDDs (long); there is no analysis alone | `win_workman_optimize_defrag`: defragment SSDs too (not recommended); false does not spare HDDs |
| `uup_wim_build.yaml` | an image for that repair, built on a Windows PC set apart (skill win-edulab-wim-repair) | host, build, action |
| `win_iso_build.yaml` | an unattended installation ISO from a Microsoft ISO (on the control node, or DISM on a Windows PC nobody uses) | source ISO, host, SSH |
| **Windows Update** | | |
| `wu_scan.yaml` | lists the updates offered, changes nothing | |
| `wu_run.yaml` | installs updates of a profile: security, full, upgrades; a download that stops moving is stopped and tried again; fails a PC where an update reported as installed was not applied | `wu_profile`, `win_workman_wu_stall_timeout` |
| `wu_optional.yaml` | the optional ones: feature update, preview cumulative, drivers | `wu_categories` |
| `wu_pause.yaml`, `wu_resume.yaml` | pause or resume Windows Update | `wu_pause_for` |
| `wu_sync_ui.yaml` | brings the Settings page in line with what is installed (session of the logged-on user) | |
| **Clock** | | |
| `time_check.yaml` | read-only: clock offset, time source, last sync, a verdict per PC | max offset |
| `time_sync.yaml` | sets the time source (domain DC or NTP servers) and resyncs | mode, servers, poll interval |
| **Information** | | |
| `sysinfo.yaml` | edition, build, hardware, disks, network, update state; changes nothing | sections |
| `wf_report.yaml` | the last step of a workflow: says which PCs failed along the way | |
| **Software and configuration** | | |
| `software.yaml` | installs or removes software: the list asked, or the lab's own `win_edulab_software` | `software` |
| `win_wm.yaml` | any task strings of win_workman (skill win-workman of the collection) | `todo` |
| `veyon.yaml` | Veyon: teachers as masters, students as agents | |
| `lab_cad.yaml`, `lab_coding.yaml` | example package sets (default groups `lab_cad`, `lab_coding`) | |
| `domain_join.yaml`, `gcpw.yaml`, `autologon.yaml`, `seb_classroom.yaml` | domain join, Google login, autologon, Safe Exam Browser | `autologon.yaml` needs `win_workman_autologon_user` and its vaulted password in the inventory; an administrator account is refused |

`win_wm.yaml` reaches every action of the collection: prefer the playbook of
one step when there is one (`software.yaml` to install, `wu_run.yaml` to
update), and `win_wm.yaml` for what no playbook does. Its `todo` takes task
strings joined by commas: `chrome,vscode`, `firefox-off`, `wol,openssh-harden`.

## Before launching

- **The PCs may be off.** A PC that does not answer is *unreachable*, not
  broken: start with `wol.yaml`, or put `wol` first in a `todo`. A PC with no
  `ansible_mac` in the inventory (a laptop on Wi-Fi) cannot be woken.
- **Read first, change after.** `sysinfo.yaml`, `wu_scan.yaml` and the
  `-info` task strings change nothing: use them to find out the state before
  proposing a change, and to compare after it.
- **Narrow the hosts** to those that need it (the limit of the launch): a
  group (`students`, `teachers`) or some PCs, not a whole lab by default.
- **Users see it.** `maint_lock`, `maint_restart`, `maint_sfc`, `shutdown`, `wu_run`
  and `wu_optional` log users off or restart PCs: not during lessons unless the
  person says so. A lock is always paired with an unlock.
- **Long runs.** Windows Update and DISM repair take tens of minutes and
  restart the PCs: launch, then follow the run (its result tells host by
  host), rather than waiting in one call.

## Workflows

The steps pass on to each other which hosts are left (`wf_hosts`), which
never answered (`wf_unreachable`), which failed and why (`wf_failed`), and
which are still locked (`wf_locked`) or have Windows Update resumed
(`wf_wu_resumed`, by `wu_resume` or `wu_run` with `win_workman_wu_unpause`). With `wf_tolerant: true` in the
workflow's extra variables (not in the templates, whose runs alone would then
pass with PCs failed), a step succeeds even when some PCs fail, so one broken
PC does not stop the others, and `wf_report.yaml` at the end fails if any did,
naming them. Typical chains (links "on success" unless marked):

- **Monthly maintenance**: `wol` → `maint_restart` (settle) → `maint_lock`
  → `maint_chkdsk` → `maint_wim_scan` → `maint_sfc` → `maint_optimize`;
  then, *always*, `maint_unlock` → `maint_restart` (always) → `wf_report`.
- **Security updates**: `wol` → `sysinfo` (os) → `wu_scan` → `maint_lock` →
  `wu_run` (security) → `maint_wim_scan` (report only); then, *always*, `maint_unlock` → `wu_pause` (1-m) →
  `sysinfo` (os) → `wf_report`.
- **Updates without maintenance mode**: `wol` → `maint_restart` (settle) →
  `wu_resume` → `wu_run` → `maint_wim_scan` (report only); then, *always*, `wu_pause` → `wf_report`. `wu_pause`
  runs on the PCs in `wf_wu_resumed`, those that failed `wu_run` included; give
  it `wu_max_pause_days` with any pause beyond 35 days, or Windows shortens it
  (`wf_report` prints each PC's pause end).
- **Next Windows release**: `wol` → `sysinfo` (os-security-wu) → `maint_lock` →
  `wu_optional` (upgrades) → `wu_run` (security) → `maint_wim_scan` (report
  only); then, *always*,
  `maint_unlock` → `sysinfo` (os) → `wf_report`.
- **Component store repair**: `wol` → `maint_wim_scan` → [approval]
  `maint_wim_repair` → `maint_sfc`; *always* `wf_report`.
- `maint_wim_scan` (report only) after updates: a template with `wim_scan_report_only:
  true` in its extra variables; a *Repairable* PC it shows goes to the repair workflow.
- **Clocks**: `wol` → `time_check` → `time_sync`; *always* `wf_report`.

When such a workflow exists, launch it rather than its steps one by one.

## After a run

- Say how it went host by host: done, failed (with the reason), unreachable.
  A PC that was off is not a failure of the work.
- Hosts left locked (`wf_locked` in `wf_report`) need `maint_unlock.yaml`;
  hosts left resumed (`Windows Update left resumed`) need `wu_pause.yaml`.
- Write what was done in a report, as the skill win-edulab-reports says.
