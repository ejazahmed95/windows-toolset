import os

from core.action import Param, Probe


class FileExists(Probe):
    params = {"path": Param("path", required=True)}

    def read(self, p, ctx):
        return os.path.exists(p.path)
