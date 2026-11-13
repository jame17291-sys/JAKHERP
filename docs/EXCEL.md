# Excel templates and imports for data-entry screens

Step 3 of the AI/Excel/Studio plan in `ROADMAP.md`. Engine: `addons/jakh_core/models/excel_transfer.py`;
which screens and how: `addons/jakh_core/excel_registry.py`. Exporting any list to Excel (step 1)
stays as it is; this adds a reviewed way to bring data back in.

## Unified library

Open **Productivity → Implementation & Data Centre** for permission-filtered templates,
setup/specialist routes, required fields, update keys and dependencies. Download, validate, review
and import one module per job. Download row corrections and follow your results in **My imports & progress**.
Blank templates need read permission; existing-record exports also need native export permission.
The library labels datasets with no dedicated workbook as guided entry or controlled workflow.
Successful module Excel, setup and MCP row imports share private user/company history.

## For a person

On a covered screen's list, press **Excel**:

1. **Download workbook.** With "Include current records" ticked, the workbook holds the records
   you can see in the selected company (or only the ones you selected in the list), with
   their JAKH ID. Untick it for an empty template.
2. Fill it in or change it in Excel. Row 1 is the English column name (`*` = required), row 2
   the Arabic one; data starts at row 3. Choices have drop-down lists.
3. Upload it and press **Preview**. The preview shows per sheet how many records would be new,
   updated or unchanged, and every row that cannot be imported, with its sheet, row and reason.
   Nothing is saved by a preview.
4. Tick **I reviewed the preview** and press **Import**. The import runs again and keeps the
   result only if every row is valid; otherwise nothing changes.

Rules:

- **JAKH ID** names an existing record. Leave it blank for a new one. A row without an ID but
  with the code of an existing record (for example project + WBS code) updates that record
  instead of adding a duplicate.
- **Drafts only.** New records are drafts with the screen's own defaults. A row that would
  change a submitted, approved, released or active record is refused; change those on their
  screen. Rows that change nothing are fine. Workflow fields (state, approvals) are never
  columns, and the screens' own checks still apply.
- **Links** are typed as the code or the name, exactly as in JAKH ERP (projects by name, WBS
  and cost codes by code, partners by internal reference or name, products by internal
  reference or name, users by login). `#123` means the record with JAKH ID 123; the workbook
  uses it for a header whose name is not unique. A WBS, location or contract line is looked up
  in the row's own project.
- **Your own rights.** Columns your role cannot see (prices for the technical office, for
  example) are not in your workbook, and are ignored with a note if a file has them.
- Formulas are refused (paste values), as are files over 20 MiB or sheets over 10,000 rows.
- Every download and import is recorded in Business Audit (`export.xlsx` with source
  `excel template`, `import.xlsx` with the counts per sheet and the file name).

## Covered now

| Screen (group) | Sheets |
|---|---|
| Tender studies | Tender studies. Their BOQ lines keep using the study's **Import BOQ** (the reviewed BOQ intake with mapping, provenance and review) |
| Contracts and contract BOQ | Contracts, Contract BOQ |
| WBS and budgets | WBS |
| Cost codes | Cost codes |
| Buildings, floors and zones | Locations |
| Construction disciplines | Disciplines |
| Purchase requests | Purchase requests, Request lines |

## Coverage

`excel_registry.py` puts every concrete `jakh.*` model, and ten native data-entry screens, in
exactly one list: `SHEETS` (covered by this engine), `OTHER_IMPORTERS` (an existing reviewed
import), `EXCLUDED` (not data entry: audit, evidence, generated, machine-fed or configuration,
each with its reason) or `PLANNED` (data entry still waiting, with its area). The native test
`TestExcelCoverage` fails when a model is in none, so a new screen cannot be forgotten.

Planned next, by area: tendering (repeated buildings, overrides, resources), contracts
(variations, budget and BOQ revisions, forecasts, final accounts, guarantees, thresholds),
procurement (material requests and returns, subcontract documents, requisition pricing), site
(receipts, diaries, resources, progress), measurements (client certificates), quality, HSE and
documents, finance (cash forecasts and policies, contract cash documents), and the native
screens (projects, tasks, opportunities, quotations, purchase orders, partners, products,
employees, equipment, timesheets). Until then the native list Export and Import remain available.

## Adding a screen

Add its sheet to `SHEETS` (columns in import order with their options), add or extend a group in
`GROUPS`, remove the model from `PLANNED`, add the **Excel** button to its list view (see
`views/excel_views.xml`), and give its new headings Arabic. `TestExcelCoverage` checks the
definition: real stored fields, no workflow or read-only fields, unique headings, links within
earlier columns.
