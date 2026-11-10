# Bounded source and transfer cleanup — 10 November 2026

Owner authorized removal of unused material and possible source cleanup. Preserve
running services, business data, credentials, native dependency closure and a
verified recovery path. This is not a public R19 cutover.

Completed locally: removed 48 untracked generated cache directories/metadata
files, totaling 7,875,945 bytes. No tracked source was deleted. Added Docker-context
exclusions for macOS metadata, Python optimized bytecode and pytest/mypy/ruff
caches. Build dependencies in website/node_modules and active/unknown generated
website output were retained, rather than assuming that generated means unused.
The clean-runtime policy already excludes 546 unused native implementations;
no additional installed dependency was removed without dependency evidence.

Prepared `deploy/release/cleanup_interrupted_r19_transfer.py` for owner-run VM
cleanup. It addresses ONLY the exact incomplete upload at
`demo-20261105-r19/candidate.tar.gz`. Before deletion it verifies the retained
complete archive against accepted SHA-256, compares every partial byte to that
archive's prefix, rejects links or changed files, and refuses any container mount
covering the partial path, including stopped rollback containers. An unrelated
file, a full archive or checksum mismatch is retained. Default is report-only;
`--apply` deletes only the proven partial file. No release directory, image,
container, log, database, attachment or backup is removed. The owner subsequently ran the pinned helper successfully: 177,209,344 bytes
(169 MiB) removed. The complete archive checksum and partial-prefix comparison
passed; the complete archive was retained and services were unchanged. See
`hosted-cleanup-receipt.json`. Current free disk space was not remeasured.

Validation: three cleanup guard tests and three existing clean-runtime tests pass
under the project's Python environment. Initial local attempts exposed the Mac
symlinked temporary-directory fixture and system Python lacking lxml; corrected
the fixture to a canonical path and used the declared project environment.
No new image build or hosted cleanup is claimed by those tests.

Latest owner disk report: 3.5 GB free; Docker builder prune reclaimed zero bytes.
Do not attribute the increase from the earlier report to builder pruning. Release
folders and logs need dependency/reference and recovery review before broader
removal. Preserve immutable deployed-image acceptance for R19; the ignore-file
change affects future builds only, not the image already tested on the VM.
