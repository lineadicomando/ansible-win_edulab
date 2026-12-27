---
name: win-workman-task-syntax
description: win_workman task strings (role-action-args) — parse_tasks, dispatcher variables, standard and role actions, naming, per-user usr targets
---

# win_workman task strings

```
<schema>[-<action>[-<arg1>[-<arg2>…]]]        chrome   chrome-off   chrome-on-32bit   wu-pause-3-w
```

Dashes, never spaces; a role name never contains one (`display_scale`). No action: the
schema's `default_action` (`on` for packages; `wu` run, `wallpaper` on = set + lock,
`zed` usr). Several tasks: a list, or comma-separated in `todo`. Syntax and global
variables: the collection's `docs/architecture.md`.

Standard package actions: `on`, `off`, `info`, `download`, `copy`, `shortcuts`,
`is_present` (fails when absent), `usr-<verb>`. An unknown action fails the host.

**Role actions and variables: `get_role_info(<role>)`** (live from `meta/mcp.yaml`);
traps on the role page `docs/roles/{catalog,management,core}/<role>.md`. Worth knowing:

- `wu-run` security updates, `wu-run-full` all but feature updates, `wu-run-upgrades`
  feature updates, `wu-run-cat-<a>+<b>` explicit categories, `wu-run-optional-<cat>`
  those offered as optional (26H2 on 25H2, previews: chain `wu-run` after
  `wu-run-optional-upgrades` for the new release's cumulative; playbook
  `wu_optional.yaml`). Report in `win_workman_wu_report`, with what servicing did
  (`servicing`, `deep_cleanups`). `wu-scan` lists without changing. `wu-pause-<n>[-d|w|m]`
  is capped by `wu-max_pause_days`.
- `chkdsk` online scan; `chkdsk-fix[-restart][-force]` schedules the offline repair the
  scan asked for; `chkdsk-cancel` removes it from BootExecute.
- `optimize`: a drive Windows is already optimizing is skipped
  (`win_workman_optimize_when_busy`: `skip`, `wait`, `fail`); `optimize-analyze` only
  reads the fragmentation.
- `lock-off` gives back only what `lock-on` saved; `lock-reset` for a host whose saved
  state is lost.
- Naming: an action on the package is a verb (`on`, `off`, `noupdate`); on users' data
  it is the object, then the verb: `chrome|edge|firefox-profile-rm`,
  `chrome|edge|firefox-privacy-on|off`, `vlc-history-on|off|rm`,
  `libreoffice-history-on|off|rm`, `libreoffice-data-rm`, `vlc-data-rm`, `wallpaper-history-rm`. A new
  role follows it.

## Per-user: `<schema>-usr-<verb>[-<target>[+<target>…]]`

Verbs `on` (default), `off`, `info`, `apply`, `purge`. Targets (names, `DOMAIN\name`,
SIDs) joined by `+`, never `,`; what follows the verb is rejoined on `-`, so
`zed-usr-on-student-alice+student-bob` works. `on`/`off` merge into the policy; a user
entry beats group entries. Names with spaces: `win_workman_usr_targets` in
`extra_vars`. Reference: `pkg_utils.md`, *Per-user deferred install*.

## Inside a role

`lineadicomando.win_workman.parse_tasks` yields `{task, schema, act, argc, argv}`; the
dispatcher passes `win_workman_task`, `win_workman_action` (= `act`),
`win_workman_task_argv`, `win_workman_task_argc`. `argv[0]` is the schema, `argv[1]` the
action, then the arguments.

`act` is `""`, not undefined, when omitted: `default('on', true)`, or
`win_workman_action or win_workman_<schema>_schema.default_action`. Custom actions are
dispatched before `pkg_workflow`, which then excludes them.

```yaml
- role: lineadicomando.win_workman.dispatcher
  vars:
    win_workman_tasks: [chrome-on-64bit, firefox-off, wu-pause]
```
