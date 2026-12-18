# Playbooks

Each playbook in `playbooks/` is one step of a cockpit-fleet workflow and runs the same
from the command line and through `run_playbook` (MCP). Exceptions: `maintenance.yaml`
(a whole maintenance in one run, for the command line and MCP), `wf_report.yaml`,
`uup_wim_build.yaml`, `win_iso_build.yaml`. The header of each playbook lists its survey
variables with type and default.

```bash
ansible-playbook playbooks/<name>.yaml [-i inventories/<lab>/hosts.yaml] [-l <host|group>] [-e target_hosts=<group|host>]
```

## Conventions

- **Target**: `wf_hosts` if passed on, else `target_hosts`, else `win_managed` (`lab_win`
  in an inventory with the old name), unless the play names another default (table
  below). `-l` or a template limit narrows it.
- **Shared body**: every step imports `playbooks/tasks/wf_step.yaml` (its header
  documents every `wf_*` input):
  1. gate: `wait_for_connection` for `wf_connect_timeout` s (30); a host that does not
     answer is set aside as unreachable;
  2. the win_workman tasks in a block; the rescue records a failing host, the others
     carry on; `wf_step_cleanup` (a tasks file) runs after them also on failure
     (`maint_wim_repair` deletes its image);
  3. `set_stats` (`per_host: false`, `run_once`) passes on the outcome;
  4. without `wf_tolerant`, hosts that did not complete fail at the end (a run by hand
     fails as usual).
- **`wf_tolerant: true`**: the step succeeds even with hosts failed or off. Set it in the
  workflow's own extra variables (cockpit-fleet after 0.4.0) or a variable set it takes, never on job templates
  (run alone they would pass with hosts failed), and end the workflow with
  `wf_report.yaml`.
- **`wf_step_report_only`**: a host that fails the step is shown in the summary but
  passed on, not recorded in `wf_failed`, not failed (`maint_wim_scan` with
  `wim_scan_report_only` at the end of update workflows).
- **`wf_off_is_done`**: a host that misses the gate has done the step: it stays in
  `wf_hosts`, not `wf_unreachable`, and the summary lists it as already off. Set by
  `shutdown.yaml`, and by `win_wm.yaml` when `todo` holds only `shutdown*` tasks
  (`shutdown-no_wait`); a mixed `todo` (`chrome,shutdown`) fails an off host. A PC on
  with sshd stopped looks the same.
- **Host lost half-way** (answers the gate, then drops during a task, e.g. Windows
  rebooting on its own): Ansible gives no rescue; it is recorded in `wf_failed`
  ("connection lost during the step"). With `wf_tolerant` its unreachable state is
  cleared and the step succeeds for the others; without it, or if every host was lost,
  exit code 4. `wf_step.yaml` must be the last thing in its play.
- **Survey answers** are scalars: list variables (`win_workman_chkdsk_volumes`,
  `win_workman_optimize_volumes`) go in the inventory or the template's variables.
  Answers turned into task strings (`restart_when`, `sysinfo_sections`, `wu_profile`,
  `wu_categories`, `wu_pause_for`, `wu_max_pause_days`, `wim_repair_image`) are checked
  first.
- **After Wake-on-LAN**: Windows may complete prepared updates at boot and reboot on its
  own minutes later, losing the host to the next step. Put `maint_restart`
  (`restart_when=settle`) right after `wol`: it waits for idle servicing, then restarts
  hosts with a reboot pending; one not ready within
  `win_workman_restart_settle_timeout` goes to `wf_failed`.

### What steps pass on

Names start with `wf_`, so a passed-on value wins over the next step's survey.
`set_stats` travels only between workflow steps, not between plays of one
`ansible-playbook` run (hence the design of `tests/wf_step.yaml`).

