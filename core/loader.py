"""Reads the data files and checks them, so a typo shows on the Home page
when the tool opens and not halfway through a run."""
import os

from ruamel.yaml import YAML

from core import expr, template
from core.model import InputDef, JobDef, Project, RecipeDef

ROOTS = ("input", "setting", "data", "probe", "steps")


def read_yaml(path):
    with open(path, encoding="utf-8") as handle:
        return YAML(typ="safe").load(handle) or {}


def load_project(data_dir, resources_dir, registry):
    project = Project()
    project.data_dir = data_dir
    project.resources_dir = resources_dir
    project.problems = list(registry.problems)

    def read(*parts, needed=True):
        path = os.path.join(data_dir, *parts)
        if not os.path.exists(path):
            if needed:
                project.problems.append((path, "file not found"))
            return {}
        try:
            return read_yaml(path)
        except Exception as err:
            project.problems.append((path, f"cannot read YAML: {_one_line(err)}"))
            return None

    project.settings = dict(read("settings.yaml") or {})
    project.settings.update(read("settings.local.yaml", needed=False) or {})

    for name, spec in (read("inputs.yaml") or {}).items():
        project.inputs[name] = InputDef(name, spec or {})

    for job_id, path in _files(os.path.join(data_dir, "jobs")):
        spec = read("jobs", os.path.basename(path))
        if spec is not None:
            job = JobDef(job_id, spec, path)
            job.problems = check_job(job, project, registry)
            project.jobs[job_id] = job
            project.problems += [(path, text) for text in job.problems]

    for recipe_id, path in _files(os.path.join(data_dir, "recipes")):
        spec = read("recipes", os.path.basename(path))
        if spec is not None:
            recipe = RecipeDef(recipe_id, spec, path)
            recipe.problems = check_recipe(recipe, project)
            project.recipes[recipe_id] = recipe
            project.problems += [(path, text) for text in recipe.problems]
    return project


def _files(folder):
    if not os.path.isdir(folder):
        return []
    return [(name[:-5], os.path.join(folder, name))
            for name in sorted(os.listdir(folder)) if name.endswith(".yaml")]


def _one_line(err):
    return " ".join(str(err).split())


def check_job(job, project, registry):
    problems = []
    step_ids = [step.id for step in job.steps]

    def check_ref(ref, where):
        path = ref.split(".")
        root, name = path[0], (path[1] if len(path) > 1 else "")
        known = {"input": job.inputs, "setting": project.settings, "data": job.data,
                 "probe": job.probes, "steps": step_ids}
        if root not in ROOTS:
            problems.append(f"{where}: unknown name '{ref}'")
        elif name not in known[root]:
            problems.append(f"{where}: unknown {root} '{name}'")

    def check_value(value, where):
        try:
            for ref in template.refs(value):
                check_ref(ref, where)
        except expr.ExprError as err:
            problems.append(f"{where}: {err}")

    def check_condition(text, where):
        try:
            for ref in expr.names(text):
                check_ref(ref, where)
        except expr.ExprError as err:
            problems.append(f"{where}: {err}")

    for name in job.inputs:
        if name not in project.inputs:
            problems.append(f"inputs: unknown input '{name}'")
    for name, value in job.data.items():
        check_value(value, f"data '{name}'")
    for name, spec in job.probes.items():
        kind = (spec or {}).get("type")
        if kind not in registry.probes:
            problems.append(f"probe '{name}': unknown type '{kind}'")
            continue
        given = {key: value for key, value in spec.items() if key != "type"}
        problems.extend(_check_params(registry.probes[kind].params, given, f"probe '{name}'"))
        check_value(given, f"probe '{name}'")
    if job.skip_if:
        check_condition(job.skip_if, "skip_if")

    for number, step in enumerate(job.steps, 1):
        where = f"step '{step.id or number}'"
        if not step.id:
            problems.append(f"step {number}: needs an id")
        elif step_ids.count(step.id) > 1:
            problems.append(f"{where}: id is used twice")
        if step.on_fail not in ("ask", "stop", "continue"):
            problems.append(f"{where}: on_fail must be ask, stop or continue")
        if step.skip_if:
            check_condition(step.skip_if, where)
        if step.action not in registry.actions:
            problems.append(f"{where}: unknown action '{step.action}'")
            continue
        spec = registry.actions[step.action].params
        problems.extend(_check_params(spec, step.params, where))
        check_value(step.params, where)
        for name, param in spec.items():
            if param.kind == "condition" and step.params.get(name):
                check_condition(step.params[name], f"{where} {name}")
            if param.kind == "checks" and isinstance(step.params.get(name), list):
                for check in step.params[name]:
                    if not isinstance(check, dict) or "that" not in check:
                        problems.append(f"{where}: each check needs 'that'")
                    else:
                        check_condition(check["that"], f"{where} {name}")
    return problems


def _check_params(spec, given, where):
    problems = [f"{where}: unknown parameter '{name}'" for name in given if name not in spec]
    problems += [f"{where}: missing parameter '{name}'"
                 for name, param in spec.items() if param.required and name not in given]
    return problems


def check_recipe(recipe, project):
    problems = []
    names = [item.name for item in recipe.items]
    for item in recipe.items:
        where = f"item '{item.name}'"
        if names.count(item.name) > 1:
            problems.append(f"{where}: name is used twice")
        if item.job not in project.jobs:
            problems.append(f"{where}: unknown job '{item.job}'")
        elif project.jobs[item.job].problems:
            problems.append(f"{where}: job '{item.job}' has problems")
        for dep in item.depends_on:
            if dep not in names:
                problems.append(f"{where}: depends on unknown item '{dep}'")
        job = project.jobs.get(item.job)
        for name in item.inputs:
            if job and name not in job.inputs:
                problems.append(f"{where}: job '{item.job}' has no input '{name}'")
    loop = _find_loop(recipe)
    if loop:
        problems.append("depends_on goes in a circle: " + " -> ".join(loop))
    return problems


def _find_loop(recipe):
    deps = {item.name: item.depends_on for item in recipe.items}

    def walk(name, trail):
        if name in trail:
            return trail[trail.index(name):] + [name]
        for dep in deps.get(name, []):
            found = walk(dep, trail + [name])
            if found:
                return found
        return None

    for name in deps:
        found = walk(name, [])
        if found:
            return found
    return None
