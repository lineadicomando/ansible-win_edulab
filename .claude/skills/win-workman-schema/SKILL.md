---
name: win-workman-schema
description: Use when writing, updating, or debugging a win_workman_<schema>_schema variable — where the field reference is, templates for registry, portable, 32/64-bit and per-user packages, hooks, and the mistakes that fail silently
---

# win_workman schema

`win_workman_<schema>_schema` in `roles/<schema>/vars/main.yaml` is the data `pkg_utils`
installs, detects and removes by. **Every field is described in one place**, the table
*Package schema* of the collection's `docs/roles/core/pkg_utils.md`:

```bash
sed -n '/^## Package schema/,/^## Toolbox/p' \
  ansible_collections/lineadicomando/win_workman/docs/roles/core/pkg_utils.md
```

## Template

```yaml
win_workman_<schema>_schema:
  name: <Display Name>
  role: lineadicomando.win_workman.<schema>   # hooks are resolved through it: without it they silently do not run
  default_action: !!str on                    # a bare on is a YAML boolean
  package:
    setup_file: app-1.2.3-x64.exe             # equal to files[].filename
    searchName: "Vendor App"                  # glob on DisplayName; not bound to the version
    version: "1.2.3"                          # same format as DisplayVersion; omitted = reinstall at every on
    provider: registry                        # registry | portable
    install_args: [/VERYSILENT, /NORESTART]
    uninstall_args: [/VERYSILENT]
    cleanup_paths: ["%ProgramFiles%\\Vendor"] # read only under package
  files:
    - filename: app-1.2.3-x64.exe
      url: https://…
      checksum: sha256:<hex>
  shortcuts:
    - description: "App"
      src: "%ProgramFiles%\\App\\app.exe"
      dest: '%Public%\Desktop\App.lnk'        # or %ProgramData%\Microsoft\Windows\Start Menu\Programs\
      icon: "%ProgramFiles%\\App\\app.exe,0"  # icon and directory are required by the task
      directory: "%ProgramFiles%\\App\\"
```

Action-only roles (`restart`, `wol`, `sfc`, …) have `name`, `role`, `default_action` only.

- **Portable**: `provider: portable`, `portable_dir: App` (or `portable_dirs`), file with
  `extract: 7z`, `dest_dir: App`; `path_dirs` are relative to `win_workman_portable_path`.
- **32/64-bit by task argument**: one dict per field with keys `64bit`/`32bit`, indexed by

  ```yaml
  win_workman_<schema>_arch: "{{ '32bit' if '32bit' in (win_workman_task_argv | default([])) else '64bit' }}"
  ```

- **Per-user**: a `usr` block (`setup_file`, `version`, `uninstall_key`, `install_args`,
  `uninstall_args`, …), `default_action: usr` when there is no `package`; `zed` is the
  example. `uninstall_key` is read after a manual install from
  `HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall`; the file needs a sha256 and
  a versioned name.
- **Programs left open**: `kill_processes` (top level, like `services`) lists process
  names without `.exe`; `on` force-closes them before installing (not on a noop), `off`
  before uninstalling. `kill_paths` (directories) closes every process run from them,
  whatever its name: for plug-in helpers or servers named like other installs
  (`gimp`, `laragon`). Do not write a `Stop-Process` hook for that.
- **Inline hooks**: `before_install_ps_script` and the others run PowerShell; set
  `$Ansible.Changed = $false` unless something changed. Hook files:
  **win-workman-new-role**.
- `shortcuts` may be a Jinja expression returning a list or `[]`.

## Mistakes

| Symptom | Cause |
|---|---|
| Never detected | `searchName` does not match: list `DisplayName` from the Uninstall keys of the host |
| `off` succeeds, files still there | NSIS: `uninstall_via_helper: true`. If some survive, poll for the worker in `after_uninstall_ps_script` (`redpanda_cpp`). With `cleanup_registry_key`, `info` cannot see it: look at the disk |
| `off` fails on a good exit code | `uninstall_via_helper: true` with `uninstall_valid_rc` (Vivaldi returns 19) |
| `off` removes the wrong entry | several matches: `product_id`, or `version_like` |
| Paths survive `off` | `cleanup_paths` outside `package` |
| Portable not detected | `portable_dir` is not the real folder name |
| Shortcut not created | use `%Public%`, not `$env:Public` |
