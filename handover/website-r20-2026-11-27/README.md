# Website R20 — review fixes on the live document-management build (27 November 2026)

**Prepared and tested, NOT live.** Branch `work/website-r20-review-2026-11-27`, release `jakh-website-20261127-r20`,
folder `website-20261127-r20`, manifest `deploy/release/website-r20.json` (72 pages, 152 redirects). Website only.

## Owner requests (27 November 2026)
"review the entire website, do we agree, any suggestions to change?", "Yes, prepare R20", then on the homepage
tiles "give me your honest feedback" and "yes, add it to R20".

## Live site changed outside the release tooling
At about 17:10 UTC jakh.net started serving a build behind Cloudflare (main JS `index-BzuKmr2p.js`, vendor
`vendor-vf9zdaai.js`, CSS `index-CkP2PsRe.css`, CSP allowing Cloudflare Insights). Its source was uncommitted edits in
`JAKH-ERP/wt-web-r17` (no Claude session; probably Codex) adding a Document Management & Control section. They were
copied unchanged into commit `80a010d8`, which rebuilds `index-BzuKmr2p.js` byte for byte. How it was deployed is not
recorded. R20 therefore accepts as parent either the recorded R19 image `ef43b879` or any image whose pages load
exactly those three files; anything else stops before a change.

## Changes
- About: "Built for contractors in the UAE and Saudi Arabia", from the BOQ to payroll (removes "JAKH does not run payroll").
- What's new retired: out of menu and footer; `/en|ar/whats-new` forward to the Platform page.
- Subscription band removed from the bottom of every page; pricing stays on the Pricing page, homepage teaser and footer.
- Other-language link in both languages.
- Homepage tiles: 28 job roles, 80+ reports, 4 portals, 2 languages (no "AI + MCP" / "Easy migration"); Why JAKH gains
  "AI within your permissions".
- Retained for cached pages: R19 main JS/CSS/vendor (hashes match `website-r19.json`) and the live build's main JS.

## Evidence
Website tests 69 passed; gateway 15; release tests 43 OK (6 historical build matches skipped); browser EN/AR desktop and
375 px, no sideways scroll, no console errors. Not verified: hosted build and live gateway (the command checks both), and
whether Cloudflare still fronts the same VM gateway (the facts step shows what the server serves).
