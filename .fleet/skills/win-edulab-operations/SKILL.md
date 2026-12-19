---
name: win-edulab-operations
description: Operating the Windows PCs of school labs with the playbooks of
  ansible-win_edulab - waking, software, Windows Update, maintenance, clocks,
  Veyon, shutdown - as Fleet job templates and workflows. Read it before
  launching any of them or reading what a run passed on.
---

# Operating the labs

Every playbook of `playbooks/` does one thing on the Windows PCs of an
inventory (a lab), as a job template or a workflow step; a template's
description names its playbook. Match the work to a playbook below, then to
the template for the inventory. Each playbook's header lists its survey with
types and defaults; below, only the key answers. Creating or changing
templates: [templates.md](templates.md).

## The playbooks

| Playbook | Does | Key answers |
|---|---|---|
| **Power** | | |
| `wol.yaml` | wakes the PCs and waits until they answer | |
| `maint_restart.yaml` | restarts: always, where a reboot is pending, or settle (waits for Windows to finish the updates it completes at boot, then restarts where pending) | `restart_when` (`always`, `pending`, `settle`) |
| `shutdown.yaml` | shuts down and waits; PCs already off count as done | |
| **Maintenance** | | |
| `maint_lock.yaml` | maintenance mode: users logged off, logon for administrators only, a notice | `win_workman_mode_title`, `win_workman_mode_text` |
| `maint_unlock.yaml` | gives back what `maint_lock` saved, on the hosts in `wf_locked` | `wf_connect_timeout`: raise it after restarts |
| `maint_chkdsk.yaml` | online `chkdsk /scan`, no restart; a volume needing an offline repair fails the PC | volumes: a list in the inventory or template |
| `maint_chkdsk_fix.yaml` | that offline repair at boot, then a new scan; cannot be skipped at the PC | `chkdsk_fix_restart` (true), `chkdsk_fix_force` (false: hours on healthy volumes) |
| `maint_wim_scan.yaml` | DISM /ScanHealth; a *Repairable* PC is reported, not failed; past `win_workman_wim_timeout` (45 min) the PC fails, with what Windows was servicing | `wim_scan_report_only` (true after updates) |
| `maint_wim_repair.yaml` | DISM /RestoreHealth, up to an hour a PC; restarts first if a reboot is pending | source: skill win-edulab-wim-repair |
| `maint_sfc.yaml` | sfc /scannow; restarts when needed | `win_workman_restart` (true) |
| `maint_optimize.yaml` | retrim on SSDs, analysis *and* defrag on HDDs (long; the task `optimize-analyze` only reads the fragmentation); a volume Windows is already optimizing (automatic maintenance, 20+ min) is skipped, not failed (`win_workman_optimize_when_busy`: skip, wait, fail) | `win_workman_optimize_defrag` (false; true defrags SSDs too) |
| `uup_wim_build.yaml` | a repair image from UUP dump, on a PC set apart; not a workflow step | skill win-edulab-wim-repair |
| `win_iso_build.yaml` | an unattended installation ISO; it holds the account's password in clear: staff only | [templates.md](templates.md) |
| **Windows Update** | | |
| `wu_scan.yaml` | lists updates offered, those `wu_run` installs and the optional ones; read-only | |
| `wu_run.yaml` | installs updates, restarting as needed; fails a PC where an update reported installed was not applied | `wu_profile` (`security`, `full`, `upgrades`, `cat-<a>+<b>`), `win_workman_wu_unpause` |
| `wu_optional.yaml` | feature update, preview cumulative, drivers; `wu_run` after it for the new release's cumulative | `wu_categories` (`upgrades`, `updates`, `drivers`, joined by `+`) |
| `wu_pause.yaml` | pauses Windows Update, on the hosts in `wf_wu_resumed` too | `wu_pause_for` (`1-m`, `10-d`, `2-w`), `wu_max_pause_days` (beyond 35 days) |
| `wu_resume.yaml` | resumes it, marking the hosts for `wu_pause` | |
| `wu_sync_ui.yaml` | aligns the Settings page with what is installed | |
| **Clock** | | |
| `time_check.yaml` | read-only: offset, source, last sync, a verdict per PC | |
| `time_sync.yaml` | sets the time source and resyncs | `win_workman_w32time_mode` (`auto`, `ntp`, `domain`) |
| **Information** | | |
| `sysinfo.yaml` | edition, build, hardware, disks, network, update state; read-only | `sysinfo_sections` (`os`, `os-wu`, `os-security-wu`; empty: all but security) |
| `wf_report.yaml` | last step of a workflow: which PCs failed, fails if any did | `wf_fail_on_unreachable` (false) |
| **Software and configuration** | | |
| `software.yaml` | installs or removes software | `software` (task strings; empty: the lab's `win_edulab_software`) |
| `win_wm.yaml` | any task strings of win_workman; for administrators | `todo` |
| `veyon.yaml` | Veyon: teachers masters, students agents | |
| `lab_cad.yaml`, `lab_coding.yaml` | example package sets | |
| `domain_join.yaml`, `gcpw.yaml` | domain join, Google login (`win_workman_domain_*`, `win_workman_gcpw_*`) | |
| `autologon.yaml` | autologon, then a restart; administrator accounts refused | needs `win_workman_autologon_user` and its secret |
| `seb_classroom.yaml` | Safe Exam Browser locked on Google Classroom | |

`maintenance.yaml` is the whole maintenance in one run, for the command line:
in Fleet it is a workflow.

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
- **Users see it.** `maint_lock`, `maint_restart`, `maint_sfc`,
  `maint_chkdsk_fix`, `maint_wim_repair`, `shutdown`, `autologon`,
  `domain_join`, `gcpw`, `wu_run` and `wu_optional` log users off or restart
  PCs: not during lessons unless the person says so. A lock is always paired
  with an unlock, a resume with a pause.
- **Wi-Fi.** `wu_run` on laptops on Wi-Fi: few at a time (forks 5-8), since
  each downloads the same cumulative; not while large images are copied on
  the same network.
- **Long runs.** Windows Update, DISM scan and repair, sfc take tens of
  minutes and restart the PCs: launch, then follow the run (its result tells
  host by host), rather than waiting in one call.

## Workflows

Steps pass on to each other the hosts left, unreachable, failed, locked and
resumed (`wf_*`), and `wf_report.yaml` ends them. Before launching or reading
a workflow, or launching an unlock or a pause by hand: [workflows.md](workflows.md),
with the typical chains.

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
