from core.action import Action, Param


class GitSync(Action):
    """Bring a local git clone up to date: fetch, switch branch, fast-forward only."""

    params = {
        "repo": Param("path", required=True),       # the local clone
        "branch": Param("text", default=""),        # empty: stay on the current branch
        "remote": Param("text", default="origin"),
    }

    def describe(self, p):
        branch = f" {p.remote}/{p.branch}" if p.branch else ""
        return f"git sync {p.repo}{branch}"

    def run(self, p, ctx):
        files = ctx.git.sync(p.repo, p.remote, p.branch, on_line=ctx.log, cancel=ctx.cancel)
        for name in files:
            ctx.log(f"changed: {name}")
        return ctx.ok(f"{len(files)} files", files_changed=len(files))
