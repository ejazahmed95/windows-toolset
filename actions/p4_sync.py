from core.action import Action, Param


class P4Sync(Action):
    """Sync depot paths from one p4 server, to latest or to a label."""

    params = {
        "server": Param("dict", default={}),  # { port, user, workspace }, usually ${setting.p4_servers.<name>}
        "paths": Param("list", required=True),
        "label": Param("text", default=""),
    }

    def describe(self, p):
        where = f" at label {p.label}" if p.label else ""
        port = p.server.get("port") if isinstance(p.server, dict) else ""
        server = f" from {port}" if port else ""
        return f"p4 sync {len(p.paths)} path(s){server}{where}: " + ", ".join(p.paths)

    def run(self, p, ctx):
        changed = 0
        for path in p.paths:
            files = ctx.p4.sync(p.server, path, p.label, on_line=ctx.log, cancel=ctx.cancel)
            changed += len(files)
        return ctx.ok(f"{changed} files", files_changed=changed)
