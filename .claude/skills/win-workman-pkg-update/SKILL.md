---
name: win-workman-pkg-update
description: Bumping a win_workman package role to a newer upstream version — version and sha256 sources per vendor, vars/main.yaml fields, test, commit, patch release and pin with tools/release.sh
---

# Bumping a win_workman package role

A bump changes the installer filename, `version`, URL and sha256 in `vars/main.yaml`;
`searchName`, `install_args`, `uninstall_args`, `uninstall_valid_rc`, `cleanup_paths`
and hooks stay unless the test fails (a new major is the usual reason). Field meanings:
**win-workman-schema**; the role page needs no edit unless behaviour changes (it holds
no installer name or version).

The collection is its own repo (symlinked, `CLAUDE.local.md`): a role edit leaves this
project's `git status` clean. Run git inside
`ansible_collections/lineadicomando/win_workman`.

## Procedure

1. **Read** the whole `roles/<role>/vars/main.yaml`. Templated URLs are built from
   version variables (`firefox`, `opera`, `libreoffice`, `laragon`, `galene`, `winrar`,
   `vcredist14`): there the bump is the variable, and a `sed` on the literal does
   nothing.
2. **Latest version**: table below. Download pages list old releases too (Vivaldi showed
   `5.6…` beside `8.2…`): sort, check plausibility, cross-check `last-modified`:
   `curl -sIL --max-time 30 "<url>" | grep -iE '^(HTTP|content-length|last-modified)'`.
3. **sha256 without downloading.** GitHub releases: the API asset `digest` is exactly
   the schema value:

   ```bash
   curl -s "https://api.github.com/repos/<owner>/<repo>/releases/tags/<tag>" |
     python3 -c "import json,sys; d=json.load(sys.stdin); [print(a['name'], a.get('digest')) for a in d['assets']]"
   ```

   Others: probe a sidecar (`for s in .sha256 .sha256sum .asc; do echo "$(curl -s -o
   /dev/null -w '%{http_code}' -IL --max-time 15 "<url>$s") $s"; done`); only without
   one, download to `/tmp`, `sha256sum`, delete.
4. **Edit**: `package.setup_file` = `files[].filename`, `package.version` (upgrade
   comparison), `files[].url` (ends with `filename`), `files[].checksum`
   (`sha256:<hex>`, lowercase). A `sed` over the old version string catches filename, url
   and `setup_file`; `version:` and `checksum:` need their own. Arch-aware roles (`seb`,
   `edge`, `p7zip`, `gcpw`, `chrome`, `firefox`) keep `url`/`checksum` as per-arch dicts
   indexed by their `_arch` variable: **every** architecture needs its hash.
5. **Test** from `baseline` (**win-workman-pkg-test**, the whole sequence with the
   filesystem check). A green `download` proves the checksum (`get_url` fails on a
   mismatch). On a major jump watch `install_args` and the uninstall path.
6. **Commit** in the collection: `Update Vivaldi to 8.2.4133.52`; the body says where the
   checksum came from and that the lifecycle test passed. `git push origin main`.
7. **Release and pin**: cockpit-fleet reinstalls collections only when this project's
   `requirements.yaml` changes, so a bump without a release never reaches the labs.
   Once, after the last bump of the session, from the collection:

   ```bash
   tools/release.sh patch --pin ~/Progetti/ansible-win_edulab/requirements.yaml \
     --trailer "Co-Authored-By: <the attribution line of the session>"    # --dry-run first if unsure
   ```

   `minor` for a new role, action or default. It refuses uncommitted changes (both
   trees) or a `main` not level with origin, pushes branch and tag in one atomic push
   (never push them separately: the GitHub mirror drops the tag), then commits and
   pushes the pin. The pin points at github.com: before syncing cockpit-fleet,
   `git ls-remote --tags https://github.com/lineadicomando/ansible-collection-win_workman.git vX.Y.Z`.
   `CHANGELOG.md` (*Upgrade notes*) only for what a user must act on; a plain bump needs
   none.

## Version and checksum sources

| Vendor / roles | Version source | sha256 without downloading |
|---|---|---|
| GitHub releases — `audacity`, `dbeaver`, `embarcadero_devcpp`, `git`, `goldendict`, `laragon`, `netbeans`, `notepadpp`, `ntop`, `peazip`, `powertoys`, `redpanda_cpp`, `rustdesk`, `seb`, `tinycad`, `veyon`, `windirstat`, `winfsp`, `winmerge`, `zed` | `/releases/latest` or the API `tags` endpoint | **yes**: asset `digest` |
| `vscode` | `update.code.visualstudio.com/api/update/win32-x64/stable/latest` | **yes**: same JSON has `productVersion`, `url`, `sha256hash` |
| `firefox` | `download-installer.cdn.mozilla.net/pub/firefox/releases/` | **yes**: `<version>/SHA256SUMS` |
| `python310`…`python315` | `python.org/ftp/python/` listing | no (`.sha256` 404; release page has md5 only) |
| Vivaldi | `vivaldi.com/download/` (lists old versions: filter) | no |
| Blender | `download.blender.org/release/` | no |
| `libreoffice` (branches still, fresh) | `download.documentfoundation.org/libreoffice/stable/` (current of each branch; `testing/` is pre-release) | **yes**: `download.documentfoundation.org/.../<file>.msi.sha256` (not `.sha256sum`, not on every mirror); the role downloads from `downloadarchive.documentfoundation.org/libreoffice/old/<full version>/`, which keeps every release |
| `vlc` | `download.videolan.org/pub/videolan/vlc/` (`last/`) | **yes**: `<version>/win64/<file>.exe.sha256` |
| `vcredist14` | redirect of `https://aka.ms/vc14/vc_redist.x64.exe` (`curl -sIL`); download (~19 MB), `ProductVersion` of its version resource = DisplayVersion | **yes**: the final `download.visualstudio.microsoft.com/download/pr/<guid>/<SHA256>/VC_redist.x64.exe` carries it (lowercase). Pin that permalink, not `aka.ms`; version in `win_workman_vcredist14_version` |
| Evergreen URLs — `chrome`, `edge`, `gcpw`, `googledrive`, `brave`, `postman` | no version in the URL: vendor release notes, or install and `info` | n/a: the file changes silently. `chrome` omits `checksum`; `edge` keeps one, re-hash at every bump |
| `autocadlt2026` | download portal, per-locale URLs | no: multi-part archives, hash each part |

`zed` (`usr` schema): bump `usr.setup_file`, `usr.version`, `files[0].filename` (keep
the version in it: upstream is always `Zed-x86_64.exe`), `url`, `checksum`;
`usr.uninstall_key` stays. `usr-on` stages the new version; users upgrade at next logon.

An MSI needing a new `ProductCode`: extract it with `python3` + `olefile` (no msitools
here).
