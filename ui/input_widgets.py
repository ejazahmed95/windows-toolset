"""One widget per input type, and the form that holds them."""
import dearpygui.dearpygui as dpg

from ui import theme


class InputForm:
    def __init__(self, tag, definitions, values, used_by=None, on_change=None):
        self.tag = tag
        self.definitions = definitions
        self.start = values
        self.used_by = used_by or {}
        self.on_change = on_change

    def widget(self, name):
        return f"{self.tag}.{name}"

    def build(self):
        if not self.definitions:
            dpg.add_text("This needs no inputs.", color=theme.MUTED)
        for definition in self.definitions:
            value = self.start.get(definition.name, definition.default)
            with dpg.group(horizontal=True):
                dpg.add_text(definition.display.ljust(14))
                self._add(definition, value)
            if definition.help:
                with dpg.tooltip(self.widget(definition.name)):
                    dpg.add_text(definition.help)
            if definition.name in self.used_by:
                dpg.add_text("    used by " + ", ".join(self.used_by[definition.name]), color=theme.DIM)

    def _add(self, definition, value):
        options = {"tag": self.widget(definition.name), "callback": self._changed, "width": 190}
        if definition.type == "bool":
            options.pop("width")
            dpg.add_checkbox(default_value=bool(value), **options)
        elif definition.type == "choice":
            if value not in definition.choices and definition.choices:
                value = definition.choices[0]
            dpg.add_combo(definition.choices, default_value=value, **options)
        elif definition.type == "int":
            dpg.add_input_int(default_value=int(value or 0), **options)
        else:  # text, path
            dpg.add_input_text(default_value=str(value or ""), **options)

    def _changed(self):
        if self.on_change:
            self.on_change()

    def values(self):
        return {definition.name: dpg.get_value(self.widget(definition.name))
                for definition in self.definitions}

    def missing(self):
        """Display names of required inputs that are still empty."""
        values = self.values()
        return [definition.display for definition in self.definitions
                if definition.required and definition.type in ("text", "path")
                and not str(values[definition.name]).strip()]

    def lock(self, locked):
        for definition in self.definitions:
            dpg.configure_item(self.widget(definition.name), enabled=not locked)
