"""The values a job can use while it runs.

    input.<name>     what the user picked
    setting.<name>   this machine's settings
    data.<name>      the job's data, worked out when asked for
    probe.<name>     read from the machine, fresh every time
    steps.<id>.<x>   what an earlier step returned
"""
from core import template
from core.action import build_params
from core.expr import ExprError


class Scope:
    def __init__(self, job, inputs, settings, steps, registry, ports):
        self.job = job
        self.inputs = inputs
        self.settings = settings
        self.steps = steps
        self.registry = registry
        self.ports = ports
        self._resolving = []

    def lookup(self, path):
        name = ".".join(path)
        root, rest = path[0], path[1:]
        if root in ("data", "probe") and not rest:
            raise ExprError(f"'{name}' needs a name after the dot")
        if root == "input":
            value = self.inputs
        elif root == "setting":
            value = self.settings
        elif root == "steps":
            value = self.steps
        elif root == "data":
            value, rest = self.data(rest[0]), rest[1:]
        elif root == "probe":
            value, rest = self.probe(rest[0]), rest[1:]
        else:
            raise ExprError(f"unknown name '{name}'")
        for key in rest:
            try:
                value = value[key]
            except (KeyError, TypeError, IndexError):
                raise ExprError(f"'{name}' has no value yet")
        return value

    def data(self, key):
        if key not in self.job.data:
            raise ExprError(f"unknown data field '{key}'")
        if key in self._resolving:
            raise ExprError(f"data field '{key}' refers to itself")
        self._resolving.append(key)
        try:
            return template.resolve(self.job.data[key], self)
        finally:
            self._resolving.remove(key)

    def probe(self, name):
        if name not in self.job.probes:
            raise ExprError(f"unknown probe '{name}'")
        spec = dict(self.job.probes[name])
        kind = spec.pop("type", "")
        if kind not in self.registry.probes:
            raise ExprError(f"probe '{name}': unknown type '{kind}'")
        probe = self.registry.probes[kind]
        given = template.resolve(spec, self)
        try:
            return probe.read(build_params(probe.params, given, f"probe '{name}'"), self.ports)
        except ValueError as err:
            raise ExprError(str(err))
