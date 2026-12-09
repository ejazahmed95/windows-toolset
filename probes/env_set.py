import os

from core.action import Param, Probe


class EnvSet(Probe):
    params = {"name": Param("text", required=True)}

    def read(self, p, ctx):
        return bool(os.environ.get(p.name))
