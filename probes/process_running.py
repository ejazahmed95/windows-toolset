from core.action import Param, Probe


class ProcessRunning(Probe):
    """True when a program with this image name is running (Windows tasklist)."""

    params = {"name": Param("text", required=True)}

    def read(self, p, ctx):
        lines = []
        ctx.process.run(["tasklist", "/FI", f"IMAGENAME eq {p.name}"], on_line=lines.append)
        return any(p.name.lower() in line.lower() for line in lines)
