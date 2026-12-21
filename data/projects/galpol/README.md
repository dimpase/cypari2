# cypari2-galpol

PARI polynomials defining Galois extensions. This platform-independent wheel installs the PARI data files
under the shared `cypari2_data/pari/galpol` directory. It replaces Sage's
`pari_galpol` data payload and contains no native library.

The data copyright belongs to the PARI Group and is licensed under GPL-2.0-or-later.
The upstream package and its SHA-256 digest are:

- https://pari.math.u-bordeaux.fr/pub/pari/packages/galpol.tgz
- `562af28316ee335ee38c1172c2d5ecccb79f55c368fb9f2c6f40fc0f416bb01b`

The distribution version identifies the upstream data date and the Python
packaging revision; it is independent of the cypari2 release version.

The source distribution includes the complete data and a per-file checksum
manifest, so building it needs no downloads from PARI's website. An unprepared
Git checkout is deliberately rejected; use `tools/build_pari_data.py` from the
cypari2 repository to create and validate the source distribution.
