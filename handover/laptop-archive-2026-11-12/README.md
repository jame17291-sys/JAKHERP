# Laptop archive, 12 November 2026

The owner asked that nothing about JAKH ERP depend on this laptop. On 12 November 2026 the laptop
was compared with GitHub (`jame17291-sys/JAKHERP`, private, the canonical repository since
10 November). The results:

- **Branches:** all 20 local branches, `main` and every feature branch, were already on GitHub
  with no unpushed commits. Every worktree was clean.
- **This folder:** holds the work products and notes that existed only on the laptop.
- **Everything else:** listed below, with what to do about it.

## What is in this folder

| Folder | Contents | Source on the laptop |
|---|---|---|
| `codex-outputs/` | 182 deliverables from Codex sessions: browser-review screenshots (EN/AR/mobile), review pages, verification and receipt JSON, Cloud Shell scripts for R17–R26, readiness notes. Only files not already in git were copied. | `Documents/Codex/2026-11-03/reg/outputs` |
| `codex-scripts/` | 83 helper scripts Codex wrote for audits, demo-sample updates, documentation previews and GitHub checks. These are reference only; they use that session's paths. A hard-coded local test password in `preview_setup.py` was removed; set `JAKH_PREVIEW_PASSWORD` instead. | `Documents/Codex/2026-11-03/reg/work` |
| `claude-designs/` | The designs and independent critiques behind the consultant/owner portals, meeting recording and AI review (30–31 October). They were recovered from Claude's workflow logs; the temporary scratch copies were already gone. The plant design and critique are in `../recovered-design-2026-11-03/`. | Claude Code workflow journal |
| `claude-memory/` | Claude Code's standing notes for this project: UAE-only calendar, release-command handoff, test-secret rule, worktree locations, browser-pane quirk. | `~/.claude/projects/.../memory` |
| `workspace-root/` | The laptop workspace's own `CLAUDE.md`, `AGENTS.md`, `README.md` and start prompt, as they were on 12 November. The older copies are `../WORKSPACE-*.md`. | `Documents/Codex/JAKH-ERP/` |
| `laptop-evidence/` | Evidence files from 17–20 October not already in git: website R6 acceptance, access-preset and connected-demo verification, cleanup receipts. | `Documents/Codex/JAKH-ERP/evidence` |

`codex-outputs/excluded-files.json` lists two kinds of file, each with its size and SHA-256:

- **Source snapshots not copied:** a clean-code zip, a release tarball and two git bundles. Their
  contents are already on GitHub.
- **Media kept out of git:** three walkthrough videos, two zip packs, an example CVR workbook and
  the video captions, about 36 MB. `scripts/verify_publish_tree.py` accepts only reviewed file
  types. On the old laptop they are in `JAKH-ERP/laptop-media-not-in-git/`. Keep them in cloud
  storage if they are needed.

## What is deliberately not in GitHub

| Item | Why | What to do |
|---|---|---|
| `private-recovery/` (old databases, attachments, credentials) | Never in Git, by standing rule | Keep an encrypted private backup the owner controls; restore only for an explicit recovery |
| Business data on the servers (databases, filestores, secrets) | Lives on the VM and in the offsite backups | Follow `deploy/RELOCATION.md` and the offsite/recovery runbooks |
| Local synthetic databases (`erp/work/*`, Codex `work/*-preview-*` copies) | Test copies, rebuilt on demand | Recreate with `scripts/native_staging.py` |
| `.venv`, `engine-source/`, `framework/`, `.local-tools/` | Regenerated from pinned, checksummed sources | Follow `CLAUDE.md` "Setting up a new device" and `.github/workflows/quality.yml` |
| `~/JAKH`: an old clone of the separate **public** `jame17291-sys/jakh.net` repository | 49 uncommitted changes from August to September (admin panel, worker, API). The website now lives in this repository's `website/`. The clone also holds an `api/.env` secrets file. | Saved privately on 12 November as branch `archive/jakh-net-2026-09` of this repository (202 source files on top of the clone's last commit). Excluded: both `.env` files, `node_modules` and build output. A literal admin password in `backups/v2_temp/site/reset.ts` was replaced by an environment variable; change that password if it is still in use. Nothing was pushed to the public repository |

## Resume on another device or with another AI tool

```sh
git clone https://github.com/jame17291-sys/JAKHERP.git
cd JAKHERP
git switch main
```

Then read, in order:

1. `CLAUDE.md` and `AGENTS.md`. They work for any assistant; the dated sections at the top are the
   latest state.
2. `deploy/CURRENT-RELEASE.md`.
3. The newest dated folder in `handover/`.

Open work is on branches:

- **`plant-reports`:** the plant, mobilisation and reports plan, S01–S17. Its status is in
  `handover/continuity-2026-11-03/` and `handover/continuation-2026-11-03/`.
- **Everything else:** merged into `main`.

Before any change, follow `CLAUDE.md`:

- Pull first.
- Check that the repository is still private.
- Run the publish check.
- Commit as `jame17291-sys`, and push.
