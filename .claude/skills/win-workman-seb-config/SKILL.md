---
name: win-workman-seb-config
description: "Use when writing or auditing win_workman_seb_client_settings for Safe Exam Browser on Windows — seb role actions, baseline exam lockdown, the keys effective on Windows SEB 3.x with defaults, and the ones that silently do nothing. Trigger: seb, SebClientSettings, clipboardPolicy, URLFilterRules"
---

# Safe Exam Browser configuration — win_workman

Windows SEB 3.x (Chromium-based) only. The Mac and iOS keys in the upstream
specification are accepted by the config writer and then ignored by the client, so a
setting that "does nothing" is usually a platform mismatch rather than a syntax error.

Installed version: see `roles/seb/vars/main.yaml` in the collection.

---

## The role

| Task | Effect |
|------|--------|
| `seb` | Install SEB (pulls in `vcredist14` as a dependency; `seb-on-nodep` skips it) |
| `seb-off` | Uninstall |
| `seb-deploy` | Render `win_workman_seb_client_settings` and write it to the target |
| `seb-undeploy` | Remove the deployed `.seb` file |
| `seb-config_key` | SEB Config Key of the settings (`run_once`), as SEB and Moodle derive it (from v0.29.0; before, a hash of the file that did not match) |

| Variable | Default |
|----------|---------|
| `win_workman_seb_client_settings` | baseline dict in `roles/seb/defaults/main.yaml` |
| `win_workman_seb_client_settings_dest` | `C:\ProgramData\SafeExamBrowser\SebClientSettings.seb` |
| `win_workman_seb_shortcuts` | `false` |

An override replaces the whole baseline dict; it is not merged.

The settings dict is passed through the dispatcher, so it belongs in the play `vars:` of
the role (as `playbooks/seb_classroom.yaml` does) or in `group_vars`, not in a task string.

```yaml
roles:
  - role: lineadicomando.win_workman.dispatcher
    vars:
      win_workman_tasks: ["seb", "seb-deploy"]
      win_workman_seb_client_settings:
        startURL: "https://classroom.google.com"
        ...
```

---

## Baseline exam lockdown

Start from this and add what the scenario needs:

```yaml
win_workman_seb_client_settings:
  startURL: "..."
  allowQuit: false
  enableLogging: true
  logDirectoryWin: 'C:\ProgramData\SafeExamBrowser\Logs'
  browserViewMode: 1               # 1 = fullscreen
  blockPopUpWindows: true
  createNewDesktop: true           # isolated Windows desktop, hides taskbar and Start
  killExplorerShell: true
  removeBrowserProfile: true       # wipe cache/profile on quit, no leakage between sessions
  allowVirtualMachine: false       # true only for VM-based test labs (see allowedDisplaysIgnoreFailure)
  allowScreenSharing: true         # required with Veyon, otherwise black screen
  hookKeys: true                   # master switch — every key hook below needs it
  enableAltTab: false              # default is true
  enableAltCtrl: false             # default is true
  insideSebEnableStartTaskManager: false
  clipboardPolicy: 1               # Win 3.7+: block clipboard and Ctrl+C/X/V
```

The three defaults that catch people out: `enableAltTab`, `enableAltCtrl` and `enableF5`
all default to **true**. Ctrl+Alt+Del itself cannot be blocked — it is a Windows hardware
interrupt — which is why the `insideSeb*` keys exist.

### Per scenario

Moodle / LMS quiz:
```yaml
  allowBrowsingBackForward: false
  examSessionClearCookiesOnStart: true
  examSessionClearCookiesOnEnd: true
  sendBrowserExamKey: true         # Moodle validates SEB via the BEK
```

Google Classroom — allow the Google estate, block the AI assistants. In SEB URL
filtering, `action: 0` (block) wins over `action: 1` (allow) when both match:
```yaml
  URLFilterEnable: true
  URLFilterEnableContentFilter: false
  URLFilterRules:
    - { action: 1, active: true, regex: true, expression: "^https://(.*[.])?google[.]com(/.*)?$" }
    - { action: 1, active: true, regex: true, expression: "^https://(.*[.])?gstatic[.]com(/.*)$" }
    - { action: 0, active: true, regex: true, expression: "^https://gemini[.]google[.]com" }
    - { action: 0, active: true, regex: true, expression: "^https://notebooklm[.]google" }
  newBrowserWindowByLinkPolicy: 1  # open the form in the main window, see below
```
Classroom opens a Google Form in a new browser window. SEB 3.10.3 gives that window the
keyboard without making it active: the form's text fields take typing but show no caret
and no focus underline. With `newBrowserWindowByLinkPolicy: 1` the form replaces Classroom
in the main window and the caret is back (reproduced and fixed on a test VM, 2026-11-21).
With `allowBrowsingBackForward` false, the student cannot return to Classroom afterwards.
`playbooks/seb_classroom.yaml` is the maintained version of this — read it before writing
a new one.

