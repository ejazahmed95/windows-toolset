"""Finds the action files and probe files. The file name is the name."""
import importlib.util
import os

from core.action import Action, Probe


class Registry:
    def __init__(self):
        self.actions = {}  # name -> Action object
        self.probes = {}   # name -> Probe object
        self.problems = []  # (file, message)

    def scan(self, actions_dir, probes_dir):
        self.actions = self._scan(actions_dir, Action)
        self.probes = self._scan(probes_dir, Probe)
        return self

    def _scan(self, folder, base):
        found = {}
        if not os.path.isdir(folder):
            return found
        for file_name in sorted(os.listdir(folder)):
            if not file_name.endswith(".py") or file_name.startswith("_"):
                continue
            name = file_name[:-3]
            path = os.path.join(folder, file_name)
            try:
                spec = importlib.util.spec_from_file_location(f"{base.__name__.lower()}_{name}", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
            except Exception as err:
                self.problems.append((path, f"could not load: {err}"))
                continue
            classes = [value for value in vars(module).values()
                       if isinstance(value, type) and issubclass(value, base) and value is not base]
            if len(classes) != 1:
                self.problems.append((path, f"needs exactly one {base.__name__} class"))
                continue
            found[name] = classes[0]()
        return found
