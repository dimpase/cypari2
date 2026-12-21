# cypari2-galdata

PARI Galois data for degrees 8 through 11. This platform-independent wheel installs the PARI data files
under the shared `cypari2_data/pari/galdata` directory. It replaces Sage's
`pari_galdata` data payload and contains no native library.

The data copyright belongs to the PARI Group and is licensed under GPL-2.0-or-later.
The upstream package and its SHA-256 digest are:

- https://pari.math.u-bordeaux.fr/pub/pari/packages/galdata.tgz
- `b7c1650099b24a20bdade47a85a928351c586287f0d4c73933313873e63290dd`

The distribution version identifies the upstream data date and the Python
packaging revision; it is independent of the cypari2 release version.

The source distribution includes the complete data and a per-file checksum
manifest, so building it needs no downloads from PARI's website. An unprepared
Git checkout is deliberately rejected; use `tools/build_pari_data.py` from the
cypari2 repository to create and validate the source distribution.
