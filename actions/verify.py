from core.action import Action, Param


class Verify(Action):
    """A list of conditions. Each one that is false is reported.

        checks:
          - that: probe.exe_exists
            else: Game exe not found
    """

    params = {"checks": Param("checks", required=True)}

    def describe(self, p):
        return "Verify: " + "; ".join(str(check.get("that")) for check in p.checks)

    def run(self, p, ctx):
        wrong = []
        for check in p.checks:
            if not ctx.check(check["that"]):
                wrong.append(str(check.get("else") or f"not true: {check['that']}"))
        for line in wrong:
            ctx.log(line)
        if wrong:
            return ctx.fail("; ".join(wrong))
        return ctx.ok(f"{len(p.checks)} check(s) passed")
