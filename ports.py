"""The edge of the tool: everything outside it is reached through these.

Actions never start programs themselves; they go through ProcessRunner, so
it can be swapped for a fake. P4 and Git are built on ProcessRunner and read
the text p4 and git print.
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
    """The p4 command line, for any number of servers.

    A server is a dict from settings: { port, user, workspace }. A missing or
    empty value falls back to what `p4 set` shows. The login is the one you
    already have (`p4 login`); there are no passwords here.
    """

    CHANGED = (" - updating ", " - added as ", " - deleted as ", " - refreshing ", " - replacing ")
    FLAGS = (("port", "-p"), ("user", "-u"), ("workspace", "-c"))

    def __init__(self, process):
        self.process = process

    def command(self, server, args):
        server = server or {}
        unknown = sorted(set(server) - {key for key, _ in self.FLAGS})
        if unknown:
            raise P4Error(f"unknown server field(s): {', '.join(unknown)} (use port, user, workspace)")
        command = ["p4"]
        for key, flag in self.FLAGS:
            if server.get(key):
                command += [flag, str(server[key])]
        return command + args

    def _run(self, server, args, on_line=None, cancel=None):
        lines = []

        def keep(line):
            lines.append(line)
            if on_line:
                on_line(line)

        code = self.process.run(self.command(server, args), on_line=keep, cancel=cancel)
        errors = [line for line in lines if "error" in line.lower() or "failed" in line.lower()]
        if code != 0 and errors:
            raise P4Error(" ".join(errors))
        if code != 0 and not any("up-to-date" in line or "No file(s)" in line for line in lines):
            raise P4Error(lines[-1] if lines else f"p4 exit code {code}")
        return lines

    def sync(self, server, path, label="", on_line=None, cancel=None):
        """Sync one path. Returns the files that changed."""
        target = path + (f"@{label}" if label else "")
        lines = self._run(server, ["sync", target], on_line, cancel)
        return [line.split(" - ")[0] for line in lines
                if any(mark in line for mark in self.CHANGED)]

    def pending_resolves(self, server, path):
        """The files that still need resolving under a path."""
        lines = self._run(server, ["resolve", "-n", path])
        return [line.split(" - ")[0] for line in lines if " - " in line]


class GitError(Exception):
    pass


class Git:
    """The git command line. Each repo is a local clone; its remotes say where it syncs from."""

    def __init__(self, process):
        self.process = process

    def _run(self, repo, args, on_line=None, cancel=None):
        lines = []

        def keep(line):
            lines.append(line)
            if on_line:
                on_line(line)

        code = self.process.run(["git", "-C", repo] + args, on_line=keep, cancel=cancel)
        if code != 0:
            raise GitError(lines[-1] if lines else f"git exit code {code}")
        return lines

    def head(self, repo):
        lines = [line.strip() for line in self._run(repo, ["rev-parse", "HEAD"]) if line.strip()]
        return lines[-1] if lines else ""

    def sync(self, repo, remote="origin", branch="", on_line=None, cancel=None):
        """Fetch, switch to the branch (when given) and fast-forward. Returns the files that changed."""
        before = self.head(repo)
        self._run(repo, ["fetch", remote], on_line, cancel)
        if branch:
            self._run(repo, ["checkout", branch], on_line, cancel)
            self._run(repo, ["pull", "--ff-only", remote, branch], on_line, cancel)
        else:
            self._run(repo, ["pull", "--ff-only"], on_line, cancel)
        after = self.head(repo)
        if not before or before == after:
            return []
        return [line.strip() for line in self._run(repo, ["diff", "--name-only", before, after])
                if line.strip()]


class Ports:
    def __init__(self, process, shell):
        self.process = process
        self.shell = shell
        self.p4 = P4(process)
        self.git = Git(process)
