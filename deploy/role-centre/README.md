# Rebuild the 10 December role-centre image from source

For historical verification only. This recipe uses the original Python lock from commit
`62f4d09d`, including superseded dependencies. Use the maintained Dockerfile and current
lock for new builds.

This local, release-specific build targets the observed role-centre image. It deliberately keeps
`jakh_ai` at 20.0.1.4.2. It does not change the maintained addons, upgrade a database, ship
training media or execute any recovered controller. Use the normal product Dockerfile for other releases.

## Local build

Use a full-history checkout and CPython 3.12. Run on a Linux Docker host with Buildx,
enough storage for source extraction, Docker build cache, archive and proof, and appropriate
native builders or emulation. The second command uses local Docker permissions. Do not point
the Docker client at the demo server. Choose private new directories on dedicated local disk.
The build must reach the pinned official nightly, PyPI and signed Debian repositories.

```sh
umask 077
python3.12 -B deploy/role-centre/test_build.py
python3.12 -B deploy/role-centre/prepare.py --context ../role-source
python3.12 -B deploy/role-centre/finish.py --context ../role-source --arch amd64 --output ../role-amd64
python3.12 -B deploy/role-centre/finish.py --context ../role-source --arch arm64 --output ../role-arm64
```

Each finish command runs one platform build and uses the repository's flatten tool to remove
any empty WORKDIR layer. It saves an uncompressed single-tag Docker archive and a proof in the
new directory. BuildKit's intermediate image and local test image have fresh, distinct tags.
Treat an archive without a successful proof as unaccepted. There is no registry push.
For a single platform, prepare also accepts `--arch amd64` or `--arch arm64`.
For pre-downloaded Debian files, add `--cache DIRECTORY --offline` to prepare.
The offline flag concerns package staging only. It does not disable any signature or expiry check.

Use the image field from proof.json for the following local checks. An optional owner-supplied
reference enables the full cross-host difference report. Exit code 2 means the comparison
found differences that require review. The same-host flatten proof always requires zero differences.

```sh
python3.12 -B deploy/role-centre/verify.py --image "$IMAGE_ID"
python3.12 -B deploy/role-centre/verify.py --image "$IMAGE_ID" --live "$REFERENCE_GZIP" --differences ../differences.jsonl
sudo python3 -B deploy/release/check_r19_evented_runtime.py --image "$IMAGE_ID"
```

The original image declares UID 101 and a historical entrypoint requiring root for initial setup.
The public demo uses separate guarded host controls. The worker test uses an explicit Python
entrypoint, an empty test directory, a nonexistent database socket and no network.
Do not use the old retained launcher, imitate a deployment marker, run initialization on
restored data, or use these images for a rollout. These images retain old dependencies by design.

## Source and verification boundaries

* `prepare.py` selects each addon source once from the pinned main tree and the exact
  older inputs. Six historical tests are preserved from a side branch. Their original paths,
  commit IDs and hashes appear in `addon-sources.json`. No side branch fetch is required.
* `assemble.py` runs the existing verified clean builder, including the Python namespace
  transform. Only the original build records come from the evidence folder. Every selected byte,
  the full file set, 166 modules and 13 custom versions must agree with the role-centre receipt.
  The old receipt describes the original lineage, never the date or ID of a new build.
* The separately locked tools, R44–R46 migration inputs and retained controls are constructed
  from Git. Older Python token spacing is reproduced with exact input, output and AST checks.
  Read [the recovery record](../../handover/clean-image-2026-12-16/README.md) for the 38 files.
* The multi-architecture Python digest and the official Odoo archive checksum are unchanged.
  The 17-wheel lock retains every original hash and adds two Linux Arm wheels. Apt stages 22
  signed-index, hash-locked binary packages per architecture, plus matching libpq headers
  for compilation. Other dependencies still resolve online. Exact installed-version assertions
  deliberately stop a future build if a resolver changes the result. Arm omits two Intel-specific
  dependency paths. No cross-architecture binary identity is expected.
* `live-reference.json` stores only digests, counts and the original image identity.
  The entire /opt tree is checked, including types, link targets, owners, permissions and attributes.
  The two local native extensions have an extra amd64 section check. Debug sections, linker build IDs
  and uninitialized storage are outside that check and remain included in whole-file comparisons.
* Host reset and cleanup tools are outside the image build context. The separate
  [reset maintenance change](../../handover/clean-image-2026-12-16/README.md#host-reset-maintenance)
  needs its own installation decision. Keep the image archive private.

## Run the corrected native tests without changing the image

The verified role-centre image includes the original tests. Two of those expectations
predate the shipped navigation and PDF fallback. PDF text extraction also adds layout
whitespace. Use the following command on a private development machine with a verified
runtime copy and a fresh output directory outside the checkout.

```sh
python3.12 -B deploy/role-centre/stage_native_tests.py --runtime "$RUNTIME_COPY" --output "$TEST_DIR"
```

The command checks the historical manifest and both input and output file hashes.
It writes two test modules only. Keep them outside the Docker build context. Mount
each file read-only at the same relative path under the synthetic runner's runtime
copy, with the image's own `/opt/jakh-runtime` left intact. Never copy these files
back into the verified tree or update its manifest. The two paths are
`addons/jakh_branding/tests/test_branding.py` and
`addons/jakh_operations/tests/test_pdf_renderer.py`.

Use only a marked, stopped synthetic fixture with all 166 modules, the reviewed PDF
sandbox and the packaged helpers on the test import path. For a focused native run,
pass these three comma-separated tags as one `--test-tags` value to the offline test
runner. Require exactly three starts, zero skips, zero failures and zero errors.

```text
jakh:BrandingModelTests.test_unified_modules_retain_quality_finance_and_one_dashboard,jakh:TestJakhOfflinePdf.test_every_pdf_prints_through_the_sandboxed_browser_when_wkhtmltopdf_is_missing,jakh:TestJakhOfflinePdf.test_native_qweb_report_keeps_source_access_and_prints_actual_pdf
```

The first two use the maintained menu and engine checks. The engine case replaces
`test_only_jakh_reports_select_fallback_and_invoice_engine_is_unchanged`. It checks
invoices, quotations, controlled reports, the installed native engine, missing backends
and refusal of an unsafe report path. The third checks the exact project words after
collapsing whitespace on page one. It still requires a real PDF and denial for the
technical user. All other historical test methods remain unchanged.
