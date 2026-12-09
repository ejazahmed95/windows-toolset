"""The parts every running page shares: steps, the Needs-you cards, the log."""
import time

import dearpygui.dearpygui as dpg

from ui import theme


class StepsTable:
    def __init__(self, tag):
        self.tag = tag
        self._shown = None

    def build(self):
        dpg.add_group(tag=self.tag)

    def show(self, title, rows):
        """rows: [(id, state, note, seconds)]. Rebuilds only when the steps change."""
        key = (title, tuple(row[0] for row in rows))
        if key != self._shown:
            self._shown = key
            dpg.delete_item(self.tag, children_only=True)
            with dpg.table(parent=self.tag, header_row=False, borders_innerH=True,
                           policy=dpg.mvTable_SizingStretchProp):
                dpg.add_table_column(width_fixed=True, init_width_or_weight=80)
                dpg.add_table_column(width_fixed=True, init_width_or_weight=170)
                dpg.add_table_column()
                dpg.add_table_column(width_fixed=True, init_width_or_weight=60)
                for index, row in enumerate(rows):
                    with dpg.table_row():
                        dpg.add_text("", tag=f"{self.tag}.state.{index}")
                        dpg.add_text(row[0])
                        dpg.add_text("", tag=f"{self.tag}.note.{index}", color=theme.MUTED)
                        dpg.add_text("", tag=f"{self.tag}.time.{index}", color=theme.MUTED)
        now = time.time()
        for index, (_, state, note, seconds) in enumerate(rows):
            label, colour = theme.state_label(state, now)
            dpg.set_value(f"{self.tag}.state.{index}", label)
            dpg.configure_item(f"{self.tag}.state.{index}", color=colour)
            dpg.set_value(f"{self.tag}.note.{index}", note)
            dpg.set_value(f"{self.tag}.time.{index}", theme.clock_text(seconds))


def job_rows(job):
    """Rows for a job that has not run: every step pending."""
    return [(step.id, "pending", step.action, 0) for step in job.steps]


def run_rows(job_run):
    return [(step.id, step.state, step.note or step.step.action, step.seconds)
            for step in job_run.steps]


class NeedsYou:
    """One card per job that waits for the user. Several can show at once."""

    def __init__(self, tag, engine):
        self.tag = tag
        self.engine = engine
        self._shown = None

    def build(self):
        dpg.add_group(tag=self.tag)

    def update(self, run):
        waiting = [job for job in run.jobs.values() if job.ask] if run else []
        key = tuple((job.name, job.ask.step_id, job.ask.message, tuple(job.ask.details))
                    for job in waiting)
        if key == self._shown:
            return
        self._shown = key
        dpg.delete_item(self.tag, children_only=True)
        for job in waiting:
            ask = job.ask
            failed = ask.kind == "failed"
            colour = theme.RED if failed else theme.YELLOW
            with dpg.group(parent=self.tag):
                dpg.add_separator()
                dpg.add_text(f"NEEDS YOU: {job.name}", color=colour)
                dpg.add_text(ask.message, wrap=0)
                for line in ask.details[:12]:
                    dpg.add_text("  " + str(line), color=theme.MUTED, wrap=0)
                if len(ask.details) > 12:
                    dpg.add_text(f"  ... and {len(ask.details) - 12} more", color=theme.MUTED)
                with dpg.group(horizontal=True):
                    for index, name in enumerate(ask.buttons):
                        button = dpg.add_button(label=name.capitalize(), callback=self._answer,
                                                user_data=(job.name, name),
                                                tag=f"{self.tag}.{job.name}.{name}")
                        if index == 0:
                            dpg.bind_item_theme(button, theme.button_theme(theme.ACCENT))
                    dpg.add_button(label="Cancel", callback=self._cancel, user_data=job.name,
                                   tag=f"{self.tag}.{job.name}.cancel")

    def _answer(self, sender, app_data, user_data):
        self.engine.answer(*user_data)

    def _cancel(self, sender, app_data, user_data):
        self.engine.cancel(user_data)


class LogBox:
    KEEP = 400  # lines shown; the whole log is in runs/

    def __init__(self, tag, height=170):
        self.tag = tag
        self.height = height
        self._shown = None

    def build(self):
        with dpg.child_window(tag=self.tag, height=self.height, border=True):
            dpg.add_text("No run yet.", tag=f"{self.tag}.text", color=theme.MUTED)

    def update(self, run, only_job=None):
        if run is None:
            return
        key = (id(run), len(run.log), only_job)
        if key == self._shown:
            return
        self._shown = key
        dpg.set_value(f"{self.tag}.text", log_text(run, only_job, self.KEEP))
        dpg.configure_item(f"{self.tag}.text", color=theme.TEXT)
        dpg.set_y_scroll(self.tag, -1.0)  # stay at the bottom


def log_text(run, only_job=None, keep=400):
    many = len(run.jobs) > 1
    lines = [f"{stamp}  {(name + '  ') if many and name else ''}{text}"
             for stamp, name, text in run.log if only_job in (None, name)]
    return "\n".join(lines[-keep:])
