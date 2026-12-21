# cypari2-seadata-small

PARI modular polynomial data (small version). This platform-independent wheel installs the PARI data files
under the shared `cypari2_data/pari/seadata` directory. It replaces Sage's
`pari_seadata_small` data payload and contains no native library.

The data copyright belongs to the PARI Group and is licensed under GPL-2.0-or-later.
The upstream package and its SHA-256 digest are:

- https://pari.math.u-bordeaux.fr/pub/pari/packages/seadata-small.tgz
- `bf5be913472b268df7f1242f94c68113fcacceb30c280507447ff2be62760a8f`

The distribution version identifies the upstream data date and the Python
packaging revision; it is independent of the cypari2 release version.

The source distribution includes the complete data and a per-file checksum
manifest, so building it needs no downloads from PARI's website. An unprepared
Git checkout is deliberately rejected; use `tools/build_pari_data.py` from the
cypari2 repository to create and validate the source distribution.
