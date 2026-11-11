# Workflow card navigation failure — 11 November 2026

## Confirmed live defect

The owner reported most Project → Workflow cards failing on Marina Gate
Residences G+4. Fresh authenticated browser reproduction checked all eight:

| Card | Existing live result |
|---|---|
| Tender | Client error |
| Estimate | Client error |
| Contract | Client error |
| Budget released | Client error |
| Procurement | Client error |
| Certified progress | Client error |
| Mobilisation | Opens the unsaved mobilisation form; nothing saved |
| Cost report | Opens populated BOQ/building cost report |

The expanded Tender traceback is `UncaughtPromiseError > TypeError`,
`Cannot read properties of undefined (reading 'map')`, in `_preprocessAction`
called by `JakhJourney.open`. This is an application defect, not proof of a
Cloud Shell or database outage. The earlier broad audit did not exercise these
card clicks and must not be read as acceptance of their navigation.

## Source correction and verification

`jakh_core/static/src/journey.js` now invokes the framework action service's
`doActionButton` with the existing `action_jakh_journey` method and step argument.
The native authenticated `call_button` controller runs `clean_action` to generate
the `views` array for actions which provide only `view_mode`. The former plain
ORM `call_kw` path skipped that processing, then passed the incomplete action
directly to the browser's action manager.

The shared widget covers both project and CRM journey bars. Destination model
methods, ACLs, record rules, domains and financial roles are unchanged. Caller
language/company context is retained through native button dispatch; native
processing removes stale originating search/default context. The widget copies
record context before dispatch and does not navigate if saving a dirty record
fails validation.

Checks passed locally against the pinned 20.0 source: 747 Python tests with no
failures/errors/skips, all 17 frontend suites, the real native JavaScript button
dispatcher, and the real native Python controller action-cleaning functions.
The new tests are included in CI, but this is not a claim of a successful new
GitHub Actions run or browser acceptance of a deployed correction.

## Deployment boundary

This correction is **not live yet**. A fresh owner-run host check was requested;
the previous host check closed with SSH exit 255 before returning data. Do not
rerun the completed R23 publication helper. Its overlay inventory does not ship
this changed `journey.js` file and its target identity already exists.

The corrective release must explicitly include this asset in the verified
runtime inventory and rebuilt asset bundle, use a new release identity, verify
the current R23 image/receipt, and preserve the matched backup, rollback,
database/Studio/access, daily recovery and reset gates. Then test all eight
Workflow destinations through the actual browser in English and Arabic.
Source-only tests do not close that live acceptance requirement.
