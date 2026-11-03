# Native framework and local tooling

Current source assembly (3 November 2026): use the [clean runtime guide](../../docs/CLEAN-RUNTIME.md)
and `scripts/build_clean_runtime.py`. It assembles all thirteen maintained addons
with the supported native dependency closure. The following retained R3/tooling
notes describe the earlier laptop checkpoint; their eight-addon counts and
generated-folder paths are historical provenance, not the current runtime authority.

The maintained application is `erp/`, including its eight custom addons. The
framework changes are maintained in `erp/scripts/build_framework_fork.py` and
the dependency selection in `erp/scripts/build_lean_runtime.py` plus
`erp/deploy/runtime-modules.json`. Change those inputs and rebuild; do not make
unrecorded edits in a generated framework copy.

## What was retained

- `framework/` is a readable, generated native framework snapshot from the
  17 October canonical R3 build. Its 10,393 files were compared byte for byte
  with the copy used by the 19 October F21 checks. It contains the canonical
  `jakh_erp` package and the small `odoo` compatibility entry point. It does not
  contain the current custom addons and is not a complete deployed application.
- `.local-tools/native-source/` is the matching raw upstream lean vendor tree.
  It retains the original package layout so tests can exercise the actual
  upstream compiler. It is generated dependency material, not application source.
- `.cache/vendor/odoo_20.0.20261012.official.tar.gz` is the complete official
  Community source archive: 421,913,080 bytes, SHA-256
  `53b2b33a58b9e0f743d2076b01b5a955a867c044de232aed109d838e45018961`.
- `.cache/vendor/postgresql-16.15.tar.gz` is PostgreSQL source: 33,138,496 bytes,
  SHA-256 `4f200ca23dfb120ff9838f13ce06014aad1d3c432d16ee9f93ab2000c0eeef7b`.
- `.local-tools/postgresql/` contains the existing macOS PostgreSQL 16.15 tools.
  It contains no database cluster. These binaries are specific to this laptop;
  other platforms should install their own PostgreSQL 16 tools. They still name
  their library at the old build folder, so set
  `DYLD_LIBRARY_PATH="$PWD/.local-tools/postgresql/lib"` (from the root folder)
  for `scripts/native_staging.py`; without it `initdb` aborts (checked 23 October 2026).
- `.venv/` was created at this folder's new location with Python 3.12.14. Only
  dependency packages were copied from the existing working environment for
  offline use; old executable scripts were not copied. Its new Python and pip
  launchers belong to this location. The package inventory is in
  `evidence/framework/python-packages.json`.

The Python environment still depends on the installed base interpreter at
`/Users/jameelkhabaze/.cache/codex-runtimes/codex-primary-runtime/dependencies/python`.
Keep that runtime installed on this laptop. A virtual environment is not a
portable interpreter distribution. Node is currently `/usr/local/bin/node`.
Python 3.12 or later and a current Node installation are needed to reproduce the
framework checks; the macOS system Python 3.9 is insufficient.

The original licenses, notices, XML IDs, model/table names and compatibility
interfaces are retained. The compatibility package is intentional dependency
code. Do not remove it as unused branding.

## Verification

From the consolidated root, run the framework tests without a database:

```sh
cd /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp
JAKH_NATIVE_SOURCE="../.local-tools/native-source" \
  ../.venv/bin/python -B -m unittest discover -s tests -p test_framework_fork.py -v
```

This includes the real native JavaScript compiler and a Node bootstrap check.
The relocated run is recorded in `evidence/framework/framework-tests.log`.
`evidence/framework/verification.json` records the verification result. These
checks do not initialize or access an ERP database.

`evidence/framework/vendor-inventory.json` records every retained canonical
framework file's size and hash. The historical R3 runtime manifest also lists
old custom addons that are deliberately not copied into `framework/`. Those
historical manifests are provenance, not a manifest for the current `erp/`
checkout. The source archives are recorded in `source-archives.json` in the
same evidence folder.

## Rebuild the framework from maintained source

Use new, absent output directories. The builders reject an existing output;
they do not overwrite retained code or data. The following commands run from
the consolidated root and require space for the full upstream extraction:

```sh
mkdir -p work
.venv/bin/python -B erp/scripts/prepare_source.py \
  --archive .cache/vendor/odoo_20.0.20261012.official.tar.gz \
  --destination work/upstream-source
.venv/bin/python -B erp/scripts/build_lean_runtime.py \
  --source work/upstream-source/odoo-20.0.post20261012 \
  --addons erp/addons \
  --profile erp/deploy/runtime-modules.json \
  --destination work/native-runtime
.venv/bin/python -B erp/scripts/build_framework_fork.py \
  --runtime work/native-runtime \
  --destination work/canonical-runtime
```

This produces a new framework and the current custom addon payload, with hashes
and a fork receipt. It is build evidence; it does not deploy or migrate anything.
The production deployment uses a guarded launcher and private configuration,
described in the main handover. Do not point this scratch output at the live
database or start the historical Compose application against existing volumes.

## Recreate Python dependencies when needed

On another machine, install Python 3.12 and create a fresh `.venv` with that
interpreter. On this laptop the installed base executable is:

```text
/Users/jameelkhabaze/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12
```

With a new virtual environment, install the requirements from the verified
upstream source and JAKH's additional package lock:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r .local-tools/native-source/requirements.txt
.venv/bin/python -m pip install --no-deps --require-hashes \
  -r erp/deploy/requirements-jakh.lock.txt
```

The upstream requirements use platform-specific version constraints; the
additional JAKH lock has package hashes. A fresh installation normally requires
network access. The retained `.venv` supplies the already installed packages for
immediate offline work on this laptop. See `erp/README.md` and the native CI job
for the separate database, Arabic RTL and full application regression workflow.

Old generated runtimes, private rehearsal databases, filestores and one-off
transport scripts are not needed to maintain this source. Any recovery archive
retained by the cleanup is private historical material, not an alternative
working source tree.
