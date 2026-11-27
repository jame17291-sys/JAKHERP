# Website R19 — clearer menu, plain headings, "Why JAKH" (source ready, release NOT prepared)

Branch `work/website-r19-clarity-2026-11-27`, built on R18 (`work/website-r18-pricing-2026-11-27`, `2daba446`).
Owner, 27 November 2026: "check how the website is put together overall, make sure it's easy to understand
and read, has a good pitch", then "Yes, after R18" to the recommended changes.

## Changes
- Platform menu grouped under two headings: Product (overview, tour, roles, people and payroll, AI, portals,
  plant, quality) and Countries (United Arab Emirates, Saudi Arabia). The duplicate "Explore all workflows"
  link is gone (Solutions is its own menu).
- Plain-sentence page headings: each workflow page uses its one-line summary; Solutions "Five connected
  workflows, from tender to final account."; Product tour "Click through real JAKH screens, stage by stage."
  Search titles are unchanged.
- Homepage "Why JAKH" block after the included-in-every-subscription tiles: built for contractors; Arabic and
  English fully; everyone on the same records (portals); one price, every app. No customers or results claimed.
- Demo library (owner: planned, not yet): goes under Product beside Product tour.

## State
Website tests 69 passed; browser EN/AR desktop and 375 px, no sideways scroll, no console errors.
`test_the_built_site_passes_every_r18_gate` fails on this branch by design: the build is no longer R18's.
**Next step after the owner's R18 receipt:** add `website_release_r19.py` with the R18 image as parent,
a manifest, tests, retained R18 main JS/CSS and an owner command; then that test skips like R17's.
