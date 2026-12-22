"""Data-directory discovery without importing or initializing libpari."""

import importlib.metadata
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

source = Path(__file__).parents[1] / "cypari2" / "pari_data.py"
if source.is_file():
    spec = importlib.util.spec_from_file_location("pari_data_under_test", source)
    pari_data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pari_data)
else:
    from cypari2 import pari_data


@pytest.fixture(autouse=True)
def no_override(monkeypatch):
    monkeypatch.delenv("GP_DATA_DIR", raising=False)


def register(monkeypatch, *directories):
    providers = [SimpleNamespace(name=f"provider-{i}", load=lambda path=path: lambda: path)
                 for i, path in enumerate(directories)]

    def entry_points(*, group):
        assert group == "cypari2.pari_data"
        return providers

    monkeypatch.setattr(importlib.metadata, "entry_points", entry_points)


@pytest.mark.parametrize("value", ["/custom/pari", ""])
def test_environment_override(monkeypatch, value):
    monkeypatch.setenv("GP_DATA_DIR", value)

    def unexpected_lookup(**kwargs):
        pytest.fail("Explicit data directory must bypass provider discovery")

    monkeypatch.setattr(importlib.metadata, "entry_points", unexpected_lookup)
    assert pari_data.get_data_dir() == value


def test_absent_providers_keep_compiled_default(monkeypatch):
    register(monkeypatch)
    assert pari_data.get_data_dir() is None


def test_shared_wheel_directory(monkeypatch, tmp_path):
    root = tmp_path / "cypari2_data" / "pari"
    root.mkdir(parents=True)
    register(monkeypatch, root, str(root))
    assert pari_data.get_data_dir() == str(root)


def test_equivalent_paths_are_not_split_installations(monkeypatch, tmp_path):
    root = tmp_path / "pari"
    root.mkdir()
    register(monkeypatch, root, root / ".." / "pari")
    assert pari_data.get_data_dir() == str(root)


def test_split_installation_is_not_silently_hidden(monkeypatch, tmp_path):
    roots = [tmp_path / "user", tmp_path / "venv"]
    for root in roots:
        root.mkdir()
    register(monkeypatch, *roots)
    with pytest.raises(RuntimeError, match="different directories"):
        pari_data.get_data_dir()


@pytest.mark.parametrize("location", ["", "relative/pari", None])
def test_invalid_provider_result(monkeypatch, location):
    register(monkeypatch, location)
    with pytest.raises(RuntimeError, match="PARI data provider 'provider-0'"):
        pari_data.get_data_dir()


def test_missing_provider_directory(monkeypatch, tmp_path):
    register(monkeypatch, tmp_path / "absent")
    with pytest.raises(RuntimeError, match="existing absolute directory"):
        pari_data.get_data_dir()


def test_file_is_not_a_data_directory(monkeypatch, tmp_path):
    filename = tmp_path / "not-a-directory"
    filename.write_text("data")
    register(monkeypatch, filename)
    with pytest.raises(RuntimeError, match="existing absolute directory"):
        pari_data.get_data_dir()


def test_broken_provider_import(monkeypatch):
    provider = importlib.metadata.EntryPoint(
        "broken", "_missing_pari_data_provider:get_data_dir", "cypari2.pari_data"
    )
    monkeypatch.setattr(importlib.metadata, "entry_points", lambda **kwargs: [provider])
    with pytest.raises(RuntimeError, match="Cannot load PARI data provider 'broken'"):
        pari_data.get_data_dir()


def test_distributor_can_register_existing_system_data(monkeypatch, tmp_path):
    """Exercise real entry-point metadata without copying native PARI data."""
    system_data = tmp_path / "system-share" / "pari"
    system_data.mkdir(parents=True)
    python_dir = tmp_path / "python"
    python_dir.mkdir()
    module_name = "_test_system_pari_provider"
    (python_dir / f"{module_name}.py").write_text(
        f"def get_data_dir():\n    return {str(system_data)!r}\n"
    )
    metadata = python_dir / "system_pari_data-1.0.dist-info"
    metadata.mkdir()
    (metadata / "METADATA").write_text("Metadata-Version: 2.1\nName: system-pari-data\nVersion: 1.0\n")
    (metadata / "entry_points.txt").write_text(
        f"[cypari2.pari_data]\nsystem = {module_name}:get_data_dir\n"
    )
    distributions = list(importlib.metadata.distributions(path=[str(python_dir)]))
    monkeypatch.setattr(importlib.metadata, "entry_points", lambda **kwargs: [
        ep for distribution in distributions for ep in distribution.entry_points.select(**kwargs)
    ])
    monkeypatch.syspath_prepend(str(python_dir))
    try:
        assert pari_data.get_data_dir() == str(system_data)
    finally:
        sys.modules.pop(module_name, None)
