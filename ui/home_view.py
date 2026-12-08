"""Home: every recipe and job, how each last ended, and problems in the data files."""
import os

import dearpygui.dearpygui as dpg

from ui import theme


class HomeView:
    name = "home"

    def __init__(self, app):
        self.app = app

    def build(self, parent):
        app, project = self.app, self.app.project
        with dpg.group(parent=parent):
            with dpg.group(horizontal=True):
                dpg.add_text("Home")
                dpg.add_button(label="Reload data", tag="home.reload", callback=app.reload_and_show)
            if project.problems:
                dpg.add_text(f"{len(project.problems)} problem(s) in the data files:", color=theme.YELLOW)
                for index, (path, text) in enumerate(project.problems):
                    with dpg.group(horizontal=True):
                        dpg.add_button(label="Open location", tag=f"home.problem.{index}",
                                       callback=self._reveal, user_data=path)
                        dpg.add_text(f"{os.path.basename(path)}: {text}", wrap=0)
            with dpg.group(horizontal=True):
                with dpg.child_window(width=420, height=420):
                    dpg.add_text("RECIPES", color=theme.MUTED)
                    for recipe in project.recipes.values():
                        self._row("recipe", recipe, f"{len(recipe.items)} jobs")
                with dpg.child_window(width=420, height=420):
                    dpg.add_text("JOBS", color=theme.MUTED)
                    for job in project.jobs.values():
                        self._row("job", job, f"{len(job.steps)} steps")
            counts = (len(project.inputs), len(project.jobs), len(project.recipes),
                      len(app.registry.actions), len(app.registry.probes))
            dpg.add_text("Loaded %d inputs, %d jobs, %d recipes, %d actions, %d probes." % counts,
                         color=theme.MUTED)

    def _row(self, kind, item, size):
        state, when = self.app.history.get(item.display, ("pending", "never run"))
        if item.problems:
            state, when = "failed", "problem in file"
        label, colour = theme.STATES[state]
        with dpg.group(horizontal=True):
            dpg.add_button(label=item.display, width=200, tag=f"home.{kind}.{item.id}",
                           callback=self._open, user_data=(kind, item.id))
            dpg.add_text(label, color=colour)
            dpg.add_text(f"{when} | {size}", color=theme.MUTED)

    def _open(self, sender, app_data, user_data):
        self.app.open(*user_data)

    def _reveal(self, sender, app_data, user_data):
        self.app.ports.shell.reveal(user_data)

    def tick(self):
        pass
