---
name: win-edulab-vm-gui
description: Use when testing or developing on a test VM through its console, an ordinary channel beside SSH/MCP — screenshots, keys, mouse, graphical logon as maint or a test user, PowerShell in a desktop session, a VM SSH cannot reach — via tools/vm/vmgui.py
---

# Testing on a test VM through its console

Two ordinary channels (`docs/test-vms.md`, **Two channels**): SSH for automation and
assertions (no desktop), the console for what SSH cannot reach: desktop and logon
screen, a user's interactive session (HKCU, per-user installs, logon scripts and
policies), windows and dialogs, any VM state (firmware, Setup, reboot, SSH down).
Combine them: apply with `run_tasks`, then log on and look. A test is complete when its
effect is verified where it shows. Lifecycle and resources: skill `win-edulab-test-vms`.
Which passwords may be typed: `CLAUDE.local.md`.

Uses: what users meet (wallpaper, lock screen, banner, display scale, shortcuts in
desktop and Start, an app's language and first-run dialogs, Veyon, Galène, SEB, web
pages blocked or allowed); logons as `SCHOOL\student-alice` / `SCHOOL\teacher-carol`;
trying a command in a real session before putting it in a role. Keep regression checks
over SSH: each screenshot costs tokens, so few named steps.

## Commands

```bash
tools/vm/vmgui.py teacher shot login          # /tmp/vmgui/<domain>/login.png, prints path and WxH
tools/vm/vmgui.py teacher click 640 400       # pixels of the last screenshot; --right, --double
tools/vm/vmgui.py teacher move 640 400        # mouse only; wakes a blank screen
tools/vm/vmgui.py teacher scroll 3            # wheel down; -3 up
tools/vm/vmgui.py teacher key KEY_LEFTMETA KEY_R
tools/vm/vmgui.py teacher type 'notepad' --enter
tools/vm/vmgui.py teacher vault ansible_vault_password --enter
tools/vm/vmgui.py teacher secret /path/.env KEY --enter
```

- `<vm>`: inventory host or libvirt domain. `--inventory NAME|PATH` (default `school`):
  a name under `inventories/` or another project's inventory path.
- `vault VAR`: a top-level variable of `inventories/<NAME>/group_vars/all/vault.yaml`
  (needs an inventory *name*). `secret FILE KEY`: a `KEY=VALUE` file. Both print only
  `<VAR> typed`; never print, log or echo the value another way.
- `type` uses the guest layout, `--layout it` (default) or `us`; it refuses characters
  missing from the layout. `--enter` (type, vault, secret) presses Enter after.
- Keys are Linux input names: `KEY_ENTER`, `KEY_ESC`, `KEY_TAB`, `KEY_LEFTMETA` (Windows
  key), `KEY_LEFTCTRL KEY_LEFTALT KEY_DELETE`, `KEY_F5`, all pressed as one chord.
- Env: `LIBVIRT_DEFAULT_URI` (default `qemu:///system`), `VMGUI_DIR` (default
  `/tmp/vmgui`).

## Working loop

1. `shot`, read the PNG with the Read tool. Never click blind.
2. One click or one key chord.
3. Wait (1-3 s for UI, longer for an app start), `shot`, check before the next action.

## Logging on

- The first key only lifts the lock screen (it returns after about a minute): `key
  KEY_ENTER`, wait 3 s, `shot`, then `vault ... --enter`. Typed too early, the password
  is wrong (Enter in an empty field gives the same message).
- Another user: "Altro utente" (Other user) or the account tile, `type
  'SCHOOL\student-alice'`, click the password field, `vault`. On a joined VM the local
  account is `.\maint`.
- A first logon takes about a minute (a domain one up to ~5 min); ready when the taskbar
  shows.
- Log off when done (Start → account → Esci, or `logoff`), or the next `run_tasks` that
  logs users off does it.

## PowerShell in a desktop session

Runs as the logged-on user, with their HKCU and environment:

```bash
tools/vm/vmgui.py student01 key KEY_LEFTMETA KEY_R
tools/vm/vmgui.py student01 type 'powershell' --enter
tools/vm/vmgui.py student01 type "cls; Get-ItemProperty 'HKCU:\Control Panel\Desktop' | fl LogPixels, Win8DpiScaling" --enter
tools/vm/vmgui.py student01 shot step
```

- One command line per `type`, then `shot`. Or on the Win+R line: `powershell -NoExit
  -Command "..."`.
- Quoting: the host shell sees the text first; use double quotes around PowerShell that
  needs single quotes, and avoid or escape `$`.
- One screen of output: `cls` first, `ft -a`, `Select-Object -First N`,
  `.Substring(0, 90)`.
- Win+R opens an unelevated window even for `maint`: for machine-wide changes use
  `run_powershell`, or Win+X → Terminal (Admin) and click `Sì` on UAC (`shot` first).
- Settings pages: Win+R `ms-settings:display`, `ms-settings:windowsupdate`,
  `ms-settings:appsfeatures`.

## Practical notes (Windows 11)

- Address bar: `key KEY_LEFTCTRL KEY_L`, `type <url>`, `key KEY_DELETE` before
  `KEY_ENTER`, or Edge completes from history.
- Maximise windows first (`KEY_LEFTMETA KEY_UP`) so coordinates stay put.
- Black screenshot: usually the display is off; send `KEY_LEFTSHIFT` or `move`, check
  `virsh domstate`. Still black and running after minutes of an ACPI shutdown: see
  `docs/test-vms.md`, **Known behaviour**.
- A reboot through Ansible ends the session: log on again.

## When SSH does not answer

`run_powershell`, `run_tasks` and Ansible need SSH; the console does not. On `Connection
timed out during banner exchange`, `UNREACHABLE`, or a shutdown that never happens,
continue on the console (`virsh destroy` is the last resort, asked first):

1. **Alive?** `virsh domstate`, wake the screen, `shot`. Port open but no banner:
   `timeout 60 bash -c 'exec 3<>/dev/tcp/<ip>/22; head -c 40 <&3'`.
2. **Log on** as `maint`, open PowerShell as above.
3. **Ask Windows**:
   - `Get-WinEvent -LogName OpenSSH/Operational -MaxEvents 12 | ft TimeCreated, Message -a -wrap`
     (closed connections or `ssh_dispatch_run_fatal` without a logon: `sshd` stuck);
   - `Get-DnsClientServerAddress -AddressFamily IPv4 | ft -a` (joined VM whose only DNS,
     the DC, is off: no banner);
   - `Get-CimInstance Win32_OperatingSystem | select LastBootUpTime`,
     `Get-Process | sort CPU -desc | select -First 8 Name, Id, CPU`.
4. **Act** there: fix the cause, or `Stop-Computer -Force` / `Restart-Computer -Force`,
   and wait for `terminato`. The logon screen's power button may do nothing here.
5. **Record** a new cause in `docs/test-vms.md`, **Known behaviour**.
