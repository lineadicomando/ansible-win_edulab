# Building the image by hand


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
