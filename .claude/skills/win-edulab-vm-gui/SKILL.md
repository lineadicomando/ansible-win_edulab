---
name: win-edulab-vm-gui
description: Use when testing or developing on a test VM through its console, as a user sitting at the PC would — screenshots, clicks, typing, graphical logon as maint, a student or a teacher, PowerShell in a desktop session — through tools/vm/vmgui.py from the hypervisor, with nothing installed in the guest. An ordinary test channel beside SSH/MCP, for checking what a role does on screen and in a user session, trying changes interactively, and any VM state SSH cannot serve (setup, logon screen, SSH down)
---

# Testing on a test VM through its console

Every test VM has two working channels, and both are ordinary ways to test and develop:

- **SSH** (`run_tasks`, `run_powershell`, Ansible): automation and assertions; runs as the
  inventory account in a network logon, with no desktop.
- **The console** (`tools/vm/vmgui.py`): screen, keyboard and mouse, as a person at the
  PC. It reaches what SSH cannot: the desktop and the logon screen, a user's interactive
  session (HKCU, per-user installs, logon scripts, policies applied at logon), windows and
  dialogs, and the VM in any state (firmware, Setup, reboot, SSH stopped).

Pick the channel the check needs, and combine them: apply with `run_tasks`, then log on
and look; read a value over SSH, then see what the user sees. A test is complete when its
effect has been verified where it shows. VM lifecycle and resources: skill
`win-edulab-test-vms`. Permissions for typing passwords: `CLAUDE.local.md`.

## What it is for

- **The effect of a role as users meet it**: wallpaper, lock screen and logon banner,
  display scale, shortcuts on the desktop and in Start, an application that starts and
  shows the right language or settings, Veyon, Galène, SEB windows, a web page blocked or
  allowed.
- **Tests as a student or teacher**: log on as `SCHOOL\student-alice` or
  `SCHOOL\teacher-carol` and use the PC: per-user installs at logon (`usr`), profile
  settings, restrictions, file shares.
- **Development**: try a command or a script in a real desktop session before putting it
  in a role; inspect the registry, event logs, files and processes of a session; watch an
  installer or a scheduled task run.
- **States SSH cannot serve**: Windows Setup and OOBE, the logon screen, reboots, a VM
  whose SSH is down or stuck (below).

Over SSH, values are read more cheaply and asserted in a playbook; keep regression tests
there. Each screenshot costs tokens and waits are estimates: few, named steps.

## Commands

```bash
tools/vm/vmgui.py teacher shot login          # /tmp/vmgui/<domain>/login.png 1280x800
tools/vm/vmgui.py teacher click 640 400       # pixels of the last screenshot
tools/vm/vmgui.py teacher click 640 400 --right
tools/vm/vmgui.py teacher click 640 400 --double
tools/vm/vmgui.py teacher move 640 400        # mouse only; wakes a blank screen
tools/vm/vmgui.py teacher scroll 3            # wheel down; -3 up
tools/vm/vmgui.py teacher key KEY_LEFTMETA KEY_R
tools/vm/vmgui.py teacher type 'notepad' --enter
tools/vm/vmgui.py teacher vault ansible_vault_password --enter
```

- `<vm>`: inventory host or libvirt domain. `--inventory` selects another inventory:
  a name under `inventories/` or the path of another project's inventory.
