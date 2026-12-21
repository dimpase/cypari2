# cypari2-elldata

PARI elliptic curve tables. This platform-independent wheel installs the PARI data files
under the shared `cypari2_data/pari/elldata` directory. It replaces Sage's
`pari_elldata` data payload and contains no native library.

The data copyright belongs to the PARI Group and is licensed under GPL-2.0-or-later.
The upstream package and its SHA-256 digest are:

- https://pari.math.u-bordeaux.fr/pub/pari/packages/elldata.tgz
- `dd551e64932d4ab27b3f2b2d1da871c2353672fc1a74705c52e3c0de84bd0cf6`

The distribution version identifies the upstream data date and the Python
packaging revision; it is independent of the cypari2 release version.

The source distribution includes the complete data and a per-file checksum
manifest, so building it needs no downloads from PARI's website. An unprepared
Git checkout is deliberately rejected; use `tools/build_pari_data.py` from the
cypari2 repository to create and validate the source distribution.
