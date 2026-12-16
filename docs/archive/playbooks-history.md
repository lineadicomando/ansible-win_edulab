# Playbooks: history

Background of rules in `docs/playbooks.md`, not needed day to day.

- **`wu_run` on Wi-Fi**: with 27 laptops at forks 35, four timed out downloading the same
  cumulative (`0x8024401C`). Hence the advice of forks 5–8, the retry of timed-out
  downloads and the stall watch (`win_workman_wu_stall_timeout`): the Windows Update
  agent waits for ever on a dropped connection.
- **`autologon`**: before win_workman v0.24.0 the account defaulted to the connection
  account; since then it must be set (`win_workman_autologon_user`, `_password`).
- **`wf_tolerant` on the workflow**: workflow-level extra variables need a cockpit-fleet
  released after 0.4.0; before that only templates and variable sets carried them.
- **`maint_wim_repair`**: earlier versions copied the image to `C:\win_workman_repair`,
  writable by users; now it goes under the remote temporary directory (SYSTEM and
  Administrators only). Delete the old folder if a failed run left it behind.