| Variable | Content |
|---|---|
| `wf_hosts` | hosts that completed the last step; the next step runs on them only |
| `wf_unreachable` | hosts that never answered, accumulated |
| `wf_failed` | `{host: "step: reason"}`, accumulated |
| `wf_locked` | added by `maint_lock`, removed by `maint_unlock` |
| `wf_wu_resumed` | added by `wu_resume` (and `wu_run` with `win_workman_wu_unpause`), failed hosts included; removed by `wu_pause` |
| `wf_wu_pause_end`, `wf_wu_pause_days` | `wu_pause`: `{host: end (UTC)}`, `{host: days}` |
| `wf_wu_scan` | `wu_scan`: `{host: {build, pending, optional}}` |
| `wf_wu_report` | `wu_run`, `wu_optional`: `{host: {build_before, build_after, installed, failed, reboot_required, …}}` |
| `wf_sysinfo` | `sysinfo`: the sections in `sysinfo_publish` |
| `wf_w32time` | `time_check`, `time_sync`: `{host: {mode, source, offset, last_sync, verdict, dc, dns, offset_warning}}` (+ `offset_before` from `time_sync`) |
| `wf_optimize` | `maint_optimize`: `{host: [{drive, action, busy, reasons, since, error}]}`; `wf_report` lists the volumes skipped |

## Catalogue

Defaults in parentheses; `_x` repeats the previous variable's prefix; `var:`/`vars:` mark variables for the inventory or template, not the survey.

