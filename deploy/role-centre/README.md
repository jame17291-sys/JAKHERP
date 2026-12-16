# Rebuild the 10 December role-centre image from source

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
* Files under `deploy/release` and `deploy/cleanup` are unchanged. The archive remains private.
  Follow all repository release, review and capacity rules before planning a separate rehearsal.
