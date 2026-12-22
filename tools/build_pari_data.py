"""Prepare and build independent PARI data distributions.

Only this preparation command downloads upstream archives. The generated
source distributions contain their complete payload and build offline using
the ordinary meson-python backend.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
UPSTREAM = "https://pari.math.u-bordeaux.fr/pub/pari/packages/"


def specifications(manifest: Path = DATA / "packages.toml") -> dict:
    with manifest.open("rb") as stream:
        return tomllib.load(stream)


def read_archive(data: bytes, spec: dict) -> dict[str, bytes]:
    """Check the archive digest and return safe, relative data filenames."""
    digest = hashlib.sha256(data).hexdigest()
    if digest != spec["sha256"]:
        raise ValueError(f"Checksum mismatch for {spec['archive']}: {digest}")
    root = PurePosixPath(spec["root"])
    files = {}
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or "\\" in member.name:
                raise ValueError(f"Unsafe archive path: {member.name}")
            if member.isdir():
                if path != root and path not in root.parents and root not in path.parents:
                    raise ValueError(f"Unexpected directory: {member.name}")
                continue
            if not member.isfile():
                raise ValueError(f"Unsupported archive member: {member.name}")
            if root not in path.parents:
                raise ValueError(f"Unexpected data file: {member.name}")
            relative = str(path.relative_to(root))
            if relative in seen:
                raise ValueError(f"Duplicate archive member: {member.name}")
            seen.add(relative)
            with archive.extractfile(member) as stream:
                files[relative] = stream.read()
    if not files:
        raise ValueError(f"Empty data archive: {spec['archive']}")
    return files


def archive_files(spec: dict, archive_dir: Path, *, offline: bool) -> dict[str, bytes]:
    """Download absent archives to a cache, then verify even cached archives."""
    path = archive_dir / spec["archive"]
    if not path.is_file():
        if offline:
            raise FileNotFoundError(f"Archive unavailable offline: {path}")
        archive_dir.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(UPSTREAM + spec["archive"], timeout=120) as response:
            data = response.read()
        # Never save an unverified download under the cached archive name.
        files = read_archive(data, spec)
        with tempfile.NamedTemporaryFile(dir=archive_dir, delete=False) as temporary:
            temporary.write(data)
            temporary_path = Path(temporary.name)
        temporary_path.replace(path)
        return files
    return read_archive(path.read_bytes(), spec)


def subtract_base(files: dict[str, bytes], base: dict[str, bytes]) -> dict[str, bytes]:
    """Make a nonoverlapping supplement, requiring an identical base payload."""
    for filename, contents in base.items():
        if files.get(filename) != contents:
            raise ValueError(f"Supplement does not contain identical base file: {filename}")
    return {name: data for name, data in files.items() if name not in base}


def prepare_package(name: str, specs: dict, archive_dir: Path,
                    source_dir: Path, *, offline: bool = False) -> Path:
    """Hydrate one checked-in source project, replacing any stale payload."""
    spec = specs[name]
    files = archive_files(spec, archive_dir, offline=offline)
    sources = [spec]
    if base := spec.get("extends"):
        files = subtract_base(files, archive_files(specs[base], archive_dir, offline=offline))
        sources.append(specs[base])
    project = source_dir / name
    template = DATA / "projects" / name
    if project.resolve() != template.resolve():
        project.mkdir(parents=True, exist_ok=True)
        for filename in ("pyproject.toml", "README.md", "meson.build"):
            shutil.copyfile(template / filename, project / filename)
    with (project / "pyproject.toml").open("rb") as stream:
        metadata = tomllib.load(stream)["project"]
    if metadata["name"] != "cypari2-" + name or metadata["version"] != spec["version"]:
        raise ValueError(f"Project metadata does not match data/packages.toml: {project}")
    shutil.copyfile(DATA / "_build.py", project / "_build.py")
    shutil.copyfile(ROOT / "LICENSE", project / "LICENSE")
    # Build in a fresh sibling directory so failed extraction leaves no partial payload.
    with tempfile.TemporaryDirectory(prefix=".pari-data-", dir=project) as staging:
        payload = Path(staging) / "cypari2_data" / "pari" / spec["directory"]
        for relative, contents in files.items():
            filename = payload / relative
            filename.parent.mkdir(parents=True, exist_ok=True)
            filename.write_bytes(contents)
        provider = payload.parent.parent / ("_" + name.replace("-", "_") + ".py")
        provider.write_text('from pathlib import Path\n\n\ndef get_data_dir():\n'
                            '    return Path(__file__).with_name("pari")\n')
        destination = project / "src"
        if destination.is_symlink():
            raise ValueError(f"Refusing to replace a symlink: {destination}")
        if destination.exists():
            shutil.rmtree(destination)
        Path(staging).rename(destination)
    provenance = {
        "name": metadata["name"],
        "version": spec["version"],
        "license": "GPL-2.0-or-later",
        "upstream": [{"url": UPSTREAM + source["archive"], "sha256": source["sha256"]}
                     for source in sources],
        "files": {str(PurePosixPath(spec["directory"]) / filename):
                  hashlib.sha256(contents).hexdigest()
                  for filename, contents in sorted(files.items())},
    }
    (project / "PROVENANCE.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(f"Prepared {metadata['name']} {spec['version']}: {len(files)} files", flush=True)
    return project


def build_package(project: Path, outdir: Path, *, no_isolation: bool = False) -> None:
    """Build through meson-python, snapshotting external non-VCS projects.

    Meson's dist hook includes the ignored prepared payload in normal checkout
    builds.  An external ``--source-dir`` has no VCS; give Meson a temporary Git
    snapshot there without modifying the checkout or the prepared source tree.
    """
    with (project / "pyproject.toml").open("rb") as stream:
        version = tomllib.load(stream)["project"]["version"]
    release = datetime.datetime.strptime(version.split(".")[0], "%Y%m%d").replace(
        tzinfo=datetime.timezone.utc)
    env = dict(os.environ)
    env.setdefault("SOURCE_DATE_EPOCH", str(int(release.timestamp())))
    command = [sys.executable, "-m", "build", "--outdir", str(outdir.resolve())]
    if no_isolation:
        command.append("--no-isolation")
    vcs = subprocess.run(["git", "-C", str(project), "rev-parse", "--show-toplevel"],
                         capture_output=True)
    if vcs.returncode == 0:
        subprocess.run([*command, str(project.resolve())], check=True, env=env)
        return
    with tempfile.TemporaryDirectory(prefix="pari-data-build-") as temporary:
        snapshot = Path(temporary) / project.name
        shutil.copytree(project, snapshot, ignore=shutil.ignore_patterns(
            ".git", ".mesonpy-*", "__pycache__", "*.pyc", "build", "dist"))
        subprocess.run(["git", "init", "--quiet", str(snapshot)], check=True)
        subprocess.run(["git", "-C", str(snapshot), "add", "."], check=True)
        subprocess.run(["git", "-C", str(snapshot), "-c", "user.name=PARI data builder",
                        "-c", "user.email=sage-devel@googlegroups.com", "-c", "commit.gpgsign=false",
                        "commit", "--quiet", "-m", "Prepared PARI data source"], check=True)
        subprocess.run([*command, str(snapshot)], check=True, env=env)


def main() -> None:
    specs = specifications()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", action="append", choices=list(specs),
                        help="package to build (repeatable; default: all)")
    parser.add_argument("--archive-dir", type=Path, default=DATA / "archives")
    parser.add_argument("--source-dir", type=Path, default=DATA / "projects")
    parser.add_argument("--outdir", type=Path, default=DATA / "dist")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--offline", action="store_true",
                        help="require all archives already present; do not download")
    parser.add_argument("--no-isolation", action="store_true",
                        help="use installed meson-python/build dependencies")
    args = parser.parse_args()
    for name in args.package or specs:
        project = prepare_package(name, specs, args.archive_dir, args.source_dir,
                                  offline=args.offline)
        if not args.prepare_only:
            build_package(project, args.outdir, no_isolation=args.no_isolation)


if __name__ == "__main__":
    main()
