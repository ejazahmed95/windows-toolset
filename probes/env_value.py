import os

from core.action import Param, Probe


class EnvValue(Probe):
    params = {"name": Param("text", required=True)}

    def read(self, p, ctx):
        return os.environ.get(p.name, "")
