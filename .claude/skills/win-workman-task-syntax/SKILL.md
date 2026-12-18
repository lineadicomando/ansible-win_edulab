---
name: win-workman-task-syntax
description: Use when writing, parsing, or debugging win_workman task strings — schema-action-arg syntax, the parse_tasks filter, dispatcher variables, where each role's actions are listed
---

# win_workman task strings

```
<schema>[-<action>[-<arg1>[-<arg2>…]]]        chrome   chrome-off   chrome-on-32bit   wu-pause-3-w
```

Always dashes, never spaces; a role name never contains one (`display_scale`). Action
omitted: the schema's `default_action` (`on` for packages; `wu` run, `wallpaper` on (set and lock),
`zed` usr). Several tasks: a list, or comma-separated in `todo`.

Standard package actions: `on`, `off`, `info`, `download`, `copy`, `shortcuts`,
`is_present` (fails when absent), `usr-<verb>`. An unknown one fails listing the valid
set. Syntax and global variables: the collection's `docs/architecture.md`.

**Role-specific actions and variables: `get_role_info(<role>)`**, live from the
manifest; the traps are on the role's page, `docs/roles/{catalog,management}/<role>.md`.
Worth knowing without looking:

- `wu-run` installs security updates, `wu-run-full` all but feature updates,
  `wu-run-upgrades` feature updates, `wu-run-optional-<category>` those offered as
  optional (26H2, previews); `wu-scan` lists without changing. `wu-pause-<n>[-d|w|m]` is
  capped by `wu-max_pause_days`.
- `lock-off` gives back only what `lock-on` saved; `lock-reset` is for a host whose saved
  state is lost.
- `veyon-config` ignores its argument: master or client is `win_workman_veyon_master`.
- Browsers: `privacy-on`, `privacy-off`, `profile-rm` (edge, chrome, firefox).
- Naming: an action on the package is a verb (`on`, `off`, `noupdate`); an action on
  users' data is the object, then the verb as argument (`vlc-history-off`,
  `vlc-history-rm`, `libreoffice-data-rm`, `chrome-profile-rm`). A new role follows it.

## Per-user: `<schema>-usr-<verb>[-<target>[+<target>…]]`

`on` (default), `off`, `info`, `apply`, `purge`. Targets (names, `DOMAIN\name`, SIDs) are
joined by `+`, never `,`; what follows the verb is rejoined on `-`, so
`zed-usr-on-student-alice+student-bob` works. `on`/`off` merge into the policy, and a user
entry beats group entries. Names with spaces: `win_workman_usr_targets` in `extra_vars`.
Reference: `pkg_utils.md`, *Per-user deferred install*.

## Inside a role

The filter `lineadicomando.win_workman.parse_tasks` gives
`{task, schema, act, argc, argv}`; the dispatcher passes them as `win_workman_task`,
`win_workman_action` (= `act`), `win_workman_task_argv`, `win_workman_task_argc`.
`argv[0]` is the schema, `argv[1]` the action, then the arguments.

`act` is `""`, not undefined, when omitted: use `default('on', true)`, or
`win_workman_action or win_workman_<schema>_schema.default_action`. Custom actions are
dispatched before `pkg_workflow`, which is then excluded for them.

```yaml
- role: lineadicomando.win_workman.dispatcher
  vars:
    win_workman_tasks: [chrome-on-64bit, firefox-off, wu-pause]
```
