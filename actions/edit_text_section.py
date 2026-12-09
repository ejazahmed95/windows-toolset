import os
import shutil

from core.action import Action, Param

MODES = ("replace_section", "append_once", "remove_section")


class EditTextSection(Action):
    """Keeps a marked block inside a text file. Running it twice changes nothing more.

        # >>> toolset: <section> >>>
        ...content...
        # <<< toolset: <section> <<<
    """

    params = {
        "file": Param("path", required=True),
        "section": Param("text", required=True),
        "content": Param("text"),
        "content_file": Param("text"),  # a file in resources/
        "mode": Param("text", default="replace_section"),
        "comment": Param("text", default="#"),
    }

    def describe(self, p):
        return f"{p.mode} '{p.section}' in {p.file}"

    def run(self, p, ctx):
        if p.mode not in MODES:
            return ctx.fail(f"mode must be one of {', '.join(MODES)}")
        content = p.content or ""
        if p.content_file:
            path = os.path.join(ctx.resources_dir, p.content_file)
            with open(path, encoding="utf-8") as handle:
                content = ctx.fill(handle.read())

        old = ""
        if os.path.exists(p.file):
            with open(p.file, encoding="utf-8", newline="") as handle:
                old = handle.read()
        new = edit(old, p.section, content, p.mode, p.comment)
        if new == old:
            return ctx.ok("no change", changed=False)
        if os.path.exists(p.file) and not os.path.exists(p.file + ".bak"):
            shutil.copyfile(p.file, p.file + ".bak")
        os.makedirs(os.path.dirname(os.path.abspath(p.file)), exist_ok=True)
        with open(p.file, "w", encoding="utf-8", newline="") as handle:
            handle.write(new)
        return ctx.ok("file updated", changed=True)


def edit(text, section, content, mode, comment="#"):
    """Return `text` with the section replaced, added or removed."""
    newline = "\r\n" if "\r\n" in text else "\n"
    start = f"{comment} >>> toolset: {section} >>>"
    end = f"{comment} <<< toolset: {section} <<<"
    block = newline.join([start] + content.splitlines() + [end])
    first = text.find(start)
    last = text.find(end, first) if first >= 0 else -1
    found = first >= 0 and last >= 0

    if mode == "remove_section":
        if not found:
            return text
        rest = text[last + len(end):]
        if rest.startswith(newline):
            rest = rest[len(newline):]
        return text[:first] + rest
    if found:
        if mode == "append_once":
            return text
        return text[:first] + block + text[last + len(end):]
    gap = newline if text and not text.endswith(("\n", "\r")) else ""
    return text + gap + block + newline
