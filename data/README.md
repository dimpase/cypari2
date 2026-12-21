# Independent PARI data distributions

The binary cypari2 wheels contain PARI's native library and headers. Its data
packages are separate, platform-independent `py3-none-any` wheels:

| Sage package | PyPI distribution | Data release | Default in Sage |
| --- | --- | --- | --- |
| `pari_galdata` | `cypari2-galdata` | 2008-04-11 | yes |
| `pari_seadata_small` | `cypari2-seadata-small` | 2009-06-18 | yes |
| `pari_elldata` | `cypari2-elldata` | 2021-03-01 | no |
| `pari_galpol` | `cypari2-galpol` | 2018-06-25 | no |
| `pari_seadata` | `cypari2-seadata` | 2009-06-18 | no |
| `pari_nftables` | `cypari2-nftables` | 2008-09-29 | no |

Versions have the form `YYYYMMDD.revision`; they do not track cypari2's version.
The first four fields in `packages.toml` pin the upstream archive, release and
SHA-256 digest. The checked-in projects contain static package metadata for
local-path dependency resolution. Their large payloads are downloaded only by
the explicit preparation command and are not committed to Git.

```sh
python -m pip install -r data/build-requirements.txt
python tools/build_pari_data.py --package galdata --package seadata-small
python tools/build_pari_data.py  # all six packages
```

Use `--prepare-only` to hydrate the data projects before `uv sync`, `--archive-dir`
to reuse a download cache, and `--offline` to prohibit downloads. `--source-dir`
can point outside the checkout. An unprepared project or modified payload fails
the wheel/sdist build instead of silently producing an empty or incomplete wheel.

Each generated sdist is self-contained: rebuilding the wheel from it needs
only the normal setuptools build dependencies, with no PARI installation,
compiler or network access to the PARI servers. The builder uses the standard
PEP 517 `build` frontend; its default operation builds each wheel from its sdist.
The sdist contains `PROVENANCE.json` with upstream and per-file checksums; the
wheel metadata retains the upstream URL, digest and GPL license.
The data projects pin their wheel backend and use the upstream data date as
`SOURCE_DATE_EPOCH`, so the release wheels can be reproduced on another host.

Installed files live beneath a common implicit namespace directory,
`cypari2_data/pari`. No package owns a shared `__init__.py`. The full SEA wheel
ships only the additional files and depends on the small SEA wheel; the
builder verifies that the three excluded files are byte-for-byte identical.
This avoids overlapping wheel records and preserves the small data after the
full package is uninstalled. The deeply nested GALPOL database is preserved.

The `PARI data` workflow builds and validates these distributions independently
of native wheel jobs. It can also be called by the main distribution workflow.
Publishing requires a manual run selecting one package and the protected
`pypi` environment. Configure a PyPI Trusted Publisher for each `cypari2-*`
project with repository `sagemath/cypari2`, workflow `pari-data-publish.yml` and
environment `pypi`. Publish the two standard packages before publishing a
cypari2 release that requires them; publish small SEA before full SEA.
