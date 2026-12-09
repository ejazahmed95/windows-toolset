from core.action import Action, Param


class Wait(Action):
    """Stops for a manual action.

    open:  a tool or file to open for the user to deal with it in
    check: a condition that is true once the problem is gone
    allow: the buttons to show: continue, recheck, skip (Cancel is always there)
    """

    params = {
        "message": Param("text", required=True),
        "details": Param("any"),
        "open": Param("path"),
        "check": Param("condition"),
        "allow": Param("list", default=["continue", "skip"]),
    }

    def describe(self, p):
        return "Wait for you: " + p.message

    def run(self, p, ctx):
        if p.open:
            ctx.shell.open(p.open)
            ctx.log(f"opened {p.open}")
        buttons = [name for name in p.allow
                   if name != "cancel" and (name != "recheck" or p.check)]
        details = p.details if isinstance(p.details, list) else ([p.details] if p.details else [])
        message = p.message
        while True:
            choice = ctx.ask(message, details, buttons)
            if choice == "skip":
                return ctx.skip()
            fixed = not p.check or ctx.check(p.check)
            if choice == "continue" and fixed:
                return ctx.ok("done by you")
            note = "Checked: it is fixed. Press Continue." if fixed else "Checked: not fixed yet."
            message = f"{p.message}\n{note}"
            ctx.log(note)
