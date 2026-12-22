"""Archive validation and offline wheel tests for independent PARI data packages."""

import hashlib
import importlib.util
import io
import json
import shutil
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


def test_offline_sdist_wheels_have_disjoint_payloads(prepared_sea, tmp_path, monkeypatch):
    projects, cache = prepared_sea
    # The build backend must not depend on the upstream archives or builder tool.
    for archive in cache.iterdir():
        archive.unlink()
    monkeypatch.setenv("PIP_NO_INDEX", "1")
    output = tmp_path / "dist"
    for project in projects.values():
        builder.build_package(project, output, no_isolation=True)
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
            entry_points = archive.read(next(n for n in archive.namelist()
                                            if n.endswith("/entry_points.txt"))).decode()
            assert "[cypari2.pari_data]" in entry_points
            assert ":get_data_dir" in entry_points
            assert any(n.endswith("/LICENSE") for n in archive.namelist())
    assert installed == {"cypari2_data/pari/seadata/sea0", "cypari2_data/pari/seadata/sea401",
                         "cypari2_data/_seadata_small.py", "cypari2_data/_seadata.py"}
    sdists = list(output.glob("*.tar.gz"))
    assert len(sdists) == 2
    for sdist in sdists:
        with tarfile.open(sdist) as archive:
            paths = {"/".join(Path(name).parts[1:]) for name in archive.getnames()}
            assert {"LICENSE", "_build.py", "PROVENANCE.json", "meson.build"} <= paths


@pytest.mark.parametrize("change", ["modified", "missing", "extra", "symlink"])
def test_modified_source_payload_is_rejected(prepared_sea, tmp_path, change):
    projects, _ = prepared_sea
    project = projects["seadata-small"]
    payload = project / "src/cypari2_data/pari/seadata"
    if change == "modified":
        (payload / "sea0").write_bytes(b"modified")
    elif change == "missing":
        (payload / "sea0").unlink()
    elif change == "extra":
        (payload / "extra").write_bytes(b"unexpected")
    else:
        (payload / "linked-directory").symlink_to(tmp_path, target_is_directory=True)
    result = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation", "--outdir", str(tmp_path / "dist"), str(project)],
        check=False, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "PARI data payload" in result.stdout + result.stderr


def test_unprepared_project_has_actionable_error(tmp_path):
    project = tmp_path / "unprepared"
    shutil.copytree(builder.DATA / "projects/galdata", project,
                    ignore=shutil.ignore_patterns("src", "_build.py", "PROVENANCE.json", "LICENSE"))
    result = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation", str(project)],
        check=False, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "PARI data not prepared; run tools/build_pari_data.py --prepare-only" in result.stdout + result.stderr


def test_nested_checkout_dist_includes_ignored_payload(prepared_sea, tmp_path):
    projects, _ = prepared_sea
    checkout = tmp_path / "checkout"
    project = checkout / "data/projects/seadata-small"
    shutil.copytree(projects["seadata-small"], project)
    (checkout / ".gitignore").write_text(
        "src/\n_build.py\nPROVENANCE.json\nLICENSE\n.mesonpy-*/\n")
    subprocess.run(["git", "init", "--quiet", str(checkout)], check=True)
    subprocess.run(["git", "-C", str(checkout), "add", "."], check=True)
    subprocess.run(["git", "-C", str(checkout), "-c", "user.name=PARI data tests",
                    "-c", "user.email=sage-devel@googlegroups.com", "-c", "commit.gpgsign=false",
                    "commit", "--quiet", "-m", "Nested source projects"], check=True)
    tracked = subprocess.check_output(["git", "-C", str(checkout), "ls-files"], text=True)
    assert "PROVENANCE.json" not in tracked
    output = tmp_path / "dist"
    builder.build_package(project, output, no_isolation=True)
    with tarfile.open(next(output.glob("*.tar.gz"))) as archive:
        paths = {"/".join(Path(name).parts[1:]) for name in archive.getnames()}
        assert {"LICENSE", "_build.py", "PROVENANCE.json", "meson.build",
                "src/cypari2_data/pari/seadata/sea0", "src/cypari2_data/_seadata_small.py"} <= paths
        assert not any(path.startswith("data/") for path in paths)


def test_wheels_reproduce_with_source_date_epoch(prepared_sea, tmp_path, monkeypatch):
    projects, _ = prepared_sea
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1000000000")
    wheels = []
    for attempt in ("first", "second"):
        output = tmp_path / attempt
        builder.build_package(projects["seadata-small"], output, no_isolation=True)
        wheels.append(next(output.glob("*.whl")))
    assert wheels[0].read_bytes() == wheels[1].read_bytes()
    with zipfile.ZipFile(wheels[0]) as archive:
        assert {info.date_time for info in archive.infolist()} == {(2001, 9, 9, 1, 46, 40)}
