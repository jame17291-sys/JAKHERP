# Cross-device continuity audit — 13 November 2026

Begin with [START-HERE](../../START-HERE.md), not an old deployment command.

- GitHub API confirmed canonical repository private and unarchived.
- All 19 local branch tips match the corresponding GitHub refs; the remote has 21 branches.
- All 14 ERP worktrees are clean; their HEAD commits are included in maintained main.
- A fresh GitHub mirror downloaded all 462 then-current reachable commits and passed `git fsck --full`.
- Media pack covers all seven files formerly kept only in `laptop-media-not-in-git`;
  uploaded to a private Release and downloaded again with matching SHA-256.
- Both official rebuild archives (421,913,080-byte Odoo and 33,138,496-byte PostgreSQL)
  are now private GitHub Release assets; each was downloaded and checksum-verified.
- Latest four Data Centre browser captures and two historical notes are preserved here.
  `evidence-manifest.json` checks their bytes. Historical R19 commands/notes are reference only.
- Current source and live R25 are intentionally distinguished. Pending combined release,
  insufficient host capacity and private backup upload remain explicit in START-HERE.
- The recovery helper passed authenticated roundtrip, overwrite-preservation and tamper
  rejection checks. It does not automatically extract or restore a database.

`media-receipt.json` and `vendor-receipt.json` identify private GitHub asset locations and
readback hashes. These assets are not fetched by a normal clone. Source publication does
not back up GitHub account recovery methods, cloud identities, server secrets or live data.
Private backup ciphertext and key remain outside Git; owner is handling upload separately.

After publication, a second clean checkout was cloned directly from GitHub at
`23dcbdd0d007e5da2506253e86d83c59dd07903b`. All 1,733 tracked files passed
the publication guard; Git integrity, archived-evidence hashes and both recovery
helper tests passed. This fresh-source check is independent of the old workspace
layout; it does not claim a new hosted build or current live-data restore.
