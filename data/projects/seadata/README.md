# cypari2-seadata

Additional PARI modular polynomial data for the full SEA tables. This platform-independent wheel installs the PARI data files
under the shared `cypari2_data/pari/seadata` directory. It replaces Sage's
`pari_seadata` data payload and contains no native library.

The data copyright belongs to the PARI Group and is licensed under GPL-2.0-or-later.
The upstream package and its SHA-256 digest are:

- https://pari.math.u-bordeaux.fr/pub/pari/packages/seadata.tgz
- `c9282a525ea3f92c1f9c6c69e37ac5a87b48fb9ccd943cfd7c881a3851195833`

The distribution version identifies the upstream data date and the Python
packaging revision; it is independent of the cypari2 release version.

This package contains only files additional to `cypari2-seadata-small`, which is
an explicit dependency. No installed file is shared between the two wheels,
so uninstalling or upgrading one distribution cannot remove the other's data.
The shared files are checked byte-for-byte against `seadata-small.tgz`
(SHA-256 `bf5be913472b268df7f1242f94c68113fcacceb30c280507447ff2be62760a8f`).

The source distribution includes the complete data and a per-file checksum
manifest, so building it needs no downloads from PARI's website. An unprepared
Git checkout is deliberately rejected; use `tools/build_pari_data.py` from the
cypari2 repository to create and validate the source distribution.