| Playbook | Tasks | Survey / notes |
|---|---|---|
| **Power** | | |
| `wol.yaml` | `wol` (role direct, `wf_wake`), then the gate; hosts without `ansible_mac` are only waited for | `win_workman_wol_timeout` (300), `wf_connect_timeout` (30) |
| `maint_restart.yaml` | `restart` / `restart-if-pending` / `restart-settle` | `restart_when` (always\|pending\|settle), `win_workman_restart_settle_timeout` (1800) |
| `shutdown.yaml` | `shutdown`, waits until offline; `wf_off_is_done` | vars: `win_workman_shutdown_wait` (true), `_wait_timeout` (900) |
| **Maintenance** | | |
| `maint_lock.yaml` | `lock`; marks `wf_locked` | `win_workman_mode_title`, `_text`, `_force_logoff` (true) |
| `maint_unlock.yaml` | `lock-off`, on `wf_locked` (else `wf_hosts`/`target_hosts`); unmarks | `wf_connect_timeout` (30): raise after restarts |
| `maint_chkdsk.yaml` | `chkdsk` (online `/scan`) | var: `win_workman_chkdsk_volumes` ([C]) |
| `maint_chkdsk_fix.yaml` | `chkdsk-fix[-restart][-force]`: the offline repair `maint_chkdsk` asks for, at boot, on the volumes that need it, then a new scan; not after `maint_chkdsk` in one workflow (the hosts it fails leave `wf_hosts`) | `chkdsk_fix_restart` (true), `chkdsk_fix_force` (false: true is a full check on healthy volumes too); var: `win_workman_chkdsk_volumes` |
| `maint_wim_scan.yaml` | `wim-scan`; fails a host past the timeout, saying what servicing did | `win_workman_wim_scan_fail_on_repairable` (false: a Repairable store is reported, the host goes on), `win_workman_wim_timeout` (2700), `wim_scan_report_only` (false: true after updates, a failed scan only reported) |
| `maint_wim_repair.yaml` | `wim-repair` (+ `file_copy-push` with an image, its folder removed afterwards, also on failure); waits for Windows servicing, restarts first if a reboot is pending | `win_workman_wim_repair_source` (empty = WU), `_limit_access` (true), `_edition`, `_servicing_wait` (1800), `_timeout` (5400), `win_workman_restart` (true), `wim_repair_image` |
| `maint_sfc.yaml` | `sfc`, restarting before/after when needed; fails a host past the timeout | `win_workman_restart` (true), `win_workman_sfc_timeout` (3600) |
| `maint_optimize.yaml` | `optimize` (a volume Windows is already optimizing is skipped) | `win_workman_optimize_defrag` (false); vars: `win_workman_optimize_volumes`, `win_workman_optimize_when_busy` (skip, wait, fail) |
| `maintenance.yaml` | not a step: `wol`, then `restart-settle`, `lock`, `chkdsk`, `wim-scan`, `sfc`, `optimize` in a block (a Repairable store does not fail `wim-scan`), `lock-off`, `restart` in its `always`; no Windows Update, no `wim-repair` | a host lost half-way stays locked: `maint_unlock.yaml` |
| **Windows Update** | | |
| `wu_scan.yaml` | `wu-scan` (read only) | |
| `wu_run.yaml` | `wu-run-<profile>`, retrying a round on busy Windows or a timed-out/stalled download; with `win_workman_wu_unpause` marks `wf_wu_resumed` | `wu_profile` (security\|full\|upgrades\|cat-a+b), `win_workman_wu_unpause` (false), `_max_rounds` (5), `_reboot_timeout` (1800), `_retries` (3), `_busy_timeout` (1800), `_stall_timeout` (900), `win_workman_restart` (true) |
| `wu_optional.yaml` | `wu-run-optional-<categories>`: feature update, preview cumulative, drivers | `wu_categories` (upgrades; updates, drivers, joined by `+`), `win_workman_wu_optional_timeout` (7200), `_stall_timeout` |
| `wu_pause.yaml` | `wu-max_pause_days-…` (if set), `wu-pause-…`, on `wf_hosts` + `wf_wu_resumed` (else `target_hosts`); unmarks | `wu_pause_for` (1-m), `wu_max_pause_days` (empty; needed beyond 35 days), `wf_connect_timeout` (30) |
| `wu_resume.yaml` | `wu-resume`; marks `wf_wu_resumed`, failed hosts included | `wu_pause_after` (true; false: mark nothing, leave updates on) |
| `wu_sync_ui.yaml` | `wu-sync_ui` (skips hosts with nobody logged on) | |
| **Information** | | |
| `sysinfo.yaml` | `sysinfo-on[-<sections>]` | `sysinfo_sections` (empty = os-identity-hw-disk-net-wu), `sysinfo_publish` (os; fleet keeps 64 kB of stats) |
| `time_check.yaml` | `w32time-info`, read only, fails no host for its offset | `win_workman_w32time_max_offset` (2) |
| `wf_report.yaml` | none, on `localhost`: prints what steps passed on; fails on `wf_failed`, `wf_locked` or `wf_wu_resumed` | `wf_fail_on_unreachable` (false) |
| **Software and configuration** | | |
| `software.yaml` | `software` (commas) or else `win_edulab_software` of the inventory | `software` (empty) |
| `win_wm.yaml` | any task strings | `todo` (or the old `t`; `todo` wins) |
| `lab_cad.yaml`, `lab_coding.yaml` | example package sets; default groups `lab_cad`, `lab_coding` | |
| `veyon.yaml` | `veyon`, `veyon-config` | masters/agents by `win_workman_veyon_master` (group_vars) |
| `domain_join.yaml` | `domain-join` (DNS to the DCs, then join; any AD DC) | vars: `win_workman_domain_*` |
| `gcpw.yaml` | `gcpw` | var: `win_workman_gcpw_domains_allowed_to_login` |
| `autologon.yaml` | `autologon`, then restart | `win_workman_autologon_restart` (true) |
| `time_sync.yaml` | `w32time-on`: NTP on workgroup hosts, domain hierarchy on members, resync | `win_workman_w32time_mode` (auto\|ntp\|domain), `w32time_servers` (commas; empty = inventory, else time.windows.com), `win_workman_w32time_poll_interval` (3600) |
| `seb_classroom.yaml` | `seb`, `seb-deploy`: SEB locked on Google Classroom, Gemini and NotebookLM blocked; default group `students` | `win_workman_seb_account_chooser` |
| **Images (own templates, not steps)** | | |
| `uup_wim_build.yaml` | `uup_wim-<action>` on `uup_wim_host` | `uup_wim_host`, `win_workman_uup_wim_build` (both required), `uup_wim_action` (build\|search\|clean), `win_workman_uup_wim_lang` (it-it), `_edition` (professional) |
| `win_iso_build.yaml` | `win_iso` role on `win_iso_host` or `localhost` | `win_workman_win_iso_source` (required), `win_iso_host`, `win_workman_win_iso_ssh` (msi\|dism\|none), `_fod_source`; `win_iso_action` (build\|info) |

`wu-reset` has no playbook on purpose: use `run_tasks` on a stuck host.

## Notes per playbook

- **`win_wm.yaml`**: a `wol` in `todo` wakes the hosts first, wherever it is. A survey on
  `todo` gives every action of the collection: administrators only. `run_tasks` (MCP)
  calls the collection's own playbook instead. Catalogue: `get_role_info`.
