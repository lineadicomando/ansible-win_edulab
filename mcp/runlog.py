# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-run log files for the MCP Ansible runners.

Each run streams its output to <root>/logs/<timestamp>-<label>.log while it is
still running, and repoints <root>/logs/latest.log at it, so that a
`tail -F logs/latest.log` left open in a terminal shows what the MCP tools are
doing instead of nothing at all until the run ends.

`run_logged_async` additionally turns that same stream into MCP progress
notifications, so a client that renders them shows the current task while the
playbook runs rather than only its result at the end.

A run that carries secrets names them in `redact`. Its extra vars then reach
ansible through a private file instead of the command line, where any user of
the machine could read them in the process list, and the secrets are masked in
the log. The log directory and the logs are private to their owner.

Configuration comes from the environment:
  ANSIBLE_MCP_LOG_DIR  (optional) log directory, default <root>/logs
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shlex
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Coroutine, Iterable
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

logger = logging.getLogger(__name__)

# Runs kept in the log directory; older ones are dropped as new runs start.
KEEP_LOGS = 50

# Seconds between progress notifications. Ansible emits a line per host per
# task, which on a full lab is far more than a progress bar can use: lines are
# folded into one message per interval instead.
PROGRESS_INTERVAL = 1.0

# How often await_run looks at a running log. Ansible runs take minutes, so a
# couple of seconds of latency costs nothing and keeps the polling cheap.
WAIT_POLL_INTERVAL = 2.0

# Most characters of a run's output one tool result carries. A loop over
# thousands of items prints a line or more for each, and its final result
# repeats them all on one line: returned whole, a large enough output costs the
# client its connection. The log on disk is always complete.
MAX_OUTPUT_CHARS = 40000
MAX_LINE_CHARS = 4000

# Lines await_run reads per poll to keep its progress summary current. Higher
# than any single poll can produce, so the summary never falls behind.
WAIT_PROGRESS_LINES = 10000

NotifyFn = Callable[[int, str], Coroutine[Any, Any, None]]


class RunResult(NamedTuple):
    output: str
    returncode: int
    log_path: Path
    timed_out: bool


def redactor(redact: list[str] | None) -> Callable[[str], str]:
    """Replace known secret values wherever they appear on their way out."""
    values: set[str] = set()
    for value in redact or []:
        if value:
            # Inside the JSON of an -e argument the value is escaped.
            values.update((value, json.dumps(value)[1:-1], json.dumps(value, ensure_ascii=False)[1:-1]))
    ordered = sorted(values, key=len, reverse=True)
    if not ordered:
        return lambda text: text

    def hide(text: str) -> str:
        for value in ordered:
            text = text.replace(value, "********")
        return text

    return hide


def secret_strings(value: Any) -> list[str]:
    """Every scalar inside value, as the text it takes in a log.

    For variables that are secret as a whole: whatever they hold, however
    nested, is to be masked.
    """
    if isinstance(value, dict):
        return [text for item in value.values() for text in secret_strings(item)]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in secret_strings(item)]
    if isinstance(value, bool) or value is None:
        return []
    return [str(value)] if str(value) else []


def unsafe_extra_vars(value: Any) -> str:
    """value as the text of an -e argument, every string tagged !unsafe.

    Ansible renders extra vars as templates: a password holding '{#' would fail
    the run, and '{{ lookup(...) }}' would run on the controller. A caller's
    values are data, so each string is marked as never to be templated. The
    text is YAML in flow style (JSON plus tags), read the same inline or from
    the private file of a run with secrets.
    """
    if isinstance(value, dict):
        items = (f"{json.dumps(str(k))}: {unsafe_extra_vars(v)}" for k, v in value.items())
        return "{" + ", ".join(items) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(unsafe_extra_vars(item) for item in value) + "]"
    if isinstance(value, str):
        return f"!unsafe {json.dumps(value)}"
    return json.dumps(value)


