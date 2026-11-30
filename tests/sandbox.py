"""Redirect every file the collector writes into a temporary folder.

Listing the paths by hand went wrong once already: the suite wrote a
two-company directory.json straight into docs/data, and a commit published
it. Reflection means a new output file is sandboxed the day it is added,
without anyone remembering to come here.
"""
from pathlib import Path

from collector import run

# These two name folders, not files, and one is read-only input.
NOT_AN_OUTPUT = {"DATA_DIR", "FILTERS_FILE"}


def output_names():
    """Every module constant naming a file the collector writes."""
    return sorted(name for name in dir(run)
                  if name.endswith("_FILE") and name not in NOT_AN_OUTPUT)


def redirected(base):
    """A patch mapping that puts all collector output under `base`."""
    base = Path(base)
    (base / "data").mkdir(parents=True, exist_ok=True)
    paths = {}
    for name in output_names():
        real = Path(getattr(run, name))
        inside_data = real.parent.name == "data"
        paths[name] = base / ("data/" + real.name if inside_data else real.name)
    paths["FILTERS_FILE"] = Path(run.FILTERS_FILE)
    return paths
