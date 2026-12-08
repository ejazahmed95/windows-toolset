"""The things the data files describe. Plain classes, filled in by the loader."""


class InputDef:
    def __init__(self, name, spec):
        self.name = name
        self.display = spec.get("display", name)
        self.type = spec.get("type", "text")  # text, bool, choice, int, path
        self.default = spec.get("default", _EMPTY.get(self.type, ""))
        self.choices = spec.get("choices", [])
        self.required = spec.get("required", True)
        self.help = spec.get("help", "")


_EMPTY = {"text": "", "path": "", "bool": False, "int": 0}


class StepDef:
    def __init__(self, spec):
        self.id = spec.get("id", "")
        self.action = spec.get("action", "")
        self.display = spec.get("display", self.id)
        self.params = spec.get("with") or {}
        self.skip_if = spec.get("skip_if")
        self.on_fail = spec.get("on_fail", "ask")  # ask, stop, continue
        self.timeout = spec.get("timeout")


class JobDef:
    def __init__(self, job_id, spec, path):
        self.id = job_id
        self.path = path
        self.display = spec.get("display", job_id)
        self.inputs = spec.get("inputs") or []
        self.probes = spec.get("probes") or {}
        self.data = spec.get("data") or {}
        self.skip_if = spec.get("skip_if")
        self.locks = spec.get("locks") or []  # jobs sharing a lock never run together
        self.steps = [StepDef(step) for step in spec.get("steps") or []]
        self.problems = []


class RecipeItem:
    def __init__(self, spec):
        self.name = spec.get("name", spec.get("job", ""))
        self.job = spec.get("job", "")
        self.depends_on = spec.get("depends_on") or []
        self.inputs = spec.get("inputs") or {}  # values fixed for this item


class RecipeDef:
    def __init__(self, recipe_id, spec, path):
        self.id = recipe_id
        self.path = path
        self.display = spec.get("display", recipe_id)
        self.items = [RecipeItem(item) for item in spec.get("items") or []]
        self.problems = []


class Project:
    def __init__(self):
        self.inputs = {}    # name -> InputDef
        self.jobs = {}      # id -> JobDef
        self.recipes = {}   # id -> RecipeDef
        self.settings = {}
        self.problems = []  # (file, message)
        self.data_dir = ""
        self.resources_dir = ""

    def recipe_inputs(self, recipe):
        """The combined form: [(InputDef, [item names that use it])]."""
        used = {}
        for item in recipe.items:
            job = self.jobs.get(item.job)
            if not job:
                continue
            for name in job.inputs:
                if name not in item.inputs and name in self.inputs:
                    used.setdefault(name, []).append(item.name)
        return [(self.inputs[name], items) for name, items in used.items()]

    def levels(self, recipe):
        """Item name -> column in the graph (0 = nothing before it)."""
        by_name = {item.name: item for item in recipe.items}
        level = {}

        def depth(name, seen):
            if name in level:
                return level[name]
            if name in seen or name not in by_name:
                return 0
            deps = by_name[name].depends_on
            level[name] = 1 + max((depth(dep, seen | {name}) for dep in deps), default=-1)
            return level[name]

        for item in recipe.items:
            depth(item.name, frozenset())
        return level
