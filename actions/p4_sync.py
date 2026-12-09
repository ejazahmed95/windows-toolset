from core.action import Action, Param


class P4Sync(Action):
    params = {
        "paths": Param("list", required=True),
        "label": Param("text", default=""),
        "port": Param("text", default=""),
    }

    def describe(self, p):
        where = f" at label {p.label}" if p.label else ""
        return f"p4 sync {len(p.paths)} path(s){where}: " + ", ".join(p.paths)

    def run(self, p, ctx):
        changed = 0
        for path in p.paths:
            files = ctx.p4.sync(p.port, path, p.label, on_line=ctx.log, cancel=ctx.cancel)
            changed += len(files)
        return ctx.ok(f"{changed} files", files_changed=changed)
