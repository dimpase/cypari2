"""Locate the independently installed, platform-independent PARI data wheels."""

import os
from importlib.util import find_spec
from pathlib import Path


def get_data_dir():
    """Return PARI's data directory, or ``None`` to use its compiled default.

    An explicit ``GP_DATA_DIR`` always wins. The ``cypari2-*`` data wheels
    contribute disjoint files to the implicit ``cypari2_data`` namespace.
    All of them must be installed in the same site-packages directory because
    PARI accepts a single data directory, not a search path. No data is copied
    or downloaded at import time.
    """
    if "GP_DATA_DIR" in os.environ:
        return os.environ["GP_DATA_DIR"]
    spec = find_spec("cypari2_data")
    if spec is None:
        return None
    roots = {
        (Path(location) / "pari").resolve()
        for location in spec.submodule_search_locations or ()
        if (Path(location) / "pari").is_dir()
    }
    if len(roots) > 1:
        raise RuntimeError(
            "PARI data wheels are installed in different directories. "
            "Install the cypari2-* data packages together in one environment, "
            "or set GP_DATA_DIR to a complete PARI data directory."
        )
    return str(roots.pop()) if roots else None
