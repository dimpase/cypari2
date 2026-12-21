"""Setuptools build commands that reject missing or modified archive payloads."""
import hashlib
import json
import os
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist
from setuptools.errors import SetupError

# Match the upstream release date for reproducible wheel ZIP timestamps.
os.environ.setdefault("SOURCE_DATE_EPOCH", "1245283200")


def verify_payload():
    provenance = Path("PROVENANCE.json")
    if not provenance.is_file():
        raise SetupError("PARI data not prepared; run tools/build_pari_data.py --prepare-only in the cypari2 checkout")
    expected = json.loads(provenance.read_text())["files"]
    root = Path("src/cypari2_data/pari")
    actual = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
    if not expected or expected.keys() != actual.keys():
        raise SetupError("PARI data payload is missing or contains unexpected files")
    for name, digest in expected.items():
        if hashlib.sha256(actual[name].read_bytes()).hexdigest() != digest:
            raise SetupError(f"Modified PARI data payload: {name}")


class CheckedBuildPy(build_py):
    def run(self):
        verify_payload()
        super().run()


class CheckedSdist(sdist):
    def run(self):
        verify_payload()
        super().run()


setup(cmdclass={"build_py": CheckedBuildPy, "sdist": CheckedSdist})
