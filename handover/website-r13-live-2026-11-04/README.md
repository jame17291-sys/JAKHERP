# Website R13 live — 4 November 2026

The owner published `jakh-website-20261104-r13` through the guarded controller at
**13:16 UAE time** (09:16 UTC), source `41e96a2`. The image is recorded in
`verification.json`. Server rehearsal and cutover each checked 58 pages with no
failures; retained R12 assets and new JS/CSS served successfully, and the ERP
login check returned its expected redirect. The previous website Compose/image
and route-map rollback remain in the R13 release folder.

Independent public browser checks confirmed the redesigned homepage, USD 10 per
user/month in English and Arabic, 25 users = USD 250/month, the customer portal
Sign in and footer OPS/DEMO destinations. No genuine enquiry was submitted.
The web-search fetch returned stale crawled content, so it was not used as proof
of the live page; the actual browser pricing and homepage displayed R13.

**The ERP demo has not been upgraded.** Its prior image/data are not certified as
the latest source merely because its sign-in still answers. Next run the prepared
read-only `observed_demo_inventory.py` on the target VM and assess its installed
modules, active data volume, demo scenario and free space. Only 4.4 GB was free at
the preceding website facts observation; assess capacity before an ERP image
build, restored-data rehearsal or fresh matched database/filestore backup.

The agent's direct SSH path was rejected by automatic approval review (citizen
role); the owner is running the supplied commands in their own Cloud Shell.
Keep that operator handoff, do not route the rejected remote shell through the
browser terminal, and never paste credentials/passphrases into chat or source.

See `deploy/release/README-20261104.md` for guards and the remaining ERP sequence.
Do not rerun the website cutover or an old R15 ERP cutover to advance this task.
