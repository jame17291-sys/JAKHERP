# Documentation library — 4 November 2026

Guides is now **Documentation**, retaining `/jakh/home/guides`, its action tag and
XML identities for continuity. See [the maintenance contract](../../docs/DOCUMENTATION.md).

The library has 39 reviewed English/Arabic articles with purpose, ordered workflows,
checks, permissions, troubleshooting, terms/calculations and related screens.
A separate reference derives current permitted menus, native inherited form tabs,
fields and help, choices, required/read-only conditions, action labels, list columns,
search filters and report notes. Search includes actual tab and section labels.
Native help is supplemented by reviewed common and model-specific explanations;
fields without domain-specific help honestly retain a type-based description.
This is a maintained knowledge library, not a claim that every field has a bespoke tutorial.

The read-only API never reads business records or runs actions. Menu visibility,
model access and group-filtered field metadata are checked in the caller context.
Portal users are denied. Dynamic record-dependent visibility is explained rather
than treated as unconditional. Adding a native menu/tab/field extends the reference;
maintainers must still update the bilingual workflow explanations for new behavior.

## Verification

See `verification.json`: 536 portable tests, 15 frontend entrypoints and 867 native
tests passed. After the final help/search additions, all five native documentation
tests passed again. All 484 rehearsal menu references, 619 sections/tabs and 11,840
field references extracted with zero gaps. Counts vary by designation; the retained
preview persona currently exposes 395 menu references. English, Arabic, tab search,
contract finance help and the narrow-screen reader were verified in the browser.

## Retained preview and continuation

The retained local demo received core 20.0.2.23.0 through an offline module upgrade
and native English/Arabic asset generation on a verified clean runtime. Existing
practice data was not reset. All captured financial, operational and user-membership
table hashes match the pre-upgrade checkpoint. Business attachment contents and
metadata also match except six built-in spreadsheet dashboard attachment write
timestamps refreshed by the native update; those contents are unchanged.

Matching private pre/post database/filestore checkpoints and detailed integrity
receipts remain outside Git. GitHub carries source, tests and sanitized handover,
not the database, credentials or attachments. Source publication is not a production
deployment. On another device, follow the normal verified runtime build and private
state transfer procedure; do not initialize over a populated database.
