# JAKH Designer (Studio)

JAKH Designer is an independent LGPL addon for controlled form customization, custom screens,
operational reports and polling automations. It does not include Enterprise Studio code. Settings
administrators open **Studio** in the Modules column: its landing page explains each tool in one line
and counts what each holds (published forms and custom fields, published screens and their records,
your saved reports, your enabled rules). The four tools keep their own menus under Studio. On any
supported form or list, the gear menu also offers **Customise this form in Studio** or **Build a report
from this list**. A Settings administrator also needs ordinary access to the underlying model and company.

Every change goes live the same way: change a draft (nothing live changes), preview it, confirm the
customer-database scope and publish. Every publication is kept in an immutable history and can be restored.
Leaving a Designer page with unsaved changes asks first.

## Forms (Form Designer)

The reviewed forms are opportunities, sales orders, purchase orders, projects, invoices/journal entries,
tender studies, project contracts, purchase requests, client certificates, WBS, controlled documents and
Quality/HSE cases, plus every published custom screen.

**Fields.** Text, long text, checkbox, whole number, decimal, date, date and time, dropdown (1-30 choices),
link (contacts, users, projects, products, WBS items, cost codes, locations; only records of the form's own
company or shared ones), amount (in the form's currency; financial-only where the form shows its currency
only to the financial data role, as on tender studies) and file (with its file name). Each field has an
English and an Arabic label, help text in both languages, an optional default value (text, numbers,
checkboxes and dropdowns), and on business forms "Show in lists" (an optional column in the form's lists)
and "Add to search filters" (a search field, or a Yes or date filter).

**Placement.** A section goes in the Studio tabs at the end of the form, inside an original tab, or right
after an original field.

**Original fields.** An original field can be renamed (English and Arabic), hidden, or shown only to chosen
JAKH roles (Settings administrators always see it). A field is protected — renamed, never hidden or limited —
when the model or the form requires it, when it is a business control (status, company, currency), or when
another part of the form names it in a condition, domain or context. Limiting to roles is refused for a field
that already has its own access groups, so a role list never widens who sees it. Only fields that appear once,
directly in a group of the form, are offered.

**Conditions.** "Show: only when…" and "Required: always / only when…" use another field of the layout or the
form's status. Fields that would show only when each other is filled in are refused (none of them would ever
show). Text conditions are written as typed, Arabic direction marks and joiners included. When a field becomes
"Required: always" while existing records have it empty, publishing asks for confirmation and says how many
records people must complete before they can save them or use their buttons.

**Renames and translations.** Publishing writes the labels, help and choice labels to the fields themselves
in both languages, so a rename reaches the form, lists, filters, exports, Report Builder and Automation Builder
pickers and screen columns. Published field types, access groups, choice values and link targets never change;
add a new field instead. Removing a field from a layout keeps its stored values.

**Preview.** "Blank preview" shows the layout with empty inputs. "Preview with a record" shows the saved draft
on a real record you may read, to you only: read-only, without buttons or the chatter, nothing saved; new fields
show where they will appear once published.

**History.** Restoring a version or the original form never runs over unsaved edits; when the saved draft has
unpublished changes, restoring a version asks before replacing it. XML export includes the published field and
inherited-view definitions of business forms for reviewed source maintenance. The editor accepts no XML, Python,
expressions, security or approval changes.

## Custom screens (Screen Builder)

A screen is a new kind of record (for example toolbox talks or site visitors) with its own menu (Custom
Screens, Quality, HSE & Specifications, Tender & BOQ or Reports), English and Arabic names, a title, a company
and an archive flag, the chatter, and per-role access (open, or add and change; nobody deletes, records are
archived). Its fields come from Form Designer ("Design its form").

- **Statuses**: up to 12 steps shown as a status bar on the form, a badge in the list and kanban columns; editors
  move a record by clicking its status. A published status can be renamed or moved, never removed.
