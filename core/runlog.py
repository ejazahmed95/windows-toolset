"""Keeps a log and the end state of every run in runs/<time>-<name>/."""
import os
import re
import time

from ruamel.yaml import YAML


class RunLog:
    def __init__(self, runs_dir):
        self.runs_dir = runs_dir
        self.folder = None
        self._file = None

    def open(self, title):
        if not self.runs_dir:
            return
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        self.folder = os.path.join(self.runs_dir, time.strftime("%Y%m%d-%H%M%S") + "-" + slug)
        os.makedirs(self.folder, exist_ok=True)
        self._file = open(os.path.join(self.folder, "log.txt"), "a", encoding="utf-8")

    def line(self, text):
        if self._file:
            self._file.write(text + "\n")
            self._file.flush()

    def close(self, run):
        if not self._file:
            return
        self._file.close()
        self._file = None
        state = {
            "title": run.title,
            "state": run.state,
            "dry_run": run.dry,
            "jobs": [{
                "name": job.name,
                "state": job.state,
                "note": job.note,
                "seconds": round(job.seconds, 1),
                "inputs": dict(job.inputs),
                "steps": [{"id": step.id, "state": step.state, "note": step.note}
                          for step in job.steps],
            } for job in run.jobs.values()],
        }
        with open(os.path.join(self.folder, "state.yaml"), "w", encoding="utf-8") as handle:
            YAML(typ="safe").dump(state, handle)
