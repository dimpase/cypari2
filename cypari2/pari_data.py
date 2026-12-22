"""Locate the independently installed, platform-independent PARI data wheels."""

import os
from pathlib import Path


def get_data_dir():
    """Return PARI's data directory, or ``None`` to use its compiled default.

    An explicit ``GP_DATA_DIR`` always wins. Installed distributions register
    no-argument directory providers in the ``cypari2.pari_data`` entry-point
    group. The data wheels return their shared ``cypari2_data/pari`` directory;
    distributors can instead provide an existing system PARI data directory.
    Providers must return the same existing absolute directory because PARI
    accepts a single directory, not a search path. No data is copied or
    downloaded at import time, and providers must not import cypari2 itself.
    """
    if "GP_DATA_DIR" in os.environ:
        return os.environ["GP_DATA_DIR"]
    from importlib.metadata import entry_points

    roots = set()
    for entry_point in entry_points(group="cypari2.pari_data"):
        try:
            directory = Path(entry_point.load()())
        except (ImportError, AttributeError, TypeError, ValueError, OSError) as error:
            raise RuntimeError(f"Cannot load PARI data provider {entry_point.name!r}") from error
        if not directory.is_absolute() or not directory.is_dir():
            raise RuntimeError(
                f"PARI data provider {entry_point.name!r} must return an existing absolute directory"
            )
        roots.add(directory.resolve())
    if len(roots) > 1:
        raise RuntimeError(
            "PARI data providers returned different directories. "
            "Install the cypari2-* data packages together in one environment, "
            "or set GP_DATA_DIR to a complete PARI data directory."
        )
    return str(roots.pop()) if roots else None
