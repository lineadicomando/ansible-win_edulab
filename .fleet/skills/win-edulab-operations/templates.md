# Templates and workflows of ansible-win_edulab in Fleet

For an assistant allowed to create or change job templates and workflows
(profile administrator). Each playbook's header lists its survey with types
and defaults.

## Job templates

- **One template per playbook**, its survey the variables of the playbook's
  header (`Survey:` lines), with the same names, types and defaults. The
  description names the playbook.
- **No `wf_tolerant` on a template**: run alone it would pass with PCs
  failed. It belongs to the workflow's extra variables.
- **Lists are not survey answers**: `win_workman_chkdsk_volumes`,
  `win_workman_optimize_volumes`, `win_edulab_software` go in the inventory or
  in the template's variables. Answers turned into task strings
  (`restart_when`, `sysinfo_sections`, `wu_profile`, `wu_categories`,
  `wu_pause_for`, `wu_max_pause_days`, `wim_repair_image`) are checked by the
  playbook first: a wrong one fails at once.
- **A variant is a template with extra variables**, not a new playbook:
  `maint_wim_scan` (report only) is `maint_wim_scan.yaml` with
  `wim_scan_report_only: true`; `maint_restart` (settle) gives `restart_when`
  as a default or an extra variable.
- **`wf_report.yaml`**: no limit, or one that keeps `localhost`: it runs on
  the controller, and with any other limit the play is skipped and nothing
  is checked.
- **`win_wm.yaml`** with a survey on `todo` gives every action of the
  collection: for administrators only; give operators the playbooks of one
  step.
- Passwords come from the credentials and secret variables of Fleet, never
  from a survey answer or the extra variables.

## Workflows

- `wf_tolerant: true` in the workflow's own extra variables.
- Links are "on success" unless the chain says *always*. After
  `maint_lock`, every step that can fail must reach `maint_unlock` through
  *always* links (a stopped workflow starts only steps linked for it); after
  `wu_resume` (or `wu_run` with `win_workman_wu_unpause`), likewise
  `wu_pause`. `wf_report` is the last step, linked *always*.
- The chains: [workflows.md](workflows.md). A repair
  (`maint_wim_repair`) goes behind an approval.

## Templates that use the store

`uup_wim_build.yaml`, `maint_wim_repair.yaml` with `wim_repair_image`, and
`win_iso_build.yaml` read and write images in Fleet's store. Their templates
carry, as extra variables:

```yaml
win_workman_storage_path: "{{ fleet_store }}"               # or a folder of it
win_workman_uup_wim_root: "{{ fleet_store }}/uup_wim"       # uup_wim_build, maint_wim_repair
win_workman_win_iso_root: "{{ fleet_store }}/win_iso"       # win_iso_build, maint_wim_repair with an .iso
```

- **`uup_wim_build`**: a limit naming the host set apart; survey
  `uup_wim_host`, `win_workman_uup_wim_build`, `uup_wim_action`, optionally
  `win_workman_uup_wim_lang`, `win_workman_uup_wim_edition`. Not a workflow
  step.
- **`maint_wim_repair`**: with `wim_repair_image` in the survey, leave
  `win_workman_wim_repair_source` out of it (an extra variable, even empty,
  wins over the image); `win_workman_wim_repair_edition` may join it for an
  ISO.
- **`win_iso_build`**: no limit (`localhost` is outside the inventory), or a
  limit naming `win_iso_host`; the inventory's vault credential; also

  ```yaml
  win_workman_win_iso_work_dir: "{{ fleet_store | dirname }}/scratch"   # required: Fleet removes it when the run ends
  win_workman_win_iso_authorized_key_file: "{{ fleet_store }}/win_iso/id_ed25519.pub"  # the run cannot read ~/.ssh
  ```

  survey `win_workman_win_iso_source`, optionally `win_iso_host`,
  `win_workman_win_iso_ssh`, `win_workman_win_iso_fod_source` (with `dism`).
  Upload the Microsoft ISO to `win_iso/`, run, download the result, remove it
  from the store; the OpenSSH MSI is downloaded into the store when missing.
  The result holds the account's password in clear: staff only.
- **To a USB stick**: `tools/win_usb.sh` on the controller lists the ISOs of
  the store's `win_iso/` (or takes `store:win_iso/<name>`) and copies one out
  with `fleet store read` into a private folder of `WIN_USB_TMPDIR`
  (`/var/tmp`). An administrator extracts the script from Fleet's copy of the
  project with `fleet project extract <project> tools/win_usb.sh` (into
  `~/fleet/<project>/`, or "Extract" in the project's files); `fleet project
  extracted [--update]` tracks changes. Operators run it from a clone of the
  repository.

Images are large (a `.wim` 7 GB): remove them from the store once used.
