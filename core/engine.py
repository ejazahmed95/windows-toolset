"""Runs a job or a recipe and keeps the state the window shows.

A recipe's jobs run side by side when nothing they depend on is still
running. Inside one job the steps run in order. Each job has its own thread;
the window only reads `engine.run` and calls answer() and cancel().
"""
import queue
import threading
import time

from core import expr, template
from core.action import Result, build_params
from core.runlog import RunLog
from core.scope import Scope

DONE = ("ok", "skipped", "failed", "cancelled", "blocked")


class Cancelled(Exception):
    pass


class StepRun:
    def __init__(self, step):
        self.step = step
        self.id = step.id
        self.display = step.display
        self.state = "pending"
        self.note = ""
        self.seconds = 0.0


class Ask:
    """A question for the user: a wait step, or a step that failed."""

    def __init__(self, step_id, kind, message, details, buttons):
        self.step_id = step_id
        self.kind = kind  # wait, failed
        self.message = message
        self.details = details
        self.buttons = buttons


class JobRun:
    def __init__(self, name, job, inputs, depends_on):
        self.name = name
        self.job = job
        self.inputs = inputs
        self.depends_on = depends_on
        self.excluded = False  # left out by the user
        self.state = "pending"
        self.note = ""
        self.steps = [StepRun(step) for step in job.steps]
        self.ask = None
        self.outputs = {}  # step id -> what it returned
        self.seconds = 0.0
        self.answers = queue.Queue()
        self.cancel = threading.Event()


class Run:
    def __init__(self, title, jobs, dry):
        self.title = title
        self.jobs = {job.name: job for job in jobs}
        self.dry = dry
        self.state = "running"
        self.log = []      # (time, job name, text)
        self.version = 0   # goes up on every change; the window redraws when it moves
        self.seconds = 0.0
        self.source = None  # ("job", id) or ("recipe", id): the page it was started from


class Ctx:
    """What an action may use. Actions never reach outside the tool any other way."""

    def __init__(self, engine, run, job_run, step_run, scope):
        self.process = engine.ports.process
        self.p4 = engine.ports.p4
        self.git = engine.ports.git
        self.shell = engine.ports.shell
        self.resources_dir = engine.project.resources_dir
        self.cancel = job_run.cancel
        self.timeout = step_run.step.timeout
        self._engine, self._run, self._job, self._step, self._scope = engine, run, job_run, step_run, scope

    def log(self, line):
        self._engine.log(self._run, self._job, f"{self._step.id}  {line}")

    def run(self, args, cwd=None, env=None):
        """Run a program: output goes to the log, Cancel and the step's timeout stop it."""
        return self.process.run(args, cwd=cwd, env=env, on_line=self.log,
                                cancel=self.cancel, timeout=self.timeout)

    def ok(self, message="", **outputs):
        return Result("ok", message, outputs)

    def fail(self, message, **outputs):
        return Result("failed", message, outputs)

    def skip(self, message="skipped by you"):
        return Result("skipped", message)

    def check(self, condition):
        """Work out a condition now (probes are read again)."""
        return bool(expr.evaluate(condition, self._scope))

    def fill(self, text):
        """Fill the ${...} placeholders in a text, e.g. a resource file."""
        return template.resolve(text, self._scope)

    def ask(self, message, details=None, buttons=("continue", "skip")):
        """Stop and wait for the user. Returns the button pressed."""
        return self._engine.ask(self._run, self._job, self._step, "wait", message, details, buttons)


