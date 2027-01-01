# JAKH documentation and knowledge library

The application’s existing `/jakh/home/guides` route and action identity now open
**Documentation**. Existing bookmarks and the `jakh_guides` client action remain
valid. Home and the workspace menu point to the same library. It has step-by-step guides, knowledge articles
and a screen reference.

## Contents and ownership

`addons/jakh_core/data/documentation/handbook.json` is the maintained bilingual
English/Arabic handbook. Its 49 articles, with 14 more in
`addons/jakh_manufacturing/guide.json` for the workshop, explain purpose, prerequisites and
workflow, permissions/troubleshooting, terms and calculations. Topics include
commercial and finance, project execution, plant/custody, people/learning,
communications, configuration, Studio, integrations and optional AI boundaries.

`models/documentation.py` adds a read-only metadata API. It builds its screen
index from the current user’s native, designation-filtered menu tree. Articles
are linked to screens by exact model, model family and application area.

Opening a reference reads the native action’s actual view modes, inherited form
architecture, pages, sections, line-item forms/lists, field descriptions and
selection choices, buttons, list columns and search filters. It does not invent
a form for a pivot-only action. Where available, maintained report catalogue
purpose, audience, outputs and calculation notes are included. Common field
notes supplement missing native help; they do not override native help.

## Pictures and walkthrough pages

Every article can show pictures of its screens in the reader's language. They come from one list,
`docs/walkthrough/screens.json`: the screen, the person who opens it, its article, its menu and its caption in both
languages. To renew them after a change:

1. Start a private local copy of the sample company. Never use a live system.
2. Run `scripts/capture_walkthrough.mjs` into a private folder. It fails when a screen does not open, shows an error,
   is wider than the window or has the wrong direction.
3. Look at the pictures. The script cannot see an empty or confusing screen.
4. Run `python -B scripts/build_walkthrough.py --shots <folder>`. It converts the pictures, writes the list that the
   application reads and writes the pages under `docs/walkthrough/en` and `docs/walkthrough/ar`.

The steps on those pages are the same text as in the application, so change the article and not the page.
`tests/test_documentation.py` fails when the pages or the pictures are behind.

## Step-by-step guides

A guide explains one task, such as paying a supplier: when to do it, who does it, the menu, numbered steps, a picture
with the same numbers, what happens next and what to do when something is different. The Documentation screen opens
with them, first the guides of the user's own designation. An article lists the guides of its area.

- `docs/walkthrough/tasks/<area>.json` holds the text in both languages. A step names a control of the screen, for
  example `button:action_submit`, and writes `{}` where its name belongs. The name is read from the screen, so a
  guide cannot show a button that does not exist.
- `scripts/capture_tasks.mjs` opens every screen as the person who does the task, on two private copies (English and
  Arabic), fills in what the task needs and takes the picture. It fails when a control is missing, hidden or outside
  the picture, and when the menu is not in that person's workspace. It writes records: use throw-away copies only.
- `python -B scripts/build_walkthrough.py --guides <folder>` converts the pictures and writes
  `addons/jakh_core/data/documentation/tasks.json`, `docs/walkthrough/task-labels.json` and the `tasks-*.md` pages.
- `addons/jakh_core/data/documentation/roles.json` holds the few habits that matter for each designation.

After a text change only the last command is needed, without `--guides`. After a change of a screen, capture its
guides again. `addons/jakh_manufacturing/tests/test_guides.py` checks that each designation can open its own guides.

## Boundaries

- No business-record values, defaults, posted facts, credentials or service
  configuration values are returned. This is interface documentation.
- Internal users may read workflow articles. Screen reference requests require
  native menu visibility and model read access. Native `fields_get` removes
  group-protected field metadata, including restricted financial fields.
- Only action metadata is elevated after its menu is validated. Business models
  and views always use the caller’s user, company context and field permissions.
- Static invisible technical fields are omitted; conditional fields/buttons are
  documented as record-dependent. The actual record remains authoritative.
- Client workspaces/dashboards and server actions link to workflow/child pages;
  they are not executed to discover their meaning. Native view limitations are
  shown instead of being silently presented as verified content.
- Loading documentation cannot submit, approve, post, send or update a record.
  **Open screen** uses the native menu service and retains its permissions.

## Maintenance and verification

For a new feature, update the relevant article or add a bilingual article with
its supported model identities. Review prerequisites, source/financial effects,
role separation, corrections and known failure states. Avoid unsupported legal,
statutory, provider or production-acceptance claims. Never add customer data.

A new native tab, field or permitted menu is discovered from the interface at
runtime; its structure does not require a duplicate hardcoded screenshot or
field list. Add missing model-specific help to the maintained source and use a
reviewed common-field note only when its meaning is safe across models.

The search covers article text, menu paths, actual tab/section labels and permitted field metadata. It is
not a search of customer documents. The area filter and separate Articles /
Screen reference lists help readers choose explanation or exact interface data.

Portable tests check bilingual completeness, content structure and read-only
API usage. Frontend tests exercise search, navigation, failed RPC recovery and
stale-response cancellation. Native tests verify complete visible-menu coverage,
hidden-menu denial, portal denial, protected-field exclusion, real tabs and
Arabic content. A full-menu extraction rehearsal records actual reference counts;
counts vary with installed features, designation and language.

The preview update uses a verified clean runtime, an offline module update and
actual native English/Arabic asset generation. Private database/filestore
checkpoints and financial/practice-data integrity receipts stay outside Git.
