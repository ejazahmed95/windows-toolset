"""The edge of the tool: everything outside it is reached through these.

Actions never start programs themselves; they go through ProcessRunner, so
it can be swapped for a fake. P4 is built on ProcessRunner and reads the text
p4 prints.
"""
import os
import signal
import subprocess
import sys
import threading


class ProcessRunner:
    def run(self, args, cwd=None, env=None, on_line=None, cancel=None, timeout=None):
        """Run a program, hand each output line to on_line, return the exit code."""
        options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" \
            else {"start_new_session": True}
        process = subprocess.Popen(
            [str(arg) for arg in args], cwd=cwd, env=self._env(env),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors="replace", **options)
        finished = threading.Event()
        timed_out = []

        def watch():
            waited = 0.0
            while not finished.wait(0.1):
                waited += 0.1
                if timeout and waited >= timeout:
                    timed_out.append(True)
                if timed_out or (cancel is not None and cancel.is_set()):
                    self._kill_tree(process)
                    return

        threading.Thread(target=watch, daemon=True).start()
        for line in process.stdout:
            if on_line:
                on_line(line.rstrip("\r\n"))
        code = process.wait()
        finished.set()
        if timed_out:
            raise TimeoutError(f"stopped after {timeout} seconds")
        return code

    def start(self, args, cwd=None, env=None):
        """Start a program and do not wait for it."""
        subprocess.Popen([str(arg) for arg in args], cwd=cwd, env=self._env(env))

    def _env(self, extra):
        if not extra:
            return None
        return dict(os.environ, **{key: str(value) for key, value in extra.items()})

    def _kill_tree(self, process):
        if os.name == "nt":
            subprocess.call(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass


class Shell:
    def open(self, path):
        """Open a file or program the way a double-click would."""
        if os.name == "nt":
            os.startfile(path)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])

    def reveal(self, path):
        """Open the folder with the file selected."""
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])


class P4Error(Exception):
    pass


class P4:
    """The p4 command line. Uses the login and workspace `p4 set` shows."""

    CHANGED = (" - updating ", " - added as ", " - deleted as ", " - refreshing ", " - replacing ")

    def __init__(self, process):
        self.process = process

    def _run(self, port, args, on_line=None, cancel=None):
        lines = []

        def keep(line):
            lines.append(line)
            if on_line:
                on_line(line)

        command = ["p4"] + (["-p", port] if port else []) + args
        code = self.process.run(command, on_line=keep, cancel=cancel)
        errors = [line for line in lines if "error" in line.lower() or "failed" in line.lower()]
        if code != 0 and errors:
            raise P4Error(" ".join(errors))
        if code != 0 and not any("up-to-date" in line or "No file(s)" in line for line in lines):
            raise P4Error(lines[-1] if lines else f"p4 exit code {code}")
        return lines

    def sync(self, port, path, label="", on_line=None, cancel=None, preview=False):
        """Sync one path. Returns the files that changed."""
        target = path + (f"@{label}" if label else "")
        args = ["sync"] + (["-n"] if preview else []) + [target]
        lines = self._run(port, args, on_line, cancel)
        return [line.split(" - ")[0] for line in lines
                if any(mark in line for mark in self.CHANGED)]

    def at_label(self, port, path, label=""):
        """True when a sync to this label would change nothing."""
        return not self.sync(port, path, label, preview=True)

    def pending_resolves(self, port, path):
        """The files that still need resolving under a path."""
        lines = self._run(port, ["resolve", "-n", path])
        return [line.split(" - ")[0] for line in lines if " - " in line]


class Ports:
    def __init__(self, process, shell):
        self.process = process
        self.shell = shell
        self.p4 = P4(process)
