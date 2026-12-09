from core.action import Param, Probe


class P4PendingResolves(Probe):
    """How many files under the path(s) still need resolving."""

    params = {
        "path": Param("list", required=True),
        "port": Param("text", default=""),
    }

    def read(self, p, ctx):
        return sum(len(ctx.p4.pending_resolves(p.port, path)) for path in p.path)
