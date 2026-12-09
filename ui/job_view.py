"""Job page: inputs, the job's data (viewer and editor), steps, Needs you, log."""
import os

import dearpygui.dearpygui as dpg

from core import store, template
from core.expr import ExprError
from core.scope import Scope
from ui import theme
from ui.input_widgets import InputForm
from ui.run_panel import LogBox, NeedsYou, StepsTable, job_rows, run_rows


class JobView:
    name = "job"

    def __init__(self, app, job_id):
        self.app = app
        self.job = app.project.jobs[job_id]
        self.mode = "Resolved"  # Resolved, Raw, Edit
        self.form = InputForm("job.input", [app.project.inputs[name] for name in self.job.inputs
                                            if name in app.project.inputs],
                              app.last_inputs, on_change=self._show_data)
        self.steps = StepsTable("job.steps")
        self.needs = NeedsYou("job.needs", app.engine)
        self.log = LogBox("job.log")

    # ---- build ----------------------------------------------------------

    def build(self, parent):
        job = self.job
        with dpg.group(parent=parent):
            with dpg.group(horizontal=True):
                dpg.add_text(job.display)
                dpg.add_button(label="Run", tag="job.run", width=90, callback=self._run, user_data=False)
                dpg.bind_item_theme("job.run", theme.button_theme(theme.ACCENT))
                dpg.add_button(label="Dry run", tag="job.dry", callback=self._run, user_data=True)
                dpg.add_button(label="Cancel", tag="job.cancel", callback=self._cancel, show=False)
                dpg.add_text("", tag="job.status", color=theme.MUTED)
            for text in job.problems:
                dpg.add_text("Problem: " + text, color=theme.YELLOW, wrap=0)
            with dpg.group(horizontal=True):
                with dpg.child_window(width=330, height=230):
                    dpg.add_text("INPUTS", color=theme.MUTED)
                    self.form.build()
                with dpg.child_window(height=230):
                    with dpg.group(horizontal=True):
                        dpg.add_text("DATA", color=theme.MUTED)
                        dpg.add_radio_button(["Resolved", "Raw"], tag="job.mode", horizontal=True,
                                             default_value="Resolved", callback=self._set_mode)
                        dpg.add_button(label="Edit", tag="job.edit", callback=self._edit)
                    dpg.add_group(tag="job.data")
            dpg.add_text("STEPS", color=theme.MUTED)
            self.steps.build()
            self.needs.build()
            self.log.build()
        self._show_data()
        self.tick()

    # ---- data viewer and editor -----------------------------------------

    def resolved(self):
        """[(name, text, path or None)] with the current inputs filled in."""
        scope = Scope(self.job, self.form.values(), self.app.project.settings, {},
                      self.app.registry, self.app.ports)
        rows = []
        for name, raw in self.job.data.items():
            try:
                value = scope.data(name)
            except ExprError as err:
                rows.append((name, f"(known during the run: {err})", None))
                continue
            text = "\n".join(str(item) for item in value) if isinstance(value, list) else str(value)
            is_path = template.is_typed(raw) and raw.get("type") == "path"
            rows.append((name, text, self._full_path(text) if is_path else None))
        return rows

    def _full_path(self, path):
        if os.path.isabs(path) or ":" in path:
            return path
        return os.path.join(self.app.project.resources_dir, path)  # a file in resources/

    def _show_data(self):
        dpg.delete_item("job.data", children_only=True)
        if self.mode == "Resolved":
            if not self.job.data:
                dpg.add_text("This job has no data.", color=theme.MUTED, parent="job.data")
                return
            with dpg.table(parent="job.data", header_row=False, borders_innerH=True,
                           policy=dpg.mvTable_SizingStretchProp):
                dpg.add_table_column(width_fixed=True, init_width_or_weight=110)
                dpg.add_table_column()
                dpg.add_table_column(width_fixed=True, init_width_or_weight=120)
                for name, text, path in self.resolved():
                    with dpg.table_row():
                        dpg.add_text(name, color=theme.MUTED)
                        dpg.add_text(text, wrap=0)
                        if path:
                            dpg.add_button(label="Open location", tag=f"job.reveal.{name}",
                                           callback=self._reveal, user_data=path)
                        else:
                            dpg.add_text("")
            return
        editing = self.mode == "Edit"
        dpg.add_input_text(tag="job.raw", parent="job.data", multiline=True, readonly=not editing,
                           default_value=store.data_text(self.job.path), width=-1, height=150,
                           tab_input=True)
        if editing:
            with dpg.group(horizontal=True, parent="job.data"):
                dpg.add_button(label="Save", tag="job.save", callback=self._save)
                dpg.add_button(label="Cancel", tag="job.edit_cancel", callback=self._set_mode,
                               user_data="Raw")
                dpg.add_text("", tag="job.edit_error", color=theme.RED)

    def _set_mode(self, sender, app_data, user_data=None):
        self.mode = user_data or app_data
        self._show_data()

    def _edit(self):
        if not self.app.engine.busy():
            dpg.set_value("job.mode", "Raw")
            self.mode = "Edit"
            self._show_data()

    def _save(self):
        try:
            store.save_data(self.job.path, dpg.get_value("job.raw"))
        except Exception as err:
            dpg.set_value("job.edit_error", " ".join(str(err).split())[:160])
            return
        self.app.reload()
        self.app.open("job", self.job.id)

    def _reveal(self, sender, app_data, user_data):
        self.app.ports.shell.reveal(user_data)

    # ---- running --------------------------------------------------------

    def _run(self, sender, app_data, user_data):
        missing = self.form.missing()
        if missing:
            dpg.set_value("job.status", "Fill in: " + ", ".join(missing))
            return
        if self.app.engine.busy() or self.job.problems:
            return
        values = self.form.values()
        self.app.remember(values)
        self.app.engine.start_job(self.job.id, values, dry=bool(user_data))
        self.tick()

    def _cancel(self):
        self.app.engine.cancel()

    def my_run(self):
        run = self.app.engine.run
        return run if run and run.source == ("job", self.job.id) else None

    def tick(self):
        run = self.my_run()
        busy = self.app.engine.busy()
        mine = bool(run and run.state == "running")
        dpg.configure_item("job.run", enabled=not busy and not self.job.problems)
        dpg.configure_item("job.dry", enabled=not busy and not self.job.problems)
        dpg.configure_item("job.edit", enabled=not busy)
        dpg.configure_item("job.cancel", show=mine)
        self.form.lock(mine)
        if run is None:
            self.steps.show(self.job.id, job_rows(self.job))
            if busy:
                dpg.set_value("job.status", f"Another run is going: {self.app.engine.run.title}")
            return
        job_run = list(run.jobs.values())[0]
        self.steps.show(self.job.id, run_rows(job_run))
        self.needs.update(run)
        self.log.update(run)
        note = f" | {job_run.note}" if job_run.note else ""
        dpg.set_value("job.status", f"{run.title}: {job_run.state}{note}")
