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

## The manual

Every screen of the side menu has one page: what it is for, when and by whom it is used, the menu, the first set-up,
numbered steps with numbered pictures, a worked example with the sample company's figures, what happens next, common
mistakes, every field and button, words explained and related pages. Some pages have a short silent clip. The reader shows
the contents by area on the left, the page in the middle and its outline on the right.

- `docs/walkthrough/manual/<area>.json` holds the text, each value as `[English, Arabic]`. Names of controls are never
  typed: `{button:action_x}`, `{field:x}`, `{column:x}`, `{tab:English name}` and `{menu:module.id}` become the names on
  the screen, and `{}` in a step is the control the step points at.
- `notes.json` explains fields and buttons once for all pages: `model.field`, or `*.field` for a name with the same
  meaning everywhere. A page can explain one differently. The build fails when a field or button has no explanation.
- `menus.json` is the inventory of all screens and who has them, `screens.json` what the described screens contain,
  `labels.json` the names found while taking the pictures. All three are written by the tools.
- `left-out.json` lists menus without a page, each with its reason: today only those of the developer mode.
- `addons/jakh_core/data/documentation/manual/missing.json` lists the screens that still wait for their page. It is empty since
  1 January 2027 and stays empty: a new screen needs its page at once.

To write or renew a page, on two private copies of the sample company (one English, one Arabic):

1. In `odoo shell`: `import documentation_screens; documentation_screens.write(env, '<folder>')`, then
   `python -B scripts/build_manual.py --inventory <folder>`.
2. Write the page, then `node scripts/capture_tasks.mjs --manual --only <key> --out <folder> --en <address> --ar <address>`.
   It fails when a control is missing, hidden or outside the picture. Look at every picture yourself.
3. `python -B scripts/build_manual.py --shots <folder>` converts the pictures and writes what the application reads.
   `--count` prints the number of pages for each module.

**A new screen cannot be merged without its page.** `tests/test_manual.py` compares the declared menus and fails when the
list of missing pages grows; `addons/jakh_core/tests/test_manual.py` compares the menus of a real database, with every role
and optional feature, and names each screen without a page by module. Both fail when a page names a screen that is gone.

Size limits, checked by the same test: 260 kB for a picture, 90 kB on average, 900 kB for a clip, 110 MB for everything.
Faults found while documenting are recorded in [FAULTS.md](FAULTS.md).

No Arabic speaker has reviewed the Arabic text of the manual yet.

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
