# R17 candidate build — 5 November 2026

The ERP feature source is pinned to `10fc3c2e4e2044653e1d5a3353b2f6062378c276`.
This includes the locally verified project overview, WIP drafts, PDF evidence,
and 42-article documentation. The earlier r16c export predates these features.

`build_demo_candidate.py` builds and exports only. It contains no SSH, gcloud,
VM mutation, reset or cutover operation. Direct agent SSH was refused by the
role's automatic approval review; the owner runs the Cloud Shell procedure.
Do not route that remote shell action through the browser terminal.

## Owner procedure in Cloud Shell

Keep the r16c archive and the VM's verified parent backup/rollback image. The
command below reclaims **unused Cloud Shell builder cache**, leaving images,
containers, volumes and exported archives intact. It then checks build/export
storage and refuses to overwrite an existing R17 tag. Use Cloud Shell, not the
live VM terminal. No hosted service changes in this step.

```sh
(
  set -euo pipefail
  cd "$HOME/jakh-publish-dcwaWA/source"
  git fetch origin main
  JAKH_BUILD_HELPER=$(mktemp)
  git show FETCH_HEAD:deploy/release/build_demo_candidate.py > "$JAKH_BUILD_HELPER"
  printf '%s  %s\n' 'c66200d225feab67045087c9883e9db7448694980159080692b676352f10af61' "$JAKH_BUILD_HELPER" | sha256sum --check -
  docker builder prune --all --force
  python3 -B "$JAKH_BUILD_HELPER" --checkout "$PWD" --work-parent "$HOME"
)
```

The source checkout's current detached HEAD or untracked files do not enter the
image: the helper extracts a fresh Git archive of the exact feature commit into
a new private work directory. Source links, traversal paths and existing tags
are rejected. The image is built for linux/amd64, labelled with its source commit,
and inspected to capture its immutable identity before testing/export.

The final container gates run as UID/GID 101 with no network: pip check,
byte-manifest integrity, 160 retained modules, the four updated addon versions,
engine/API import and pinned pypdf import. Only a passing image is exported.
Failed exports remain `.partial`; successful gzip validation publishes the final
archive without overwriting a destination and records SHA-256, bytes, image ID,
source and versions in `candidate.json` alongside it.

On success, retain the whole new work directory and return the final JSON receipt.
Do not transfer/cut over automatically: the next step needs observed VM headroom,
isolated candidate/data/PDF/RTL/browser/owner-access acceptance and a reviewed
nightly-reset baseline. The historical R15 cutover controller remains unsuitable.

## Verification and limits

Eight build/export tests cover unsafe archive members, existing tags, insufficient
storage, dependency failure, unsuccessful Docker export, no-clobber gzip export,
and a failed candidate gate that cannot reach export. The full portable suite
passes 577 tests with verified native source and real RTL compiler. The helper's
actual manifest/version/API/PDF check also passes against the local clean runtime.
Docker is not installed on the laptop: this helper has not yet completed an actual
R17 Docker build/export. The prior r16c operator result remains separate evidence.
No business addon code or local demo data changed in this build-tool checkpoint.
