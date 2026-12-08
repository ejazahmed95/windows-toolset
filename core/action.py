"""What every action file and probe file builds on.

An action file in actions/ holds one class that extends Action.
A probe file in probes/ holds one class that extends Probe.
The file name is the name used in the job files.
"""
import os


class Param:
    """One parameter of an action or probe.

    kind: text, bool, int, list, dict, path, condition, any
    """

    def __init__(self, kind="text", required=False, default=None):
        self.kind = kind
        self.required = required
        self.default = default


class Params:
    """The filled-in parameters, read as p.path, p.args, ..."""

    def __init__(self, values):
        self.__dict__.update(values)


class Result:
    def __init__(self, state, message="", outputs=None):
        self.state = state  # ok, failed, skipped
        self.message = message
        self.outputs = outputs or {}


class Action:
    params = {}

    def describe(self, p):
        """One line for the dry run: what this step would do."""
        return ""

    def run(self, p, ctx):
        raise NotImplementedError


class Probe:
    params = {}

    def read(self, p, ctx):
        raise NotImplementedError


def build_params(spec, given, where):
    """Check `given` against an action's or probe's params and fill in defaults."""
    values = {}
    for name in given:
        if name not in spec:
            raise ValueError(f"{where}: unknown parameter '{name}'")
    for name, param in spec.items():
        value = given.get(name)
        if value is None:
            if param.required:
                raise ValueError(f"{where}: missing parameter '{name}'")
            value = param.default
            if isinstance(value, (list, dict)):
                value = type(value)(value)  # a fresh copy each time
        elif param.kind == "list" and not isinstance(value, list):
            value = [value]
        elif param.kind == "path":
            value = os.path.normpath(str(value))
        elif param.kind == "int":
            value = int(value)
        elif param.kind == "text":
            value = str(value)
        values[name] = value
    return Params(values)
