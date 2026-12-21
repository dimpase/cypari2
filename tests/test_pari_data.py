"""Data-directory discovery without importing or initializing libpari."""

import importlib.util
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


@pytest.mark.parametrize("value", ["/custom/pari", ""])
def test_environment_override(monkeypatch, value):
    monkeypatch.setenv("GP_DATA_DIR", value)
    def unexpected_lookup(name):
        pytest.fail("Explicit data directory must bypass wheel discovery")
    monkeypatch.setattr(pari_data, "find_spec", unexpected_lookup)
    assert pari_data.get_data_dir() == value


def test_absent_wheels_keep_compiled_default(monkeypatch):
    monkeypatch.setattr(pari_data, "find_spec", lambda name: None)
    assert pari_data.get_data_dir() is None


def test_namespace_root(monkeypatch, tmp_path):
    root = tmp_path / "cypari2_data"
    (root / "pari" / "galdata").mkdir(parents=True)
    monkeypatch.setattr(pari_data, "find_spec", lambda name: SimpleNamespace(
        submodule_search_locations=[str(root), str(tmp_path / "absent")]))
    assert pari_data.get_data_dir() == str(root / "pari")


def test_split_installation_is_not_silently_hidden(monkeypatch, tmp_path):
    roots = [tmp_path / "user", tmp_path / "venv"]
    for root in roots:
        (root / "pari").mkdir(parents=True)
    monkeypatch.setattr(pari_data, "find_spec", lambda name: SimpleNamespace(
        submodule_search_locations=list(map(str, roots))))
    with pytest.raises(RuntimeError, match="different directories"):
        pari_data.get_data_dir()
