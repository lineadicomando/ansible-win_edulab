# Workflows of ansible-win_edulab in Fleet

What the steps pass on to each other, and the typical chains. Creating or
changing them: [templates.md](templates.md).

The steps pass on to each other which hosts are left (`wf_hosts`: the next
step runs on them only), which never answered (`wf_unreachable`), which
failed and why (`wf_failed`, `{host: "step: reason"}`), and which are still
locked (`wf_locked`) or have Windows Update resumed (`wf_wu_resumed`, by
`wu_resume` or `wu_run` with `win_workman_wu_unpause`). Some steps pass on
reports too, which `wf_report` prints: `wf_wu_scan`, `wf_wu_report` (build
before and after, updates installed and failed), `wf_wu_pause_end`,
`wf_sysinfo`, `wf_w32time`, `wf_optimize` (volumes skipped because Windows was
optimizing them). With `wf_tolerant: true` in the workflow's extra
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
