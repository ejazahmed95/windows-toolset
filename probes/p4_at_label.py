from core.action import Param, Probe


class P4AtLabel(Probe):
    """True when every path is already at the label (a sync would change nothing)."""

    params = {
        "path": Param("list", required=True),
        "label": Param("text", default=""),
        "port": Param("text", default=""),
    }

    def read(self, p, ctx):
        return all(ctx.p4.at_label(p.port, path, p.label) for path in p.path)
