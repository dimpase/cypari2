"""Validate prepared PARI payloads and include them in Meson source releases.

The preparation command copies this shared helper into each data project.
Published source archives therefore build without the parent checkout.
"""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def verify_payload():
    provenance = ROOT / "PROVENANCE.json"
    if not provenance.is_file():
        raise ValueError("PARI data not prepared; run tools/build_pari_data.py --prepare-only")
    expected = json.loads(provenance.read_text())["files"]
    root = ROOT / "src/cypari2_data/pari"
    if any(path.is_symlink() for path in root.rglob("*")):
        raise ValueError("PARI data payload contains a symlink")
    actual = {path.relative_to(root).as_posix(): path
              for path in root.rglob("*") if path.is_file()}
    if not expected or expected.keys() != actual.keys():
        raise ValueError("PARI data payload is missing or contains unexpected files")
    for name, digest in expected.items():
        if hashlib.sha256(actual[name].read_bytes()).hexdigest() != digest:
            raise ValueError(f"Modified PARI data payload: {name}")


if __name__ == "__main__":
    verify_payload()
    if sys.argv[1:] == ["dist"]:
        destination = Path(os.environ["MESON_PROJECT_DIST_ROOT"])
        for name in ("_build.py", "PROVENANCE.json", "LICENSE"):
            shutil.copy2(ROOT / name, destination / name)
        shutil.copytree(ROOT / "src", destination / "src", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
