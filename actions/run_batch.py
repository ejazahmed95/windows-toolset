from core.action import Action, Param


class RunBatch(Action):
    params = {
        "path": Param("path", required=True),
        "args": Param("list", default=[]),
        "cwd": Param("path"),
        "env": Param("dict", default={}),
        "ok_exit_codes": Param("list", default=[0]),
    }

    def describe(self, p):
        return "Run batch file " + " ".join([p.path] + [str(arg) for arg in p.args])

    def run(self, p, ctx):
        command = ["cmd", "/c", p.path] + [str(arg) for arg in p.args]
        code = ctx.run(command, cwd=p.cwd, env=p.env)
        if code not in p.ok_exit_codes:
            return ctx.fail(f"exit code {code}", exit_code=code)
        return ctx.ok(f"exit code {code}", exit_code=code)