- **Numbers**: "Number new records automatically" with a prefix, for example TBT- gives TBT-0001.
- **Views**: list (title, up to 8 chosen columns), kanban cards (the first three columns), and a calendar on a
  published date field. Every published field can be searched; statuses can be grouped.
- **Open records** opens the screen's own action, so a new record starts in the current company and saves.

Approval rules are not offered for screens. JAKH's approval engine (jakh.approval.mixin) works on documents with
a native status field, submit/approve/reject methods and the approver roles of the document's own approval; a
custom record type has none of them (custom field names must start with x_), and adding them would change the
approval engine's document list. Use statuses and per-role access, or a reviewed addon, instead.

## Reports

Choose a supported model and one selected company, then select accessible scalar columns, ordering, an optional
grouping and bounded AND filters. Native record and field permissions apply again when each preview or export
runs. Definitions are private to their owner and selected company.

Preview reads up to 200 records; Excel, CSV and printable HTML read at most 1,000 and show truncation when more
records match. Excel keeps numbers, dates and Yes/No as real cells, adds a currency column beside each amount and
an About sheet. These are operational record reports, not a replacement for the governed posted-ledger, CVR,
cash-flow or statutory reports. CSV text is protected against spreadsheet formula execution. Each Excel or CSV
export is recorded in Business Audit. Native PDF export stays disabled until the deployed PDF runtime has been
accepted; HTML printing, Excel and CSV remain available.

## Automations

Rules start disabled. A rule can observe newly created records, a watched field whose value has changed since the
previous check, or a date that has become due. It can schedule a native activity for its owner or update an
accessible, designer-created optional field. Updating accounting entries is excluded. Enabling a rule establishes
a baseline and a five-minute schedule running as that same owner in that one company, never as a root service
account. Limits: 25 enabled rules per administrator and 1,000 accessible records per rule's model and company.

## Release notes (R44, 18 November 2026)

R44 fixed: renames that changed only the form; restoring a version that silently replaced the saved draft;
"Open records" of a screen that could not save a new record; Arabic text conditions with direction marks that
never matched; fields able to hide each other forever; English-only column labels and raw history codes; no
warning when "Required: always" blocks existing records; links without a company limit; amounts shown without
their currency; the Studio shortcut missing on the first form after a page load. The shortcut list no longer
compiles each supported form on every page load, and the Designer compiles each form once per opening. Existing published views and field definitions are not rewritten by the
upgrade; the fixes apply when a design or screen is next published.

## Verification and deployment

Portable: `python -m unittest tests/test_designer_schema.py`, `node tests/test_designer_frontend.mjs`
(with `JAKH_NATIVE_SOURCE` set, it also runs the web client's own expression reader on Arabic conditions).
Native: tagged `jakh_designer` tests in a stopped synthetic acceptance database. Demo examples:
`scripts/demo_r44_studio.py`. Never run native installation tests over retained demonstration or customer
records. A source rollback does not remove custom columns, published metadata or recorded values.

## بالعربية (ملخص)

الاستوديو في عمود الوحدات لمسؤولي الإعدادات: صفحة رئيسية تشرح كل أداة في سطر واحد. مصمم النماذج يضيف حقولاً بتسميات
ونصوص مساعدة بالعربية والإنجليزية وقيماً افتراضية، في علامات تبويب الاستوديو أو داخل علامة تبويب أصلية أو بعد حقل أصلي،
ويُظهرها في القوائم وعوامل تصفية البحث، ويعيد تسمية الحقول الأصلية أو يخفيها أو يقصرها على أدوار ما لم تحتجها قواعد الأعمال،
ويعاين المسودة على سجل حقيقي للقراءة فقط. منشئ الشاشات ينشئ أنواع سجلات جديدة بحالات وأرقام تلقائية وبطاقات وتقويم وبحث
في كل الحقول. لا تُعرض قواعد الموافقات على الشاشات المخصصة. كل تغيير يمر بمسودة ثم معاينة ثم نشر يُحفظ في السجل ويمكن استعادته.
