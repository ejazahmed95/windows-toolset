"""Small files the window writes: an edited job's data, and the last inputs."""
import os
import shutil
import textwrap

from ruamel.yaml import YAML


def _data_block(lines):
    """(first, end): the lines under the top-level `data:` key, or None."""
    for first, line in enumerate(lines):
        if line.startswith("data:"):
            break
    else:
        return None
    end = first + 1
    while end < len(lines) and (not lines[end].strip() or lines[end][0] in " \t#"):
        end += 1
    # blank lines and comments just above the next key belong to that key
    while end - 1 > first and (not lines[end - 1].strip() or lines[end - 1].startswith("#")):
        end -= 1
    return first, end


def data_text(job_path):
    """The `data:` part of a job file exactly as typed, comments included."""
    with open(job_path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    block = _data_block(lines)
    if block is None:
        return ""
    first, end = block
    inline = lines[first][len("data:"):].strip()
    if inline and not inline.startswith("#"):
        return inline + "\n"
    return textwrap.dedent("\n".join(lines[first + 1:end])) + "\n"


def save_data(job_path, text):
    """Replace the `data:` part of a job file. Nothing else in the file changes.
    Keeps a .bak of the old file."""
    parsed = YAML(typ="safe").load(text)
    if parsed is not None and not isinstance(parsed, dict):
        raise ValueError("data must be 'name: value' lines")
    with open(job_path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    new = ["data:"] + ["  " + line if line.strip() else "" for line in text.rstrip().splitlines()]
    block = _data_block(lines)
    if block is None:  # no data yet: put it above the steps
        at = next((i for i, line in enumerate(lines) if line.startswith("steps:")), len(lines))
        lines[at:at] = new + [""]
    else:
        lines[block[0]:block[1]] = new
    shutil.copyfile(job_path, job_path + ".bak")
    with open(job_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def load_last_inputs(data_dir):
    path = os.path.join(data_dir, "last_inputs.local.yaml")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as handle:
            return dict(YAML(typ="safe").load(handle) or {})
    except Exception:
        return {}


def save_last_inputs(data_dir, values):
    path = os.path.join(data_dir, "last_inputs.local.yaml")
    with open(path, "w", encoding="utf-8") as handle:
        YAML(typ="safe").dump(dict(values), handle)
