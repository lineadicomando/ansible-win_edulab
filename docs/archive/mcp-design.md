# MCP servers: design notes

Rationale behind the behaviour documented in [../mcp.md](../mcp.md).

- **Streaming.** Ansible does not flush its stdout, so over a pipe its output arrives in
  blocks. The runners start it with `PYTHONUNBUFFERED=1` for line-by-line logs, and with
  `stdin=DEVNULL`: the server's stdin is the JSON-RPC stream and must never reach a
  playbook that prompts.
- **Two ways to wait.** MCP cannot wake a client after a call has returned
  (notifications exist only while a request is in flight). `wait_run` is the waiter for
  the agent: it blocks and keeps sending progress notifications so the client does not
  time the call out. The `.done` sentinel is for everything else (shell, editor, agent
  harness): one file to wait on, written after the log is flushed so the waiter finds
  it complete. A `pgrep -f` loop matches its own command line and never ends.
- **Detached runs.** A background run is supervised by a detached copy of `runlog.py` in
  its own session, not by a server thread, so a long run (a Windows Update rebooting for
  half an hour) outlives the server and the chat; its parameters go over stdin, never on
  a command line `ps` would show.
- **Secrets.** The first log line is the command, so a run can be repeated by hand; a
  secret on it would also sit in the process list for the whole run. Hence
  `sensitive_vars` through a private file and masking.
- **`win_powershell`, not `win_shell`.** It returns objects instead of console text: the
  script states its answer (`$Ansible.Result`), reports honestly whether it changed
  anything (`$Ansible.Changed`), and errors come back with exception details instead of
  being guessed from an exit code. Folding identical results keeps a lab of 25 PCs to a
  few lines.
- **Argument validation.** Unknown arguments are refused: a misspelt limit used to be
  dropped and the run went ahead on the default group.