class Engine:
    def __init__(self, project, registry, ports, runs_dir=None, clock=time.monotonic):
        self.project = project
        self.registry = registry
        self.ports = ports
        self.runs_dir = runs_dir
        self.clock = clock
        self.run = None
        self._wake = threading.Condition()
        self._thread = None
        self._runlog = RunLog(None)

    # ---- called by the window -------------------------------------------

    def busy(self):
        return self.run is not None and self.run.state == "running"

    def start_job(self, job_id, inputs, dry=False):
        job = self.project.jobs[job_id]
        return self._start(job.display, [JobRun(job.display, job, dict(inputs), [])], dry,
                           ("job", job_id))

    def start_recipe(self, recipe_id, inputs, excluded=(), dry=False):
        recipe = self.project.recipes[recipe_id]
        jobs = []
        for item in recipe.items:
            job = self.project.jobs[item.job]
            values = {name: inputs.get(name) for name in job.inputs}
            values.update(item.inputs)
            job_run = JobRun(item.name, job, values, list(item.depends_on))
            job_run.excluded = item.name in excluded
            jobs.append(job_run)
        return self._start(recipe.display, jobs, dry, ("recipe", recipe_id))

    def answer(self, job_name, choice):
        """A button was pressed: continue, recheck, resume or skip."""
        self.run.jobs[job_name].answers.put(choice)

    def cancel(self, job_name=None):
        """Cancel one job, or the whole run."""
        for job in self.run.jobs.values():
            if job_name in (None, job.name):
                job.cancel.set()
        self._notify()

    def wait(self, timeout=10):
        """Block until the run ends (used by tests and the dry run)."""
        self._thread.join(timeout)
        return self.run

    # ---- scheduling -----------------------------------------------------

    def _start(self, title, jobs, dry, source):
        if self.busy():
            raise RuntimeError("a run is already going")
        self.run = Run(title + (" (dry run)" if dry else ""), jobs, dry)
        self.run.source = source
        self._runlog = RunLog(self.runs_dir)
        self._runlog.open(self.run.title)
        self._thread = threading.Thread(target=self._schedule, args=(self.run,), daemon=True)
        self._thread.start()
        return self.run

    def _schedule(self, run):
        started = self.clock()
        limit = max(1, int(self.project.settings.get("max_parallel", 3)))
        with self._wake:
            while not all(job.state in DONE for job in run.jobs.values()):
                if not self._start_ready_jobs(run, limit):
                    self._wake.wait(0.2)
        states = [job.state for job in run.jobs.values()]
        run.seconds = self.clock() - started
        run.state = ("cancelled" if "cancelled" in states else
                     "failed" if "failed" in states or "blocked" in states else "ok")
        self.log(run, None, f"{run.title}: {run.state}")
        self._runlog.close(run)
        run.version += 1

    def _start_ready_jobs(self, run, limit):
        """Move every job that can move. True when anything changed."""
        changed = False
        active = [job for job in run.jobs.values() if job.state in ("running", "waiting")]
        for job in run.jobs.values():
            if job.state != "pending":
                continue
            deps = [run.jobs[name] for name in job.depends_on if name in run.jobs]
            if job.cancel.is_set():
                self._set_job(run, job, "cancelled", "cancelled")
            elif any(dep.state not in DONE for dep in deps):
                continue
            elif any(dep.state not in ("ok", "skipped") for dep in deps):
                bad = [dep for dep in deps if dep.state not in ("ok", "skipped")][0]
                self._set_job(run, job, "blocked", f"blocked: {bad.name} {bad.state}")
            elif job.excluded:
                self._set_job(run, job, "skipped", "left out by you")
            elif len(active) >= limit:
                continue
            elif {lock for other in active for lock in other.job.locks} & set(job.job.locks):
                continue  # shares a lock with a running job
            else:
                self._set_job(run, job, "running", "")
                active.append(job)
                threading.Thread(target=self._run_job, args=(run, job), daemon=True).start()
            changed = True
        return changed

    def _notify(self):
        with self._wake:
            self._wake.notify_all()

    # ---- one job --------------------------------------------------------

    def _run_job(self, run, job):
        started = self.clock()
        try:
            state, note = self._run_steps(run, job)
        except Cancelled:
            state, note = "cancelled", "cancelled"
        except Exception as err:
            state, note = "failed", str(err)
        for step in job.steps:
            if step.state in ("running", "waiting"):
                step.state, step.note = state, note
            elif step.state == "pending" and state == "skipped":
                step.state = "skipped"
        job.seconds = self.clock() - started
        job.ask = None
        self._set_job(run, job, state, note)
        self._notify()

    def _run_steps(self, run, job):
        scope = Scope(job.job, job.inputs, self.project.settings, job.outputs,
                      self.registry, self.ports)
        if job.job.skip_if and expr.evaluate(job.job.skip_if, scope):
            return "skipped", f"skipped: {job.job.skip_if}"
        failed = 0
        for step_run in job.steps:
            step = step_run.step
            if job.cancel.is_set():
                raise Cancelled()
            if step.skip_if and self._should_skip(run, step, scope):
                self._set_step(run, job, step_run, "skipped", f"skipped: {step.skip_if}")
                continue
            while True:
                self._set_step(run, job, step_run, "running", "")
                started = self.clock()
                result = self._run_step(run, job, step_run, scope)
                step_run.seconds = self.clock() - started
                if result.state != "failed" or step.on_fail != "ask":
                    break
                choice = self.ask(run, job, step_run, "failed",
                                  f'Step "{step_run.display}" failed', [result.message],
                                  ["resume", "skip"])
                if choice == "skip":
                    result = Result("skipped", "skipped by you")
                    break
            job.outputs[step.id] = result.outputs
            self._set_step(run, job, step_run, result.state, result.message)
            if result.state == "failed":
                if step.on_fail != "continue":
                    return "failed", f"{step.id}: {result.message}"
                failed += 1
        return "ok", (f"{failed} step(s) failed" if failed else "")

    def _should_skip(self, run, step, scope):
        try:
            return bool(expr.evaluate(step.skip_if, scope))
        except expr.ExprError:
            if run.dry:  # needs the result of a step the dry run did not do
                return False
            raise

    def _run_step(self, run, job, step_run, scope):
        step = step_run.step
        action = self.registry.actions[step.action]
        try:
            given = template.resolve(step.params, scope)
            params = build_params(action.params, given, f"step '{step.id}'")
            if run.dry:
                self.log(run, job, f"{step.id}  would: {action.describe(params) or step.action}")
                return Result("ok", "dry run")
            result = action.run(params, Ctx(self, run, job, step_run, scope))
            return result if isinstance(result, Result) else Result("ok")
        except Cancelled:
            raise
        except Exception as err:
            if run.dry:
                self.log(run, job, f"{step.id}  would: {step.action} (needs an earlier step's result)")
                return Result("ok", "dry run")
            self.log(run, job, f"{step.id}  failed: {err}")
            return Result("failed", str(err))

    def ask(self, run, job, step_run, kind, message, details, buttons):
        job.ask = Ask(step_run.id, kind, message, list(details or []), list(buttons))
        self._set_step(run, job, step_run, "waiting", "waiting for you")
        self._set_job(run, job, "waiting", f"{step_run.id}: waiting for you")
        try:
            while True:
                if job.cancel.is_set():
                    raise Cancelled()
                try:
                    choice = job.answers.get(timeout=0.05)
                except queue.Empty:
                    continue
                if choice in buttons:
                    self.log(run, job, f"{step_run.id}  you pressed {choice}")
                    return choice
        finally:
            job.ask = None
            step_run.state, step_run.note = "running", ""
            job.state, job.note = "running", ""
            run.version += 1

    # ---- state and log --------------------------------------------------

    def _set_job(self, run, job, state, note):
        job.state, job.note = state, note
        if state != "running":
            self.log(run, job, state + (f" ({note})" if note else ""))
        run.version += 1

    def _set_step(self, run, job, step_run, state, note):
        step_run.state, step_run.note = state, note
        if state in ("ok", "failed", "skipped"):
            self.log(run, job, f"{step_run.id}  {state}" + (f": {note}" if note else ""))
        run.version += 1

    def log(self, run, job, text):
        stamp = time.strftime("%H:%M:%S")
        name = job.name if job else ""
        run.log.append((stamp, name, text))
        self._runlog.line(f"{stamp} {name:<14} {text}" if name else f"{stamp} {text}")
        run.version += 1