- **`software.yaml`**: one template for every lab, each with its set in group_vars
  (`win_edulab_software: [libreoffice, chrome, vscode]`). Lists do not merge: a host in
  two groups that set it gets one; a host with none is only gated.
- **`autologon.yaml`**: account from `win_workman_autologon_user` /
  `_password` (vaulted), no default; an administrator account is refused unless
  `win_workman_autologon_allow_admin`.
- **`wu_run.yaml`**: on Wi-Fi use forks 5–8 (every host downloads the same cumulative);
  do not run it while large images are copied on the same network. Why optional updates
  need `wu_optional`: `get_role_info("wu")`.

Field history behind some of these rules: [archive/playbooks-history.md](archive/playbooks-history.md).
- **`time_sync.yaml`**: servers from `win_workman_w32time_servers` in the lab's
  group_vars; domain members ignore them. With `web_lock` on, use a server in the lab
  network or allow it in `win_workman_web_lock_allow`.

## Workflows for cockpit-fleet

One job template per playbook, with the survey of its header and no `wf_tolerant`; each
workflow sets `wf_tolerant: true` in its own extra variables. Links are "on success"
unless marked. After `maint_lock`, every step that can fail must reach `maint_unlock`
through "always" links (a stopped workflow starts only steps linked for it); after
`wu_resume` (or `wu_run` with `win_workman_wu_unpause`), likewise `wu_pause`, which
runs on the hosts in `wf_wu_resumed` even if they failed in between. `wf_report`
has no limit (it runs on `localhost`). `maint_wim_scan (report only)` is the
`maint_wim_scan` template with `wim_scan_report_only: true`: what the updates left in
the component store, without failing the workflow (Repairable → the repair workflow).

```
Monthly maintenance
wol → maint_restart (settle) → maint_lock → maint_chkdsk → maint_wim_scan → maint_sfc → maint_optimize
      ─always→ maint_unlock ─always→ maint_restart (always) ─always→ wf_report

Security updates (with updates paused between runs: wu_run win_workman_wu_unpause=true)
wol → sysinfo (os) → wu_scan → maint_lock → wu_run (security) → maint_wim_scan (report only)
      ─always→ maint_unlock ─always→ wu_pause (1-m) → sysinfo (os) ─always→ wf_report

Updates without maintenance mode (paused between runs)
wol → maint_restart (settle) → wu_resume → wu_run (full) → maint_wim_scan (report only)
      ─always→ wu_pause (6-m, wu_max_pause_days 6-m) ─always→ wf_report

Next Windows release (feature update offered as optional)
wol → sysinfo (os-security-wu) → maint_lock → wu_optional (upgrades) → wu_run (security)
      → maint_wim_scan (report only) ─always→ maint_unlock ─always→ sysinfo (os) ─always→ wf_report

Component store repair
wol → maint_wim_scan → [approval] maint_wim_repair → maint_sfc ─always→ wf_report

Disk repair (PCs maint_chkdsk failed: "needs an offline repair")
wol → maint_restart (settle) → maint_chkdsk_fix ─always→ wf_report

Clocks (Monday mornings, after holidays)
wol → time_check → time_sync ─always→ wf_report
```

## Repair images: `uup_wim_build.yaml`, `maint_wim_repair.yaml`

`uup_wim_build` makes, on a Windows PC or VM set apart, an `install.wim` of a build from
UUP dump and brings it to `win_workman_uup_wim_root` (default `uup_wim/` under
`win_workman_storage_path`). Role doc: collection `docs/roles/management/uup_wim.md`.

```bash
ansible-playbook playbooks/uup_wim_build.yaml -e uup_wim_host=teacher -e uup_wim_action=search -e win_workman_uup_wim_build=26200
ansible-playbook playbooks/uup_wim_build.yaml -e uup_wim_host=teacher -e win_workman_uup_wim_build=26200.10075
ansible-playbook playbooks/maint_wim_repair.yaml -l student01 -e wim_repair_image=install-26200.10075-it-it-professional.wim
```

