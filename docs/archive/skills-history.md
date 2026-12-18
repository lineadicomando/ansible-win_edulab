# Skills: history

Background of rules in `.claude/skills/`, not needed day to day.

- **Filesystem check after `off`** (skills `win-workman-pkg-test`, `win-workman-schema`):
  `dbeaver` passed `off` and `info` while leaving 177 MB behind, and another role passed
  steps 9-10 of the lifecycle with 400 MB on disk: the NSIS uninstaller was reported
  done while still running, and `cleanup_registry_key` had already removed the entry
  `info` reads. Hence step 11 and `uninstall_via_helper: true` on every NSIS role.
- **GitHub asset `digest`** (skill `win-workman-pkg-update`): checked byte for byte
  against the recorded checksum on the `notepadpp` 8.9.5 bump; it saves a
  multi-hundred-MB download per bump.
- **Scraped versions**: sorting the matches of Vivaldi's download page surfaced
  `5.6.2867.62` beside `8.2.4133.52`: download pages also list archived releases.
- **Veyon key import**: before win_workman v0.27.0, on Veyon 4.11.5, the
  `0xC0000005` exit code of every `veyon-cli` command made the role read the installed
  key as missing, and `veyon-config` failed with `Import failed ... key files already
  exist`. Fixed in v0.27.0 by reading `[OK]` lines and output instead of exit codes.
- **`seb-config_key`**: before win_workman v0.29.0 it printed a hash of the `.seb` file,
  which did not match the Config Key SEB and Moodle derive.
- **SEB and Google Forms**: the missing caret in a form opened from Classroom in a new
  window, and the fix `newBrowserWindowByLinkPolicy: 1`, were reproduced on a test VM
  with SEB 3.10.3 on 2026-11-21.