- `secret FILE KEY` types a value from a `KEY=VALUE` file (a project's `.env`), for
  inventories without a vault. Same rule: only `KEY typed` is printed.
- `type` uses the guest layout, Italian by default (`--layout us` otherwise); it refuses
  characters missing from the layout instead of typing something else.
- `vault VAR` types a top-level variable of `inventories/<inv>/group_vars/all/vault.yaml`
  and prints only `VAR typed`. Never print, log or echo the value some other way.
- Key names are Linux input names: `KEY_ENTER`, `KEY_ESC`, `KEY_TAB`, `KEY_LEFTMETA`
  (Windows key), `KEY_LEFTCTRL KEY_LEFTALT KEY_DELETE`, `KEY_F5`.

## Working loop

1. `shot`, then read the PNG with the Read tool. Never click blind.
2. Act: one click or one key chord.
3. Wait for the guest (1-3 s for UI, longer for an app start), `shot` again, check the
   effect before the next action.

Keep screenshots few and named after the step; they stay in `/tmp/vmgui/`.

## Logging on

- The first key only lifts the lock screen, which comes back after a minute or so. Send
  `KEY_ENTER`, wait 3 s, `shot`, then `vault ... --enter`; typed too early, the password
  is wrong (and Enter in an empty field shows the same message).
- Another user: on the logon screen pick "Altro utente" (Other user) or the account tile,
  type the name with `type` (`SCHOOL\student-alice`), click the password field, then
  `vault`. On a domain-joined VM the local maintenance account is `.\maint`.
- A first logon of a user takes about a minute (profile creation); the desktop is ready
  when the taskbar shows.
- Log off when done (Start → account → Esci, or `logoff` in a PowerShell window), or the
  next `run_tasks` that logs users off does it.

## Commands in a desktop session

PowerShell in the session runs as the logged-on user, with their HKCU and environment:
what a role leaves for that user, seen from inside. Open it through Win+R and read its
output on the screenshot:

```bash
tools/vm/vmgui.py student01 key KEY_LEFTMETA KEY_R
tools/vm/vmgui.py student01 type 'powershell' --enter
tools/vm/vmgui.py student01 type "cls; Get-ItemProperty 'HKCU:\Control Panel\Desktop' | fl LogPixels, Win8DpiScaling" --enter
tools/vm/vmgui.py student01 shot step
```

- One command line per `type`, then `shot`. A first command can also go on the Win+R
  line: `powershell -NoExit -Command "..."` (`-NoExit` keeps the window open).
- Quoting: the shell of the hypervisor sees the text first; wrap it in double quotes
  when the PowerShell command needs single quotes, and avoid `$` there (or escape it).
- Keep output on one screen: `ft -a`, `Select-Object -First N`, `Substring(0, 90)` on long
  messages, `cls` before each command.
- Elevated work: `maint` is an administrator, but Win+R opens an unelevated window; for
  machine-wide changes prefer `run_powershell` over SSH, or open Terminal (Admin) from
  Win+X and click `Sì` on the UAC prompt (take a `shot` first).
- Settings pages open directly: Win+R `ms-settings:display`, `ms-settings:windowsupdate`,
  `ms-settings:appsfeatures`.

## Practical notes (Windows 11)

- Browser address bar: `key KEY_LEFTCTRL KEY_L`, `type <url>`, then `key KEY_DELETE`
  before `KEY_ENTER`, or Edge completes the address from history.
- Coordinates move if a window is not maximised: maximise first (`KEY_LEFTMETA KEY_UP`).
- A black screenshot usually means the display is off, not a shutdown in progress: send
  `KEY_LEFTSHIFT` or `move X Y`, and check `virsh domstate <domain>`.
- After a reboot through Ansible the VM shows the lock screen again; a logged-on session
  survives only a lock, not a restart.

## When SSH does not answer

`run_powershell`, `run_tasks` and Ansible all need SSH; the console does not. When they
fail with `Connection timed out during banner exchange`, `UNREACHABLE`, or a shutdown
that never happens, continue on the console (`virsh destroy` stays the last resort, asked
first):

1. **Alive?** `virsh domstate`, wake the screen, `shot`. Port open but no banner:
   `timeout 60 bash -c 'exec 3<>/dev/tcp/<ip>/22; head -c 40 <&3'`.
2. **Log on** as `maint` and open PowerShell as above.
3. **Ask Windows**:
   - `Get-WinEvent -LogName OpenSSH/Operational -MaxEvents 12 | ft TimeCreated, Message -a -wrap`
     (connections closed or `ssh_dispatch_run_fatal` without a logon: `sshd` is stuck);
   - `Get-DnsClientServerAddress -AddressFamily IPv4 | ft -a` (on a joined VM the only DNS
     is the DC: with the DC off, `sshd` sends no banner);
   - `Get-CimInstance Win32_OperatingSystem | select LastBootUpTime`,
     `Get-Process | sort CPU -desc | select -First 8 Name, Id, CPU`.
4. **Act** from the same window: fix the cause, or `Stop-Computer -Force` /
   `Restart-Computer -Force` and wait for `terminato`. "Arresta il sistema" from the power
   button of the logon screen may do nothing on such a VM.
5. **Record** a new cause in `docs/test-vms.md`, **Known behaviour**.
