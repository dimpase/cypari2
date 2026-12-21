"""Archive validation and offline wheel tests for independent PARI data packages."""

import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "build_pari_data.py"
spec = importlib.util.spec_from_file_location("build_pari_data", TOOL)
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def archive_bytes(entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, contents, kind in entries:
            member = tarfile.TarInfo(name)
            member.type = kind
            member.size = len(contents)
            if kind == tarfile.SYMTYPE:
                member.linkname = "../../outside"
            archive.addfile(member, io.BytesIO(contents))
    return stream.getvalue()


def specification(data, root="data/galdata"):
    return {"archive": "example.tgz", "root": root,
            "sha256": hashlib.sha256(data).hexdigest()}


def test_nested_archive_files_are_preserved():
    data = archive_bytes([("data/galdata/80/22/name", b"group", tarfile.REGTYPE)])
    assert builder.read_archive(data, specification(data)) == {"80/22/name": b"group"}


def test_corrupt_archive_is_rejected_before_extraction():
    data = archive_bytes([("data/galdata/a", b"data", tarfile.REGTYPE)])
    spec = specification(data)
    with pytest.raises(ValueError, match="Checksum mismatch"):
        builder.read_archive(data + b"corruption", spec)


@pytest.mark.parametrize("name,kind", [
    ("data/galdata/../../escape", tarfile.REGTYPE),
    ("/data/galdata/absolute", tarfile.REGTYPE),
    ("data/galdata/back\\slash", tarfile.REGTYPE),
    ("data/other/file", tarfile.REGTYPE),
    ("data/galdata/link", tarfile.SYMTYPE),
    ("data/galdata/link", tarfile.LNKTYPE),
])
def test_unsafe_or_unexpected_members_are_rejected(name, kind):
    data = archive_bytes([(name, b"", kind)])
    with pytest.raises(ValueError):
        builder.read_archive(data, specification(data))


def test_duplicate_archive_members_are_rejected():
    entry = ("data/galdata/file", b"data", tarfile.REGTYPE)
    data = archive_bytes([entry, entry])
    with pytest.raises(ValueError, match="Duplicate"):
        builder.read_archive(data, specification(data))


def test_supplement_requires_identical_small_files():
    assert builder.subtract_base({"small": b"a", "large": b"b"}, {"small": b"a"}) == {"large": b"b"}
    for full in ({}, {"small": b"different"}):
        with pytest.raises(ValueError, match="identical base file"):
            builder.subtract_base(full, {"small": b"a"})


@pytest.fixture
def prepared_sea(tmp_path):
    specs = builder.specifications()
    cache = tmp_path / "archives"
    cache.mkdir()
    entries = [("data/seadata/sea0", b"small polynomial data", tarfile.REGTYPE)]
    for name, additions in (("seadata-small", []), ("seadata", [
            ("data/seadata/sea401", b"large polynomial data", tarfile.REGTYPE)])):
        data = archive_bytes(entries + additions)
        specs[name] = dict(specs[name], sha256=hashlib.sha256(data).hexdigest())
        (cache / specs[name]["archive"]).write_bytes(data)
    projects = {name: builder.prepare_package(name, specs, cache, tmp_path / "sources", offline=True)
                for name in ("seadata-small", "seadata")}
    return projects, cache


def test_preparation_records_provenance_and_excludes_small_files(prepared_sea):
    projects, _ = prepared_sea
    small = projects["seadata-small"]
    manifest = json.loads((small / "PROVENANCE.json").read_text())
    assert manifest["files"] == {
        "seadata/sea0": hashlib.sha256(b"small polynomial data").hexdigest()}
    assert manifest["upstream"][0]["url"].endswith("seadata-small.tgz")
    full = projects["seadata"] / "src/cypari2_data/pari/seadata"
    assert {p.name for p in full.iterdir()} == {"sea401"}


def test_offline_sdist_wheels_have_disjoint_payloads(prepared_sea, tmp_path):
    projects, cache = prepared_sea
    # The build backend must not depend on the upstream archives or builder tool.
    for archive in cache.iterdir():
        archive.unlink()
    env = dict(os.environ, PIP_NO_INDEX="1")
    output = tmp_path / "dist"
    for project in projects.values():
        result = subprocess.run(
            [sys.executable, "-m", "build", "--no-isolation", "--outdir", str(output), str(project)],
            check=False, env=env, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr
    wheels = sorted(output.glob("*.whl"))
    assert len(wheels) == 2
    installed = set()
    for wheel in wheels:
        assert wheel.name.endswith("-py3-none-any.whl")
        with zipfile.ZipFile(wheel) as archive:
            payload = {name for name in archive.namelist() if name.startswith("cypari2_data/")}
            assert payload
            assert not payload & installed
            assert not any(name.endswith("__init__.py") for name in payload)
            installed.update(payload)
            metadata = archive.read(next(n for n in archive.namelist() if n.endswith("/METADATA"))).decode()
            if wheel.name.startswith("cypari2_seadata-"):
                assert "Requires-Dist: cypari2-seadata-small==20090618.1" in metadata
            assert "License-Expression: GPL-2.0-or-later" in metadata
            assert "SHA-256" in metadata
    assert installed == {"cypari2_data/pari/seadata/sea0", "cypari2_data/pari/seadata/sea401"}
    assert len(list(output.glob("*.tar.gz"))) == 2


def test_modified_source_payload_is_rejected(prepared_sea, tmp_path):
    projects, _ = prepared_sea
    project = projects["seadata-small"]
    (project / "src/cypari2_data/pari/seadata/sea0").write_bytes(b"modified")
    result = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation", "--outdir", str(tmp_path / "dist"), str(project)],
        check=False, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "Modified PARI data payload" in result.stdout + result.stderr
