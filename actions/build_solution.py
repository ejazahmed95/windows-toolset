from core.action import Action, Param

MODES = ("build", "rebuild", "clean")


class BuildSolution(Action):
    """Builds a Visual Studio solution through IncrediBuild's BuildConsole."""

    params = {
        "build_console": Param("path", required=True),
        "solution": Param("path", required=True),
        "config": Param("text", required=True),
        "platform": Param("text", required=True),
        "project": Param("text", default=""),
        "mode": Param("text", default="build"),
    }

    def command(self, p):
        command = [p.build_console, p.solution, f"/{p.mode}", f"/cfg={p.config}|{p.platform}"]
        if p.project:
            command.append(f"/prj={p.project}")
        return command

    def describe(self, p):
        return " ".join(self.command(p))

    def run(self, p, ctx):
        if p.mode not in MODES:
            return ctx.fail(f"mode must be one of {', '.join(MODES)}")
        code = ctx.run(self.command(p))
        if code != 0:
            return ctx.fail(f"build failed, exit code {code}", exit_code=code)
        return ctx.ok("built", exit_code=code)
