from core.action import Action, Param


class RunExe(Action):
    params = {
        "path": Param("path", required=True),
        "args": Param("list", default=[]),
        "cwd": Param("path"),
        "ok_exit_codes": Param("list", default=[0]),
        "wait": Param("bool", default=True),
    }

    def describe(self, p):
        return "Run " + " ".join([p.path] + [str(arg) for arg in p.args])

    def run(self, p, ctx):
        command = [p.path] + [str(arg) for arg in p.args]
        if not p.wait:
            ctx.process.start(command, cwd=p.cwd)
            return ctx.ok("started")
        code = ctx.run(command, cwd=p.cwd)
        if code not in p.ok_exit_codes:
            return ctx.fail(f"exit code {code}", exit_code=code)
        return ctx.ok(f"exit code {code}", exit_code=code)