`wim_repair_image` may also name a Microsoft `.iso` of the same build in
`win_workman_win_iso_root` (default `win_iso/` of the storage): copied to each host and
mounted; edition = the host's unless `win_workman_wim_repair_edition` (index, name or
edition ID). It excludes `win_workman_wim_repair_source` (the play checks).

cockpit-fleet: own templates, extra vars in both

```yaml
win_workman_storage_path: "{{ fleet_store }}"
win_workman_uup_wim_root: "{{ fleet_store }}/uup_wim"
```

Build template: limit naming the host; survey `uup_wim_host`, `win_workman_uup_wim_build`,
`uup_wim_action`, optionally `win_workman_uup_wim_lang`, `_edition`. Repair template:
leave `win_workman_wim_repair_source` out of the survey when `wim_repair_image` is in it
(an extra var, even empty, wins); `win_workman_wim_repair_edition` may join it for an
ISO. Remove the image (7 GB) from the store after the repairs.

## Installation ISO: `win_iso_build.yaml`

From a Microsoft ISO in `win_workman_win_iso_root`, builds `<name>-unattended.iso` next
to it: unattended install, the inventory's `ansible_user`/`ansible_password`, OpenSSH
answering from first boot. OpenSSH comes from the Win32-OpenSSH MSI (`msi`, default,
controller only, not updated by WU) or the Windows capability integrated by DISM on a
Windows host (`dism`: needs the Languages and Optional Features ISO beside it and ~40 GB
free; the host must be unused during the run, `lock-on` before, `lock-off` after).
`win_iso_host` gives the credentials (its inventory's lab) and runs DISM; without it the
play runs on `localhost` with the credentials of group `all`. Everything else
(editions, checks lifted, `win_workman_win_iso_wipe_disk`, controller needs `7z`,
`genisoimage`, `wimlib-imagex`, `blkid`, twice the ISO free): collection
`docs/roles/management/win_iso.md`.

```bash
ansible-playbook playbooks/win_iso_build.yaml -e win_workman_win_iso_source=<iso>
ansible-playbook playbooks/win_iso_build.yaml -e win_iso_host=teacher -e win_workman_win_iso_ssh=dism \
  -e win_workman_win_iso_source=<iso> -e win_workman_win_iso_fod_source=<features iso>
ansible-playbook playbooks/win_iso_build.yaml -e win_iso_action=info -e win_workman_win_iso_source=<iso>
```

MCP: `run_tasks(l=<host>, t=["win_iso-build"] or ["win_iso-build-dism"], extra_vars={...},
background=true)`; with `msi` the host may be off.

The ISO, and the build tree while it runs, hold the password in clear: keep ISO, sticks
and store to the staff. To a stick: `tools/win_usb.sh` (one FAT32 UEFI partition, Secure
Boot included, `install.wim` split; needs listed in its header), or Rufus with its
customisations unticked, or Ventoy.

cockpit-fleet: own template, extra vars

```yaml
win_workman_storage_path: "{{ fleet_store }}"            # or a folder of it
win_workman_win_iso_root: "{{ fleet_store }}/win_iso"
win_workman_win_iso_work_dir: "{{ fleet_store | dirname }}/scratch"   # required: fleet removes it when the run ends
win_workman_win_iso_authorized_key_file: "{{ fleet_store }}/win_iso/id_ed25519.pub"  # the run cannot read ~/.ssh
```

- no limit (`localhost` is outside the inventory), or a limit naming `win_iso_host`;
- the inventory's vault credential;
- survey: `win_workman_win_iso_source`, optionally `win_iso_host`,
  `win_workman_win_iso_ssh`, `win_workman_win_iso_fod_source`.

Upload the Microsoft ISO to `win_iso/`, run, download the result, remove it from the
store. The OpenSSH MSI is downloaded into `win_workman_storage_path` when missing.
`tools/win_usb.sh` on the controller lists the store's `win_iso/` ISOs (or takes
`store:win_iso/<name>`), copying them out with `fleet store read` into a private folder
of `WIN_USB_TMPDIR` (`/var/tmp`). An administrator extracts it from fleet's copy of
the project with `fleet project extract <project> tools/win_usb.sh` (into
`~/fleet/<project>/`, or "Extract" in the project's files); `fleet project extracted
[--update]` tracks changes. Operators run it from a clone of this repository.