Media capture: `allowVideoCapture`, `allowAudioCapture` (Win 2.1.6+, HTML5).
Audio control: `audioControlEnabled`, `audioMute`, `audioSetVolumeLevel`,
`audioVolumeLevel` (percent, Win 2.2+).

---

## Keys effective on Windows

Defaults in parentheses; **Win only** marks keys with no Mac/iOS equivalent.

**Browser / navigation** — `startURL`, `browserViewMode` (0 window, 1 fullscreen, 2 touch),
`allowBrowsingBackForward` (false), `browserWindowAllowReload` (true), `showReloadButton`
(true), `showReloadWarning` (true), `blockPopUpWindows` (false), `enableZoomPage` (true),
`enableZoomText` (true), `zoomMode` (**Win only**, 0 page / 1 text), `allowFind` (true),
`browserWindowAllowAddressBar` (false), `enableChromeNotifications` (**Win 3.x**, false),
`allowPDFReaderToolbar` (**Win 3.x**, false), `downloadPDFFiles` (false),
`removeBrowserProfile` (**Win only**, true in 3.x), `downloadAndOpenSebConfig` (true),
`enableSebBrowser` (true — disable to use SEB as a pure kiosk launcher),
`newBrowserWindowByLinkPolicy` (0 block, 1 open in the same window, 2 new window; default
2). Secondary windows also read `newBrowserWindowAllowAddressBar`,
`newBrowserWindowAllowReload`, `newBrowserWindowByLinkWidth` and `newBrowserWindowShowURL`
(present in the 3.10.3 Windows config reader, not tested).

**Displays** — `allowedDisplaysMaxNumber` (1), `allowedDisplaysIgnoreFailure`. When the
display query fails SEB refuses to start ("Configurazione del display vietata",
`[DisplayMonitor] Failed to query displays!` in the Runtime log) unless
`allowedDisplaysIgnoreFailure` is true: 3.10.3 behaves as if it defaulted to false. The
query fails on a QEMU/KVM test VM, so set it to true there, never in a lab config.

**Kiosk / desktop** — `createNewDesktop` (**Win only**, true), `killExplorerShell`
(**Win only**, false — use when `createNewDesktop` is false), `allowSwitchToApplications`
(false), `allowVirtualMachine` (false), `setVmwareConfiguration` (**Win only**),
`touchOptimized` (**Win only**), `sebServicePolicy` (**Win only**, 0 ignore / 1 warn /
2 force, default 2), `sebServiceIgnore` (**Win 3.x**), `allowScreenSharing` (false; must be true when Veyon is used),
`allowVideoCapture` / `allowAudioCapture` (Win 2.1.6+, false).

**Keyboard hooks** — Windows only, all require `hookKeys: true` (default true):
`enableEsc` (false), `enableCtrlEsc` (false), `enableAltCtrl` (**true**), `enableAltEsc`
(false), `enableAltMouseWheel`, `enableAltTab` (**true**), `enableAltF4` (false),
`enablePrintScreen` (false), `enableRightMouse` (false), `enableStartMenu` (false),
`enableF1`–`enableF4` (false), `enableF5` (**true**), `enableF6`–`enableF12` (false).
`enableInjected` (Win 3.10.3+; false drops injected keystrokes, Veyon remote control
included).

**Ctrl+Alt+Del security screen** — Windows only, all default false:
`insideSebEnableChangeAPassword`, `insideSebEnableEaseOfAccess`,
`insideSebEnableLockThisComputer`, `insideSebEnableLogOff`, `insideSebEnableShutDown`,
`insideSebEnableStartTaskManager`, `insideSebEnableSwitchUser`,
`insideSebEnableVmWareClientShade`. The `outsideSeb*` variants restore the original
values when SEB quits.

**UI / taskbar** — `showTaskBar` (true), `taskBarHeight` (40), `showSideMenu` (true),
`showTime` (true), `showQuitButton` (Win 3.0+, true), `showBackToStartButton` (Win 3.0+,
true), `showApplicationLogButton` (false, needs `allowApplicationLog`),
`allowApplicationLog` (false), `showInputLanguage` (**Win only**, false), `allowWlan`
(**Win only**, false), `audioControlEnabled` / `audioMute` / `audioSetVolumeLevel`
(Win 2.2, false), `audioVolumeLevel` (25).

**Logging** — `enableLogging` (false), `logDirectoryWin` (**Win only**, Windows path format).

