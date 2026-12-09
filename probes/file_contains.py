import os

from core.action import Param, Probe


class FileContains(Probe):
    params = {"path": Param("path", required=True), "text": Param("text", required=True)}

    def read(self, p, ctx):
        if not os.path.exists(p.path):
            return False
        with open(p.path, encoding="utf-8", errors="replace") as handle:
            return p.text in handle.read()
