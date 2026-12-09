"""Recipe page: one form for all jobs, then the jobs as a graph.

Jobs in the same column have nothing between them and run side by side.
Click a job in the graph to see its steps and its part of the log.
"""
import time

import dearpygui.dearpygui as dpg

from ui import theme
from ui.input_widgets import InputForm
from ui.run_panel import LogBox, NeedsYou, StepsTable, job_rows, run_rows

COLUMN_WIDTH = 250
ROW_HEIGHT = 120


class RecipeView:
    name = "recipe"

    def __init__(self, app, recipe_id):
        self.app = app
        self.recipe = app.project.recipes[recipe_id]
        combined = app.project.recipe_inputs(self.recipe)
        self.form = InputForm("recipe.input", [definition for definition, _ in combined],
                              app.last_inputs,
                              used_by={definition.name: items for definition, items in combined})
        self.steps = StepsTable("recipe.steps")
        self.needs = NeedsYou("recipe.needs", app.engine)
        self.log = LogBox("recipe.log", height=150)
        self.selected = None  # item name whose steps are shown
        self.themes = {}
        self._node_state = {}

    def node(self, name):
        return f"recipe.node.{name}"

    # ---- build ----------------------------------------------------------

    def build(self, parent):
        recipe = self.recipe
        with dpg.group(parent=parent):
            with dpg.group(horizontal=True):
                dpg.add_text(recipe.display)
                dpg.add_button(label="Run", tag="recipe.run", width=90, callback=self._run, user_data=False)
                dpg.bind_item_theme("recipe.run", theme.button_theme(theme.ACCENT))
                dpg.add_button(label="Dry run", tag="recipe.dry", callback=self._run, user_data=True)
                dpg.add_button(label="Cancel all", tag="recipe.cancel", callback=self._cancel, show=False)
                dpg.add_text("", tag="recipe.status", color=theme.MUTED)
            for text in recipe.problems:
                dpg.add_text("Problem: " + text, color=theme.YELLOW, wrap=0)
            with dpg.child_window(height=150):
                dpg.add_text("INPUTS FOR ALL JOBS", color=theme.MUTED)
                self.form.build()
            if not recipe.problems:
                self._build_graph()
            with dpg.group(horizontal=True):
                dpg.add_text("STEPS OF", color=theme.MUTED)
                dpg.add_text("", tag="recipe.selected")
                dpg.add_text("(click a job in the graph)", color=theme.DIM)
            self.steps.build()
            self.needs.build()
            with dpg.group(horizontal=True):
                dpg.add_text("LOG", color=theme.MUTED)
                dpg.add_combo(["All jobs"] + [item.name for item in recipe.items], tag="recipe.log_of",
                              default_value="All jobs", width=200)
            self.log.build()
        self.tick()

    def _build_graph(self):
        """Columns left to right: a job sits one column after the last job it waits for."""
        levels = self.app.project.levels(self.recipe)
        rows_used = {}
        tallest = max(list(levels.values()).count(level) for level in set(levels.values()))
        self.themes = {state: theme.node_theme(state) for state in theme.STATES}
        with dpg.child_window(height=40 + tallest * ROW_HEIGHT, border=True):
            with dpg.node_editor(tag="recipe.graph"):
                for item in self.recipe.items:
                    level = levels[item.name]
                    row = rows_used.get(level, 0)
                    rows_used[level] = row + 1
                    job = self.app.project.jobs[item.job]
                    with dpg.node(label=item.name, tag=self.node(item.name),
                                  pos=(30 + level * COLUMN_WIDTH, 20 + row * ROW_HEIGHT)):
                        with dpg.node_attribute(tag=f"recipe.in.{item.name}",
                                                attribute_type=dpg.mvNode_Attr_Input):
                            dpg.add_text("...", tag=f"recipe.state.{item.name}")
                        with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static):
                            dpg.add_text(f"{len(job.steps)} steps", tag=f"recipe.note.{item.name}",
                                         color=theme.MUTED)
                        with dpg.node_attribute(tag=f"recipe.out.{item.name}",
                                                attribute_type=dpg.mvNode_Attr_Output):
                            dpg.add_checkbox(label="include", default_value=True,
                                             tag=f"recipe.include.{item.name}")
                for item in self.recipe.items:
                    for dep in item.depends_on:
                        dpg.add_node_link(f"recipe.out.{dep}", f"recipe.in.{item.name}",
                                          parent="recipe.graph")

    # ---- running --------------------------------------------------------

    def excluded(self):
        return [item.name for item in self.recipe.items
                if not dpg.get_value(f"recipe.include.{item.name}")]

    def _run(self, sender, app_data, user_data):
        missing = self.form.missing()
        if missing:
            dpg.set_value("recipe.status", "Fill in: " + ", ".join(missing))
            return
        if self.app.engine.busy() or self.recipe.problems:
            return
        values = self.form.values()
        self.app.remember(values)
        self.app.engine.start_recipe(self.recipe.id, values, excluded=self.excluded(),
                                     dry=bool(user_data))
        self.tick()

    def _cancel(self):
        self.app.engine.cancel()

    def my_run(self):
        run = self.app.engine.run
        return run if run and run.source == ("recipe", self.recipe.id) else None

    def _pick_selected(self, run):
        """The job whose steps show: the clicked node, else one that needs attention."""
        if dpg.does_item_exist("recipe.graph"):
            clicked = dpg.get_selected_nodes("recipe.graph")
            for item in self.recipe.items:
                if dpg.get_alias_id(self.node(item.name)) in clicked:
                    return item.name
        if run:
            for wanted in ("waiting", "running", "failed"):
                for job in run.jobs.values():
                    if job.state == wanted:
                        return job.name
        return self.selected or (self.recipe.items[0].name if self.recipe.items else None)

    def tick(self):
        if self.recipe.problems:
            dpg.configure_item("recipe.run", enabled=False)
            dpg.configure_item("recipe.dry", enabled=False)
            return
        run = self.my_run()
        busy = self.app.engine.busy()
        mine = bool(run and run.state == "running")
        dpg.configure_item("recipe.run", enabled=not busy)
        dpg.configure_item("recipe.dry", enabled=not busy)
        dpg.configure_item("recipe.cancel", show=mine)
        self.form.lock(mine)

        now = time.time()
        for item in self.recipe.items:
            job_run = run.jobs[item.name] if run else None
            state = job_run.state if job_run else "pending"
            label, colour = theme.state_label(state, now)
            clock = theme.clock_text(job_run.seconds) if job_run else ""
            dpg.set_value(f"recipe.state.{item.name}", f"{label}  {clock}".strip())
            dpg.configure_item(f"recipe.state.{item.name}", color=colour)
            if job_run:
                dpg.set_value(f"recipe.note.{item.name}", (job_run.note or self._progress(job_run))[:34])
            if self._node_state.get(item.name) != state:
                self._node_state[item.name] = state
                dpg.bind_item_theme(self.node(item.name), self.themes[state])
            dpg.configure_item(f"recipe.include.{item.name}", enabled=not mine)

        self.selected = self._pick_selected(run)
        if self.selected:
            dpg.set_value("recipe.selected", self.selected)
            if run:
                self.steps.show(self.selected, run_rows(run.jobs[self.selected]))
            else:
                item = [item for item in self.recipe.items if item.name == self.selected][0]
                self.steps.show(self.selected, job_rows(self.app.project.jobs[item.job]))
        if run is None:
            if busy:
                dpg.set_value("recipe.status", f"Another run is going: {self.app.engine.run.title}")
            return
        self.needs.update(run)
        log_of = dpg.get_value("recipe.log_of")
        self.log.update(run, None if log_of == "All jobs" else log_of)
        active = [job.name for job in run.jobs.values() if job.state in ("running", "waiting")]
        going = f" | now: {', '.join(active)}" if active else ""
        dpg.set_value("recipe.status", f"{run.title}: {run.state}{going}")

    def _progress(self, job_run):
        done = sum(1 for step in job_run.steps if step.state in ("ok", "skipped", "failed"))
        current = [step.id for step in job_run.steps if step.state in ("running", "waiting")]
        if current:
            return f"step {done + 1} of {len(job_run.steps)}: {current[0]}"
        return f"{len(job_run.steps)} steps"