**Session / quit** — `allowQuit` (true; the spec says "currently Mac only" but it is
honoured on Windows), `hashedAdminPassword` / `hashedQuitPassword` (SHA-256 hex),
`quitURL`, `quitURLConfirm` (true), `quitURLRestart` (Win 3.1),
`examSessionClearCookiesOnStart` / `OnEnd` (Win 2.4, true),
`examSessionReconfigureAllow` (Win 3.1, false), `examSessionReconfigureConfigURL`,
`restartExamURL`, `restartExamUseStartURL` (false), `restartExamPasswordProtected` (true),
`ignoreExitKeys` (**Win only**, true), `ignoreQuitPassword` (**Win only**, false),
`exitKey1`/`2`/`3` (**Win only**, virtual key codes).

**Security / exam keys** — `clipboardPolicy` (**Win 3.7+**, 0 allow / 1 block /
2 SEB-only isolated, default 2 — replaces the removed `enablePrivateClipboard`),
`sendBrowserExamKey` (false), `configKeySalt`, `examKeySalt`, `pinEmbeddedCertificates`
(Win 2.2, false), `embeddedCertificates`, `useAsymmetricOnlyEncryption` (Win 2.2, false).

**URL filtering** — `URLFilterEnable` (false), `URLFilterEnableContentFilter` (false),
`URLFilterRules` (array of `{action, expression, regex, active}`).

**Network** — `proxySettingsPolicy` (0 system / 1 SEB), `proxies`.

**SEB Server (Win 3.1+)** — `sebMode` (0 local / 1 server / 2 VDI),
`sebServerConfiguration` (`institution`, `clientName`, `clientSecret`, `apiDiscovery`,
`pingInterval`), `sebServerURL`, `sebServerFallback`, `sebServerFallbackTimeout` (30000),
`sebServerFallbackAttempts` (5), `sebServerFallbackAttemptInterval` (2000).

**Processes** — `permittedProcesses`, `prohibitedProcesses`, `monitorProcesses` (false),
`additionalResources`.

---

## Keys with no effect on Windows — never include

| Key | Reason |
|---|---|
| `allowPreferencesWindow`, `showMenuBar`, `allowSiri`, `allowDictation`, `allowDictionaryLookup` | Mac only |
| `newBrowserWindowByScriptPolicy`, `allowScreenCapture`, `allowWindowCapture`, `blockScreenShotsLegacy` | Mac only |
| `allowDisplayMirroring`, `allowedDisplayBuiltin*` | Mac only (absent from the 3.10.3 Windows config reader) |
| `enableAAC`, `enableMacOSAAC`, `enableAppSwitcherCheck` | Mac only (`enableAAC` also deprecated) |
| `enableBrowserWindowToolbar`, `hideBrowserWindowToolbar` | Mac only |
| `enableJava`, `enableJavaScript`, `enablePlugIns`, `allowFlashFullscreen` | Mac only |
| `enablePrivateClipboard` | Win 2.3–2.4 only, **not in 3.x** — use `clipboardPolicy` |
| `enablePrivateClipboardMacEnforce`, `screenSharingMacEnforceBlocked` | Mac only |
| `logLevel`, `minMacOSVersion`, `forceAppFolderInstall`, `allowUserAppFolderInstall`, `detectStoppedProcess` | Mac only |
| `removeLocalStorage` | Mac only — use `removeBrowserProfile` |
| `copyBrowserExamKeyToClipboardWhenQuitting`, `openDownloads`, `chooseFileToUploadPolicy` | Mac only |
| `URLFilterMessage`, `URLFilterIgnoreList` | Mac / iOS only |
| `showNavigationButtons`, `showSettingsInApp`, `showScrollLockButton`, `enableScrollLock`, `enableDrawingEditor` | iOS only |
| `browserWindowShowURL`, `browserMediaAutoplay`, `startURLAllowDeepLink`, `startURLAppendQueryParameter`, `mobile*` | iOS only |
| `allowUserSwitching` | Present in the spec, not implemented |
| `blacklistURLFilter`, `whitelistURLFilter`, `urlFilterRegex`, `urlFilterTrustedContent` | Windows, but deprecated XULRunner leftovers |

---

## Auditing an existing settings block

Sort each key into three buckets: effective on Windows (with its current value),
ineffective (with the reason from the table above), and worth adding for a managed school
lab. The most common real findings are a `clipboardPolicy` left at its default 2, a
missing `enableAltCtrl: false` (the role baseline keeps it `true` on purpose, for
technicians: decide per lab), and an `enablePrivateClipboard` carried over from a
Windows 2.x config.
