"""Toolset: run jobs and recipes described in data/ from one button.

    python toolset.py
"""
import os

from ports import Ports, ProcessRunner, Shell
from ui.app import App


def main():
    tool_dir = os.path.dirname(os.path.abspath(__file__))
    App(tool_dir, Ports(ProcessRunner(), Shell())).run()


if __name__ == "__main__":
    main()
