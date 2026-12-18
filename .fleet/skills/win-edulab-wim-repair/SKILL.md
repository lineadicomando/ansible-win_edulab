---
name: win-edulab-wim-repair
description: Repairing the component store of Windows (DISM /RestoreHealth) when
  Windows Update is not enough - errors 0x800f081f, 0x800f0915, 0x800f0906, "the
  source files could not be found" - which source to use, and how to have an
  install.wim built from UUP dump on a Windows PC set apart. Read it before proposing
  a source, an ISO or uupdump.net.
---

# Repairing Windows with an image

DISM takes a component only from a copy of the **very same version**. An image of an
older build repairs what no cumulative has changed, and fails on the rest. The version
needed can be **older than the build**: Windows' deep cleanup has deleted files of 24H2
base components on some PCs (26100.1455–1742) that only the **26100.1742** image repairs; Windows
Update does not serve them.

## The order

1. `maint_wim_scan.yaml` (after a reboot), `sysinfo.yaml`: which PCs are *repairable*
   (the scan does not fail them: read its `Image health` line host by host), their
   exact build (`26200.10075`), language and edition. Not repairable: no source
   helps. The scan names the versions of the damaged components and a suggested
   source (`Versions`, `SuggestedSource`): choose the image by that, not by the build.
   `26100.1742`: that image alone. `<build>, then 26100.1742`: two repairs in that
   order, never the 1742 alone (it left inconsistent attributes on such a PC).
2. `maint_wim_repair.yaml` from **Windows Update**, with no source.
3. A **cumulative update** that is missing: `wu_run.yaml`, then scan again. Installing
   a newer one replaces many of the damaged components.
4. A **Microsoft ISO** of the build, when there is one: `maint_wim_repair.yaml` with
   `wim_repair_image` the name of the `.iso` in the `win_iso` folder of the store,
   as it is: no extraction, the playbook copies it to the PC and mounts it there. The
   edition is the PC's own; `win_workman_wim_repair_edition` (index, name or edition
   ID) only to use another. The run says the build of the image beside the PC's.
5. **UUP dump**, only when the ones above failed, and said so to the person: it is a
   community site, not Microsoft's, and its converter runs as administrator.

## With UUP dump

Never download or run anything from it on the controller or on a PC in use, nor with
ad-hoc commands: the playbook reads addresses and digests by itself and checks them.
Reading its pages to find a build is fine where the web is allowed.

1. A Windows 10 or 11 PC or VM **set apart**, in the inventory, with 60 GB free and
   nobody on it. If there is none, say so and what is needed (a VM will do): do not pick
   a PC of the lab without the person's word.
2. `uup_wim_build.yaml` with `uup_wim_action` *search* and the build, then *build*.
   Two to three hours: launch it and follow the run. A run lost half way is launched
   again the same: it follows the build under way.
3. `maint_wim_repair.yaml` with `wim_repair_image`
   `install-<build>-<lang>-<edition>.wim`, limited to the PCs of **that** build found
   repairable: the image (7 GB) is copied to each. One PC first, then the others.
4. `maint_wim_scan.yaml` again: *Healthy* is the only proof; after a 26100.1742
   repair, once more after a reboot and the next automatic maintenance. To see what
   Windows did meanwhile (deep cleanups with the packages they pruned, by build;
   updates, reboots): `win_wm.yaml` with `todo` `wim-history` and
   `win_workman_wim_history_since` (`yyyy-MM-dd`; empty: 7 days).
5. Remove the image from the store, *clean* the host if a build failed, and write the
   report (skill win-edulab-reports).

## Doing it by hand

When there is no template, the person can do it on a Windows PC of theirs, as
administrator: download the package for the build, language and edition from
uupdump.net ("Download and convert to ISO", with updates), unpack it in a path with no
spaces, run `uup_download_windows.cmd`; from the ISO take `sources\install.wim`. Nothing
else to install: the package brings its tools, and 7-Zip or Explorer opens the ISO.
Then, on the PC to repair:

```
DISM /Online /Cleanup-Image /RestoreHealth /Source:wim:C:\path\install.wim:1 /LimitAccess
DISM /Online /Cleanup-Image /ScanHealth
sfc /scannow
```
