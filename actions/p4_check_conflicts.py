from core.action import Action, Param


class P4CheckConflicts(Action):
    params = {
        "server": Param("dict", default={}),  # { port, user, workspace }
        "paths": Param("list", required=True),
    }

    def describe(self, p):
        return f"Check {len(p.paths)} path(s) for files that need resolving"

    def run(self, p, ctx):
        files = []
        for path in p.paths:
            files += ctx.p4.pending_resolves(p.server, path)
        if files:
            return ctx.ok(f"{len(files)} files need resolving", count=len(files), files=files)
        return ctx.ok("nothing to resolve", count=0, files=[])
