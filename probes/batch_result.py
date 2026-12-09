from core.action import Param, Probe


class BatchResult(Probe):
    """The exit code of a batch file. Write a small .bat for any check you need.

    0 usually means "yes" or "nothing to do"; a count can be returned with exit /b <n>.
    """

    params = {
        "path": Param("path", required=True),
        "args": Param("list", default=[]),
        "cwd": Param("path"),
    }

    def read(self, p, ctx):
        command = ["cmd", "/c", p.path] + [str(arg) for arg in p.args]
        return ctx.process.run(command, cwd=p.cwd)
