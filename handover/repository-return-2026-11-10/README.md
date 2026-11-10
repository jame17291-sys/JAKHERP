# Return ERP source to the private owner repository — 10 November 2026

Owner selected a private ERP repository under `jame17291-sys`, after explicitly
rejecting publication into the existing public website repository. Destination:
`https://github.com/jame17291-sys/JAKHERP`, verified private with existing admin/
push access. It was archived, with main at
`793156871ac953006d28ef6e2f5ae0e6a3cc71ae`; this is an ancestor of maintained main.
All eight destination branches can advance to their published source counterparts
without rewriting history. The maintained source publishes 20 branches and no tags.
Only those published refs are migrated; unrelated local drafts are excluded.

Source fallback: `https://github.com/JameelKhab/JAKH`. It remains recoverable.
GitHub run 42781564700 failed a stale version assertion, fixed in d473d2e.
Run 42786494709 then refused all six jobs for account payment/spending restrictions;
the exact 2,000-minute allowance was not verified. Git source pushes still work.

Execution: unarchive the existing private repository, suspend Actions during bulk
historical ref synchronization to avoid running old workflows on every restored
branch, non-force atomic push all published refs, verify exact remote SHAs/privacy,
restore original Actions policy, then run one current-source quality workflow.
Keep the former repository as a named fallback remote. No tokens, passwords, cloud
secrets, database dumps or filestores belong in this repository. Git refs do not
transfer GitHub issues/PRs, Actions secrets, repository settings or run history;
old run links remain authoritative for their original receipts.

Migration of all 20 published branches is verified in `migration-receipt.json`.
All existing destination branches advanced without rewriting history. Original
commit IDs remain intact. CI acceptance is recorded separately from source copy.
The original Actions policy is restored; all six jobs actually started in
[current-source run 42787699387](https://github.com/jame17291-sys/JAKHERP/actions/runs/42787699387).
Their final results remain pending. Local `origin` points to this private
repository; `previous-origin` retains the old repository.
The running public R19 VM job is independent and is not restarted by this change.
After successful migration, an owner can update the existing Cloud Shell checkout
without deleting/recloning it or disturbing a running release:

```bash
git -C "$HOME/jakh-publish-dcwaWA/source" remote set-url origin https://github.com/jame17291-sys/JAKHERP.git
git -C "$HOME/jakh-publish-dcwaWA/source" fetch origin main
```

If the private repository asks for authentication, use the approved GitHub login
flow. Never place credentials in URLs or paste them into chat. Existing pinned
release commit IDs remain unchanged and fetchable. No VM command is required for
the already running publication job.