def _shield(cmd: list[str]) -> tuple[list[str], list[str]]:
    """Move the inline extra vars of cmd into private files.

    Returns the command to execute and the files to remove once it has run.
    mkstemp creates them readable by their owner only.
    """
    shielded: list[str] = []
    files: list[str] = []
    for index, token in enumerate(cmd):
        if index and cmd[index - 1] == "-e" and not token.startswith("@"):
            fd, name = tempfile.mkstemp(prefix="ansible-mcp-", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(token)
            files.append(name)
            token = f"@{name}"
        shielded.append(token)
    return shielded, files


def _private(path: str | Path, flags: int) -> int:
    return os.open(path, flags, 0o600)


def _slug(label: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", label).strip("_")[:60] or "run"


def log_dir(root: Path) -> Path:
    directory = Path(os.environ.get("ANSIBLE_MCP_LOG_DIR") or root / "logs")
    directory.mkdir(parents=True, exist_ok=True)
    try:
        # Logs record what was run and what it answered: owner only.
        directory.chmod(0o700)
    except OSError:
        pass
    return directory


def done_path(log_path: Path) -> Path:
    """The sentinel a finished run leaves next to its log.

    A watcher outside this process — a shell loop, an editor, the agent
    harness — needs one cheap, unambiguous thing to wait on. Waiting on the
    runner process instead is easy to get wrong; waiting on a file is not.
    """
    return log_path.with_name(log_path.name + ".done")


def pid_path(log_path: Path) -> Path:
    """Where the process writing a run's log records who it is.

    A run whose runner dies (killed, out of memory, the machine rebooted)
    never writes its end marker, and would read as running forever. While the
    run goes, this file names the runner: pid and start time, so a pid reused
    by another process does not count as the runner still alive.
    """
    return log_path.with_name(log_path.name + ".pid")


def _start_time(pid: int) -> str:
    """The start time of a process, in clock ticks since boot; "" if unknown."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return ""
    # The command name, field 2, may hold spaces: count from its closing ')'.
    return stat.rsplit(")", 1)[-1].split()[19]


def _write_pid(log_path: Path, pid: int) -> None:
    try:
        with open(pid_path(log_path), "w", encoding="utf-8", opener=_private) as handle:
            handle.write(f"{pid} {_start_time(pid)}\n")
    except OSError:
        logger.debug("could not record the runner of %s", log_path.name, exc_info=True)


def _runner_alive(log_path: Path) -> bool:
    """False only when the runner recorded for this log is known to be gone."""
    try:
        pid_text, _, started = pid_path(log_path).read_text().strip().partition(" ")
        pid = int(pid_text)
    except (OSError, ValueError):
        # No record: a run from before records were kept, or one whose runner
        # has not started writing yet. Nothing says it is gone.
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return not started or _start_time(pid) in ("", started)


def _prune(directory: Path) -> None:
    for stale in sorted(directory.glob("20*.log"), reverse=True)[KEEP_LOGS:]:
        # The sentinel goes with the log it belongs to, or it outlives it.
        for path in (stale, done_path(stale), pid_path(stale)):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass


def _point_latest_at(path: Path) -> None:
    """Repoint logs/latest.log at this run, without ever leaving it missing."""
    tmp = path.parent / ".latest.log.tmp"
    try:
        tmp.unlink(missing_ok=True)
        tmp.symlink_to(path.name)
        os.replace(tmp, path.parent / "latest.log")
    except OSError:
        pass


# "TASK [role : name] ******" and "ok: [student01]" / "fatal: [teacher]: UNREACHABLE!".
_TASK_RE = re.compile(r"^(?:TASK|HANDLER) \[(?P<name>.+?)\] \*+\s*$")
_HOST_RE = re.compile(
    r"^(?P<status>ok|changed|failed|fatal|skipping|unreachable): \[(?P<host>[^ \]]+)"
)
_BAD_STATUS = {"failed", "fatal", "unreachable"}


class ProgressSummary:
    """Folds ansible-playbook output lines into one-line progress messages.

    Returns None for lines that say nothing new, so callers can ignore the
    banners, the included-file lines and the per-host recap table.
    """

    def __init__(self) -> None:
        self.task: str | None = None
        self.hosts = 0
        self.failed = 0

    def feed(self, line: str) -> str | None:
        line = line.rstrip("\n")

        task = _TASK_RE.match(line)
        if task:
            # "role_name : Human task name" reads better as just the task name.
            self.task = task.group("name").split(" : ")[-1]
            self.hosts = 0
            self.failed = 0
            return self.task

        host = _HOST_RE.match(line)
        if host:
            self.hosts += 1
            if host.group("status") in _BAD_STATUS:
                self.failed += 1
            return self._message(host.group("host"))

        if line.startswith("PLAY RECAP"):
            self.task = None
            return "PLAY RECAP"

        return None

    def _message(self, host: str) -> str:
        detail = f"{self.hosts} host" + (f", {self.failed} failed" if self.failed else "")
        return f"{self.task} — {host} ({detail})" if self.task else f"{host} ({detail})"


def new_log_path(root: Path, label: str) -> Path:
    """Reserve the log file for a run that is about to start."""
    directory = log_dir(root)
    _prune(directory)
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    path = directory / f"{stamp}-{_slug(label)}.log"
    # Two runs of the same thing within one second must not share a log file.
    attempt = 1
    while path.exists():
        attempt += 1
        path = directory / f"{stamp}-{_slug(label)}.{attempt}.log"
    # Claim the name now: a background run hands it out before writing to it.
    path.touch(mode=0o600)
    # latest.log points at the run from the moment it exists: a run_status
    # right after a background start must not read the previous run.
    _point_latest_at(path)
    return path


def _write_done(path: Path, returncode: int, note: str) -> None:
    """Drop the end-of-run sentinel, after the log has been flushed.

    Order matters: whoever the sentinel wakes must find the log complete, not
    still missing its last lines. Failing to write it is not worth losing a
    run's result over — the end marker in the log says the same thing.
    """
    try:
        done_path(path).write_text(f"{returncode} {note}".strip() + "\n", encoding="utf-8")
    except OSError:
        logger.debug("could not write the done sentinel for %s", path.name, exc_info=True)


def run_logged(
    cmd: list[str],
    root: Path,
    label: str,
    timeout: int | None = None,
    on_line: Callable[[str], None] | None = None,
    path: Path | None = None,
    env: dict[str, str] | None = None,
    redact: list[str] | None = None,
) -> RunResult:
    """Run cmd, tee its output to a per-run log file, and return the result.

    The output is written line by line as it arrives, so the log file is
    readable while the playbook is still running. Each line is also handed to
    on_line, if given, from this thread. The values in redact are masked in
    the log and in the returned output.
    """
    if path is None:
        path = new_log_path(root, label)

    hide = redactor(redact)
    shield_files: list[str] = []
    chunks: list[str] = []
    killed = threading.Event()
    timer: threading.Timer | None = None

    with open(path, "w", encoding="utf-8", errors="replace", opener=_private) as log:
        # The command line goes in the log so a run can be reproduced by hand;
        # with secrets in it, the log shows it masked and the real one keeps
        # its extra vars off argv.
        log.write(f"$ {shlex.join(hide(token) for token in cmd)}\n")
        if redact and any(
            index and cmd[index - 1] == "-e" and not token.startswith("@")
            for index, token in enumerate(cmd)
        ):
            log.write("# extra vars passed through a private file, secrets masked\n")
        log.write("\n")
        log.flush()
        _point_latest_at(path)
        _write_pid(path, os.getpid())

        proc: subprocess.Popen[str] | None = None
        returncode = -1
        try:
            # Inside the try: a command that cannot even start must still
            # terminate its own log, or it reads as running forever.
            run_cmd = cmd
            if redact:
                run_cmd, shield_files = _shield(cmd)
            proc = subprocess.Popen(
                run_cmd,
                cwd=str(root),
                # Ansible leaves flushing to the system (see Display.display),
                # so over a pipe its output would only reach us in blocks:
                # unbuffer it.
                env=dict(os.environ, PYTHONUNBUFFERED="1", **(env or {})),
                # The MCP server's own stdin is the JSON-RPC stream: never hand
                # it to a playbook that decides to prompt.
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                bufsize=1,
            )

            if timeout:
                def _kill() -> None:
                    killed.set()
                    proc.kill()

                timer = threading.Timer(timeout, _kill)
                timer.start()

            for line in proc.stdout:
                line = hide(line)
                log.write(line)
                log.flush()
                chunks.append(line)
                if on_line is not None:
                    on_line(line)
            returncode = proc.wait()
        except Exception as exc:
            log.write(f"\n[runner error] {exc!r}\n")
            raise
        finally:
            if timer:
                timer.cancel()
            if proc is not None and proc.stdout is not None:
                proc.stdout.close()
            for name in shield_files:
                try:
                    os.unlink(name)
                except OSError:
                    pass
            # Always leave the marker behind, even on the way out of an
            # exception: an unterminated log reads as a run still going.
            timed_out = killed.is_set()
            note = f" (timed out after {timeout}s)" if timed_out else ""
            log.write(f"\n--- exit code {returncode}{note} ---\n")
            log.flush()
            _write_done(path, returncode, note)
            pid_path(path).unlink(missing_ok=True)

    return RunResult("".join(chunks), returncode, path, timed_out)


async def _pump(queue: asyncio.Queue[str | None], notify: NotifyFn) -> None:
    """Turn queued output lines into at most one notification per interval."""
    summary = ProgressSummary()
    loop = asyncio.get_running_loop()
    sent = 0
    pending: str | None = None
    last = 0.0

    while True:
        try:
            # The timeout doubles as a tick, so the last line of a quiet
            # stretch still gets sent instead of waiting for the next one.
            line = await asyncio.wait_for(queue.get(), timeout=PROGRESS_INTERVAL)
        except TimeoutError:
            line = ""
        if line is None:
            break
        if line:
            message = summary.feed(line)
            if message:
                pending = message
        now = loop.time()
        if pending and now - last >= PROGRESS_INTERVAL:
            sent += 1
            if not await _notify(notify, sent, pending):
                return
            pending, last = None, now

    if pending:
        await _notify(notify, sent + 1, pending)


async def _notify(notify: NotifyFn, progress: int, message: str) -> bool:
    """Send one progress notification. False means: stop trying.

    A client that asked for progress but cannot take it must not be able to
    fail the run it asked about.
    """
    try:
        await notify(progress, message)
    except Exception:
        logger.debug("progress notification failed; giving up", exc_info=True)
        return False
    return True


async def run_logged_async(
    cmd: list[str],
    root: Path,
    label: str,
    notify: NotifyFn | None = None,
    timeout: int | None = None,
    env: dict[str, str] | None = None,
    redact: list[str] | None = None,
) -> RunResult:
    """run_logged in a worker thread, reporting progress through notify."""
    if notify is None:
        return await asyncio.to_thread(
            run_logged, cmd, root, label, timeout, env=env, redact=redact
        )

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[str | None] = asyncio.Queue()

    def on_line(line: str) -> None:
        # Called from the reader thread: hand the line to the loop, don't touch
        # the queue directly.
        loop.call_soon_threadsafe(queue.put_nowait, line)

    pump = asyncio.create_task(_pump(queue, notify))
    try:
        return await asyncio.to_thread(
            run_logged, cmd, root, label, timeout, on_line, env=env, redact=redact
        )
    finally:
        queue.put_nowait(None)
        await pump


# The marker run_logged leaves behind; its absence is what "still running" means.
_DONE_RE = re.compile(r"^--- exit code (?P<code>-?\d+)(?P<note>[^-]*)---\s*$")


class RunStatus(NamedTuple):
    run: str
    running: bool
    exit_code: int | None
    note: str
    lines: list[str]
    next_line: int
    total_lines: int


def start_logged(
    cmd: list[str],
    root: Path,
    label: str,
    timeout: int | None = None,
    env: dict[str, str] | None = None,
    redact: list[str] | None = None,
) -> Path:
    """Start cmd in the background and return its log path straight away.

    The caller polls the log through read_log instead of waiting. The run is
    supervised by a detached copy of this module (see _supervise) in a session
    of its own, not by a thread of the MCP server: a run over a whole lab, or
    a Windows Update that reboots for half an hour, outlives the server and
    the chat session that started it, and still ends with its log marker and
    sentinel. The run's parameters go over stdin, never on a command line that
    ps would show, since they can carry secrets.
    """
    path = new_log_path(root, label)
    spec = {
        "cmd": cmd,
        "root": str(root),
        "label": label,
        "timeout": timeout,
        "path": str(path),
        "env": env,
        "redact": redact,
    }
    supervisor = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "--supervise"],
        cwd=str(root),
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        text=True,
        start_new_session=True,
    )
    # Recorded here too, before the supervisor gets to it: one that dies on
    # its way up must not leave a run that reads as starting forever.
    _write_pid(path, supervisor.pid)
    try:
        supervisor.stdin.write(json.dumps(spec))
        supervisor.stdin.close()
    except OSError:
        logger.exception("could not hand the run to its supervisor: %s", path.name)
    # Reap it when it ends, or it lingers as a zombie while the server lives.
    threading.Thread(target=supervisor.wait, name=f"reap:{path.stem}", daemon=True).start()
    return path


def resolve_run(root: Path, run: str) -> Path:
    """Map a run name to its log file, refusing anything outside the log dir."""
    directory = log_dir(root)
    name = Path(run or "latest").name  # never let a run name walk the tree
    if not name.endswith(".log"):
        name += ".log"
    path = directory / name
    if not path.exists():
        raise FileNotFoundError(f"No run named {name!r} in {directory}")
    return path


def read_log(root: Path, run: str = "latest", since_line: int = 0, max_lines: int = 200) -> RunStatus:
    """Read a run's log from since_line, and say whether it is still going."""
    path = resolve_run(root, run)
    text = path.read_text(encoding="utf-8", errors="replace")
    all_lines = text.splitlines()

    running, exit_code, note = True, None, ""
    for line in reversed(all_lines[-3:]):
        done = _DONE_RE.match(line)
        if done:
            running = False
            exit_code = int(done.group("code"))
            note = done.group("note").strip()
            break

    if running and not _runner_alive(path):
        # Read again: the runner may have written its marker and exited
        # between the first read and the check.
        all_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        running, exit_code = False, -1
        note = "(runner gone: the run was killed or the machine restarted before it ended)"
        for line in reversed(all_lines[-3:]):
            done = _DONE_RE.match(line)
            if done:
                exit_code = int(done.group("code"))
                note = done.group("note").strip()
                break

    start = max(0, since_line)
    lines = all_lines[start : start + max_lines]
    # resolve_run followed the symlink for "latest": report the real run name.
    return RunStatus(
        run=path.resolve().name,
        running=running,
        exit_code=exit_code,
        note=note,
        lines=lines,
        next_line=start + len(lines),
        total_lines=len(all_lines),
    )


async def await_run(
    root: Path,
    run: str = "latest",
    timeout: float = 900.0,
    since_line: int = 0,
    max_lines: int = 200,
    notify: NotifyFn | None = None,
) -> RunStatus:
    """Wait for a run to finish, then report it exactly as read_log would.

    Returns as soon as the log carries its end marker, or when timeout expires.
    A returned status still marked running means the wait ran out, not that the
    run went wrong: call again to keep waiting.

    While waiting it keeps sending progress notifications, which is what stops
    a client from timing the call out halfway through a long playbook.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + max(0.0, timeout)
    summary = ProgressSummary()
    cursor = since_line
    message = "waiting"
    wanted = notify is not None

    while True:
        seen = await asyncio.to_thread(read_log, root, run, cursor, WAIT_PROGRESS_LINES)
        for line in seen.lines:
            message = summary.feed(line) or message
        cursor = seen.next_line

        remaining = deadline - loop.time()
        if not seen.running or remaining <= 0:
            break

        if wanted:
            wanted = await _notify(notify, cursor, message)
        await asyncio.sleep(min(WAIT_POLL_INTERVAL, remaining))

    # The caller asked for a window of its own; the one used for progress was
    # a different, larger one.
    return await asyncio.to_thread(read_log, root, run, since_line, max_lines)


def _clip_line(line: str) -> str:
    if len(line) <= MAX_LINE_CHARS:
        return line
    # Both ends: a failed task's message can sit at either one of its result.
    half = MAX_LINE_CHARS // 2
    return f"{line[:half]} [... {len(line) - 2 * half} more characters in the log ...] {line[-half:]}"


def clip_output(output: str) -> str:
    """A finished run's output, cut to what a tool result can carry.

    Over the limit, the middle goes: the start says what ran, and the end, which
    gets most of the room, holds the failures and the recap.
    """
    lines = [_clip_line(line) for line in output.splitlines()]
    if sum(len(line) + 1 for line in lines) <= MAX_OUTPUT_CHARS:
        return "\n".join(lines) + ("\n" if output.endswith("\n") else "")

    def fitting(candidates: Iterable[str], room: int) -> int:
        count = 0
        for line in candidates:
            room -= len(line) + 1
            if room < 0:
                break
            count += 1
        return count

    head = fitting(lines, MAX_OUTPUT_CHARS // 4)
    tail = fitting(reversed(lines), MAX_OUTPUT_CHARS - MAX_OUTPUT_CHARS // 4)
    cut = len(lines) - head - tail
    return "\n".join(
        [*lines[:head], "", f"[... {cut} lines left out: the log has them all ...]", "", *lines[-tail:]]
    ) + "\n"


def _fit_status(status: RunStatus) -> RunStatus:
    """status with only the lines a tool result can carry; the rest is for the next call."""
    lines: list[str] = []
    room = MAX_OUTPUT_CHARS
    for line in map(_clip_line, status.lines):
        room -= len(line) + 1
        if room < 0:
            break
        lines.append(line)
    return status._replace(lines=lines, next_line=status.next_line - len(status.lines) + len(lines))


def format_status(status: RunStatus, tool: str = "run_status") -> str:
    """Render a RunStatus for an MCP tool result."""
    status = _fit_status(status)
    if status.running:
        state = "running"
    else:
        state = f"finished (exit code {status.exit_code})"
        if status.note:
            state += f" {status.note}"

    shown = f"lines {status.next_line - len(status.lines) + 1}-{status.next_line}" if status.lines else "no new lines"
    header = f"run: {status.run}\nstatus: {state}\n{shown} of {status.total_lines}"
    body = "\n".join(status.lines)

    remaining = status.total_lines - status.next_line
    if remaining > 0:
        footer = f"[{remaining} more lines] {tool}(run=\"{status.run}\", since_line={status.next_line})"
    elif status.running:
        footer = f"[still running] {tool}(run=\"{status.run}\", since_line={status.next_line})"
    else:
        footer = "[end of run]"

    return "\n\n".join(part for part in (header, body, footer) if part)


def _supervise() -> None:
    """Entry point of the detached process start_logged spawns.

    Reads the run spec from stdin and runs it to the end. A run that fails
    before run_logged can terminate its log still gets the marker and the
    sentinel here, so it never reads as going on forever.
    """
    spec = json.loads(sys.stdin.read())
    path = Path(spec["path"])
    try:
        run_logged(
            spec["cmd"],
            Path(spec["root"]),
            spec["label"],
            spec.get("timeout"),
            path=path,
            env=spec.get("env"),
            redact=spec.get("redact"),
        )
    except Exception as exc:
        # run_logged already wrote the marker unless it failed before starting.
        if not done_path(path).exists():
            with open(path, "a", encoding="utf-8", opener=_private) as log:
                log.write(f"\n[runner error] {exc!r}\n\n--- exit code -1 ---\n")
            _write_done(path, -1, "")
        raise


if __name__ == "__main__" and sys.argv[1:] == ["--supervise"]:
    _supervise()
