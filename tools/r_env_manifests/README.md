# r_env_manifests

Resolved manifests for `../r_env_provision.py`: one file per CRAN snapshot date, listing packages pinned to the
versions CRAN served on that date (the vintage rule of `package_preflight.py`: the snapshot date is the date a chain's
requirements are pinned to). The one shipped here is an example that
exercises every source class; copy it, edit the package list to the chain's requirements, and run `resolve --write`
with the chain's date. Provenance: the rows of `cran-2023-02-22.tsv` are public CRAN packages at the versions the
Posit snapshot of 2023-02-22 serves (the archived package at the version of its CRAN Archive tarball) and packages
that ship with R; the file holds package names, versions, their roles and a date -- no data, file content or
identifier of any replication package.

| manifest | packages | notes |
|---|---|---|
| `cran-2023-02-22.tsv` | example: 5 snapshot + 1 archive (archived from CRAN before the date; installed from its Archive tarball) + 3 base | three compiled; one row pins a build dependency (`RcppArmadillo`) to the vintage because the snapshot-date source of a package that links to it does not build against a current release. The per-row `note` column names each package's role. |

Provision a chain's library from a manifest (the snapshot date is the manifest's date):

```
python3 tools/r_env_provision.py install --manifest tools/r_env_manifests/cran-2023-02-22.tsv \
    --snapshot 2023-02-22 --lib <vintage lib dir> --libs-extra <host library>[:<host library>] --report install.json
python3 tools/r_env_provision.py check   --manifest tools/r_env_manifests/cran-2023-02-22.tsv \
    --lib <vintage lib dir> --libs-extra <host library>
```

then run the chain with `R_LIBS_USER=<vintage lib dir>:<host library>` exported (an exported variable survives
`Rscript --vanilla`; a `~/.Renviron` entry does not).

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
