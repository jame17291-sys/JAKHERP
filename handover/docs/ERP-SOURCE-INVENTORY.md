# ERP source consolidation: 20 October 2026

## Maintained source

`../erp/` comes from the latest `cha/work/JAKHERP` working tree, including its
uncommitted and untracked additions. The previous GitHub baseline is commit
`437b1ea1bf05251b60baaea2123658681d2c4c5b`. A baseline checkout by itself lacks
the later Designer, connected workflow, financial-control, designation-access
and login work. The remote URL is `https://github.com/jame17291-sys/JAKHERP.git`.

The secondary `jak/work/JAKHERP` copy had no unique source paths outside its
ignored `work/` directory. Its branding and framework-builder additions were
already present in the latest tree; the other differences were older versions.
The original `bui/outputs/jakh-github-handover` also had no source paths missing
from the latest tree, but it retained the full two-commit Git history. The latest
checkout was shallow. Preserve that fuller history in the root handover's
provenance/recovery material.

A later inventory found the separate `JAKHERP-review-fixes.bundle` commit
`4bb0fe6`, which is not fully included in the maintained working tree. Its exact
patch and comparison are retained in `../operations/pending-review/`. That
review branch contains important workflow/evidence/dashboard corrections and
must be reconciled deliberately; it was not treated as disposable old code.

The access-presets canonical overlay contained 39 addon files: 32 matched the
maintained files byte for byte, and seven differed only by the documented
`odoo` to `jakh_erp` import transformation. The current login template,
stylesheet, Arabic catalog and WebP hashes match the recorded live release;
see `../erp/deploy/CURRENT-RELEASE.md` for their hashes and hosting facts.

## Framework provenance

The local proof `canonical-framework-proof.json` recorded an exact vendor copy
from `jak/work/backend-fork/jakh-runtime-r3/vendor`, checked against the hosted
parent framework. It verified 10,393 vendor rows with inventory SHA-256
`0aa19015815c435d119e8625da31139850396051312d72f4d33b45110d001983`.
Other folders named “final” or “maintained-v2” carried different manifests;
their names alone do not establish current production authority.

The custom source and pinned rebuild inputs are distinct from production state.
No database, filestore, SSH key, SMTP credential or private serving configuration
belongs in the application checkout. Earlier synthetic databases are recovery
material, not current source. Native dependencies must be acquired from the
declared lock and rebuilt for the destination environment.

## Dead-code check

The superseded `login-project-command-centre.png` (2,976,443 bytes) was removed
from the consolidated source. It had no active source reference; the current
stylesheet uses `login-project-command-centre.webp`.

Every maintained JavaScript, XML and SCSS asset/view had a manifest or
cross-source reference. No model, approval, accounting, dependency or framework
compatibility code was removed on the basis of static appearance. The framework
registers models, views, routes and assets dynamically. Generated caches and
rehearsal/build trees are omitted from the maintained checkout.

## Verification after consolidation

- Python 3.12.14: **240 tests passed, zero skips**, using the exact pinned native
  source and reviewed RTL compiler already available on the laptop.
- All nine frontend regression suites passed. The three suites with optional
  native-source branches were rerun with the pinned source, exercising native
  import/editor behavior and English/Arabic permission and camera-denial flows.
- The portable checks include native asset compilation and RTL conversion. They
  did not connect to a business database, seed records, deploy a release or
  establish new native database/production acceptance.

A final repeat used only the relocated `.venv/`, `.local-tools/native-source/`
and offline-installed `.local-tools/rtlcss/` under the consolidated folder.
The same 240 Python tests passed with zero skips, and all nine frontend suites
passed including their native branches. The old working trees are not needed
for these checks. Commands are in `DEVELOPMENT.md`; logs are in `../evidence/erp/`.
The virtual environment still depends on the installed Python base interpreter
described in `FRAMEWORK.md`; recreate it for a different machine.
