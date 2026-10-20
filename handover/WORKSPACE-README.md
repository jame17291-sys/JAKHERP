# JAKH ERP local handover

Open this folder in Claude Code:

`/Users/jameelkhabaze/Documents/Codex/JAKH-ERP`

Read **CLAUDE.md** first. This is the consolidated working copy as of 20 October
2026. It contains the latest ERP working tree, published website source, native
framework, local tools, verification evidence and deployment notes.

| Folder | Purpose |
|---|---|
| `erp/` | Eight maintained custom addons, tests, locks, build scripts and original Git metadata |
| `website/` | Current published R6 English/Arabic website source |
| `gateway/` | Current Nginx configuration and safe candidate route generator |
| `framework/` | Readable generated canonical framework dependency; modify its builder in `erp/scripts/` |
| `operations/` | Reviewed release reference and a unique pending review patch |
| `docs/` | Current handover, development and cleanup information |
| `evidence/` | Selected verification receipts and latest login screenshot |
| `private-recovery/` | Private compressed local recovery material; excluded from normal source/search |

Hidden `.venv`, `.local-tools` and `.cache` directories contain local dependencies
and verified source archives. They are convenience tools, not public code or ERP
business databases. The Python base interpreter remains installed separately on
this laptop; see `docs/FRAMEWORK.md`.

The live app is [jakh.net/jakh](https://jakh.net/jakh), with sign-in at
[jakh.net/web/login](https://jakh.net/web/login). This cleanup did not change the
live app, website, business records, passwords or cloud resources.

**First development task:** reconcile the previously unmerged review fixes in
`operations/pending-review/README.md`. Important source was found in a separate
Git bundle and preserved. It must be reviewed before applying it to the newer
working tree.
