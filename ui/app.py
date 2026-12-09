"""The window: a left rail to move around, and one page at a time."""
import os
import time

import dearpygui.dearpygui as dpg

from core import store
from core.engine import Engine
from core.loader import load_project
from core.registry import Registry
from ui import theme
from ui.home_view import HomeView
from ui.job_view import JobView
from ui.recipe_view import RecipeView


class App:
    def __init__(self, tool_dir, ports, data_dir=None, runs_dir=None):
        self.tool_dir = tool_dir
        self.ports = ports
        self.data_dir = data_dir or os.path.join(tool_dir, "data")
        self.runs_dir = runs_dir or os.path.join(tool_dir, "runs")
        self.history = {}  # display name -> (state, when)
        self.view = None
        self._seen_run = None
        self.engine = None
        self.reload()

    def reload(self):
        """Read the action files and the data files again."""
        if self.engine and self.engine.busy():
            return
        self.registry = Registry().scan(os.path.join(self.tool_dir, "actions"),
                                        os.path.join(self.tool_dir, "probes"))
        self.project = load_project(self.data_dir, os.path.join(self.tool_dir, "resources"),
                                    self.registry)
        self.engine = Engine(self.project, self.registry, self.ports, runs_dir=self.runs_dir)
        self.last_inputs = store.load_last_inputs(self.data_dir)

    def remember(self, values):
        self.last_inputs.update(values)
        store.save_last_inputs(self.data_dir, self.last_inputs)

    # ---- pages ----------------------------------------------------------

    def build(self):
        with dpg.window(tag="main"):
            with dpg.group(horizontal=True):
                dpg.add_child_window(tag="rail", width=200)
                dpg.add_child_window(tag="page")
        self.show(HomeView(self))

    def show(self, view):
        self.view = None  # no ticks while the page is rebuilt
        dpg.delete_item("page", children_only=True)
        dpg.delete_item("rail", children_only=True)
        dpg.add_button(label="Home", tag="rail.home", width=-1, parent="rail", callback=self.go_home)
        dpg.add_text("", tag="rail.status", parent="rail", color=theme.BLUE, wrap=180)
        dpg.add_text("RECIPES", parent="rail", color=theme.MUTED)
        for recipe in self.project.recipes.values():
            dpg.add_button(label=recipe.display, width=-1, parent="rail", tag=f"rail.recipe.{recipe.id}",
                           callback=self._open, user_data=("recipe", recipe.id))
        dpg.add_text("JOBS", parent="rail", color=theme.MUTED)
        for job in self.project.jobs.values():
            dpg.add_button(label=job.display, width=-1, parent="rail", tag=f"rail.job.{job.id}",
                           callback=self._open, user_data=("job", job.id))
        view.build("page")
        self.view = view

    def open(self, kind, item_id):
        self.show(JobView(self, item_id) if kind == "job" else RecipeView(self, item_id))

    def _open(self, sender, app_data, user_data):
        self.open(*user_data)

    def go_home(self):
        self.show(HomeView(self))

    def reload_and_show(self):
        self.reload()
        self.go_home()

    # ---- every frame ----------------------------------------------------

    def tick(self):
        run = self.engine.run
        if run and run.state != "running" and run is not self._seen_run:
            self._seen_run = run
            when = time.strftime("%H:%M")
            for job in run.jobs.values():
                self.history[job.job.display] = (job.state, when)
            self.history[run.title.replace(" (dry run)", "")] = (run.state, when)
        if dpg.does_item_exist("rail.status"):
            dpg.set_value("rail.status", f"Running: {run.title}" if self.engine.busy() else "")
        if self.view:
            self.view.tick()

    def run(self):
        dpg.create_context()
        theme.load_font()
        theme.apply()
        self.build()
        dpg.create_viewport(title="Toolset", width=1180, height=900)
        dpg.setup_dearpygui()
        dpg.show_viewport()
        dpg.set_primary_window("main", True)
        while dpg.is_dearpygui_running():
            self.tick()
            dpg.render_dearpygui_frame()
        if self.engine.busy():
            self.engine.cancel()
        dpg.destroy_context()
