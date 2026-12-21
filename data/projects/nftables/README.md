# cypari2-nftables

PARI historical number field tables. This platform-independent wheel installs the PARI data files
under the shared `cypari2_data/pari/nftables` directory. It replaces Sage's
`pari_nftables` data payload and contains no native library.

The data copyright belongs to the PARI Group and is licensed under GPL-2.0-or-later.
The upstream package and its SHA-256 digest are:

- https://pari.math.u-bordeaux.fr/pub/pari/packages/nftables.tgz
- `8dd3393ce6b3cfcf599f094f7b22bdffe17c3ba25deb912513d54676bd7cfe92`

The distribution version identifies the upstream data date and the Python
packaging revision; it is independent of the cypari2 release version.

The source distribution includes the complete data and a per-file checksum
manifest, so building it needs no downloads from PARI's website. An unprepared
Git checkout is deliberately rejected; use `tools/build_pari_data.py` from the
cypari2 repository to create and validate the source distribution.
