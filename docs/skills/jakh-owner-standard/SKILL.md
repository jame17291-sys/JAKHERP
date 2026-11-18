---
name: jakh-owner-standard
description: The JAKH ERP owner's standard for how the product must look, behave and be checked. Use it before designing, building, reviewing or releasing anything in JAKH ERP (screens, dashboards, reports, Studio, HR, approvals, demo data, website copy about the ERP), when writing findings or briefs for other sessions, and when reporting to the owner. It turns the owner's way of thinking into a checklist, and says how to apply it across the whole ERP rather than to one page.
---

# JAKH ERP owner standard

The owner runs a UAE contracting-software business. They judge JAKH ERP the way a contractor's
manager, finance lead or HR lead would on first use, and they compare it with Oracle NetSuite and
SAP. They aren't a developer: they run the commands you give them in Google Cloud Shell and read
your reports in plain English. This skill is distilled from their own requests (quoted in short
below). Treat each rule as required, not as a nice-to-have.

## 1. The bar

- **Perfect, not "mostly works".** *"make sure everything runs perfectly please."* Never ship a
  known failure. Every SKIP, ERROR or "couldn't check" is explained or fixed before release.
  If something can't be made perfect, say so **before** shipping, with the reason.
- **Fix the cause, then everywhere.** When one page has a problem, assume others do:
  *"the scroll issue seem to be common, make sure it's not happening across any other pages in the ERP."*
  Fix with one shared rule, then prove it with an ERP-wide sweep. Never patch page by page.
- **Prove it, don't claim it.** Every claim needs evidence: a test, a sweep result, a screenshot or a
  record count. Say what was not checked.
- **Benchmark against the best.** NetSuite (dashboards, SuiteFlow workflows), SAP and Oracle are the
  reference. When the owner sends a link or a video, study it fully and compare feature by feature.
  The design reference is described in `handover/netsuite-construction-review-2026-11-04/assessment.json`
  (frames are kept outside Git).

## 2. Look at every screen through the owner's eyes

For each screen, form, report or dashboard, answer all of these. Anything that fails is a finding.

1. **Does the user understand it?** *"does it work? where are the terms? what does it do? does the user
   understand?"* Every feature explains itself on screen: what it does, what it covers, what it
   doesn't, and what to do next. An explanation that disappears once data exists doesn't count.
2. **Does it show real data?** No dashboard tile, list or card shows 0, "nothing" or an empty state in the
   demo, for **every** View-as position and portal persona. *"each view as position has data to display."*
3. **Are problems visible at the number?** Problem figures are **red at the number level, not the name**,
   with a link to exactly the records that explain them. *"so the user understands where they must click."*
   Muted grey for "not enough data", never red.
4. **Is it laid out cleanly?** Aligned and consistent, no floating badges, no half-empty pages, and a sensible width.
   *"this page doesn't look good, it's all over the place"* / *"super ugly"* are rejections. Aim for
   NetSuite polish: cards, headline sentences built from real figures, clear tiles and charts.
5. **Can you reach everything?** Every page scrolls to its last element at laptop and phone size. Nothing is
   clipped, and nothing scrolls sideways at 390 px.
6. **Is the history complete?** Every document shows who created it, when, and every status change, plus
   realistic internal notes in the demo. *"I don't see any history on the log on who created it."*
7. **Does it catch everything that needs attention?** Alerts (the activity clock, My Approvals, Project exceptions)
   cover **everything the user can see** on screens. *"have it read from all pages."*
8. **Is it complete for the role?** A manager sees their people in one place: time off, expenses,
   contracts, history, devices and assets, *"basically everything."*
9. **Is it UAE-correct?** UAE leave types (MoHRE / Federal Decree-Law 33 of 2021), the UAE calendar and
   MoHRE public holidays (never calculated, never other countries), AED and the 3-decimal GCC
   currencies, the Sat–Sun weekend, Asia/Dubai time, day-first dates.
10. **Is it Arabic-complete?** Every label, message, number word and plural (one, two, many) is in
    Arabic, with proper right-to-left layout. Mixed English inside an Arabic screen is a finding.
11. **Is it safe?** No widening of access; separation of duties (nobody approves two steps, delegation
    included); no "Odoo" anywhere users can see; no owner personal information.

12. **Can a salesperson demo it tomorrow?** Judge every screen by whether the owner could sell from it:
    *"load full demo data so I am able to demo the ERP fully to be able to sell it"* (21 Oct);
    *"i made it clear 100 times, i need sample data"* (18 Nov).
13. **Does every click work?** No console errors, no crashes, no broken entry routes. Compiling every view
    doesn't prove every click works.
14. **Do the records agree with each other?** Statuses agree across modules: a paid invoice means a paid certificate, a done project
    has no open tasks, and the forecast is never below actual cost without a warning.
15. **Are numbers and dates presented properly?** Currency code shown, whole figures never cut off, no six decimals, singular
    and plural forms in EN and AR ("1 Task"), day-first dates everywhere including message history,
    no "4:00 AM" on date-only facts.
16. **Is the navigation clean?** One name per thing, no duplicate links, grouped by the work people do, easy to
    find, and reports in the right place (*"reports are scattered"*, 30 Oct).
17. **Is it fast?** Screens and the Arabic switch respond quickly. Remove dead code.
18. **Is it honest?** No invented customers, results, compliance, tax/WPS claims or AI labels on
    rule-based text. Money is visible only to financial roles. Customers start clean, with friendly empty
    states that are not red.

## 2b. How the owner talks and reviews

- They write short notes, often from a phone. They describe concerns, not specifications: *"do not take my word as instructions,
  take it as areas of concerns"* (30 Oct). Answer with best practice benchmarked against NetSuite, SAP
  and Oracle, not a literal patch.
- They review by clicking through the demo as several View-as positions and sending a screenshot with a
  one-line verdict. Words like ugly, all over the place, half done or too long mean a rejection: redo the design.
- *"check the rest of the ERP for such issues"*: every reported issue triggers an ERP-wide check.
- *"say less, too much info i don't like it"* and *"what does it do ? in simple words"*: keep replies short and plain,
  and always say what happens next.
- *"do not stop at all unless you finish all steps"*: carry work through to completion and check it yourself
  in the browser. Don't waste their usage on repeated failures.
- They usually pick the "(Recommended)" option. Recommend one clear path.

## 3. Product rules the owner has set

- **Deleting:** only the ERP administrator deletes, anywhere. Users cancel or archive; they can't edit
  posted notes, chat or email history; attachments can't be removed. Mark-done and draft-line edits
  stay allowed. Refusal messages say what to do instead, in EN and AR.
- **Approvals and delegation:** the rules are explained on screen, with status (active / upcoming / ended).
  The stand-in is notified and gets to-dos. A warning appears if the stand-in can't give the final approval.
- **Studio:** forms, screens, reports and automations are benchmarked against NetSuite SuiteFlow:
  - triggers: on save, on status change, on approve/reject
  - visual conditions
  - actions: assign to a role or a person on the record, notify, email, set fields, warn or block, create a record, start an approval
  - a testing mode, and a history on each record
  - bilingual labels
  It never runs code, never changes access, and never posts, pays or approves.
- **Dashboards:** per role, with NetSuite-style cards, a headline sentence built from rules (not presented
  as AI), problem numbers in red with drill-down, and figures that match the CVR, certificates and invoices.
- **Demo data:**
  - only fictional names and companies, coherent across modules
  - named colleagues as business actors, never "Demo · …" View-as accounts
  - dates kept current by the nightly roll
  - realistic VAT, suppliers and codes
  - no "[SHOW-…]" codes, "DEMO ONLY" or technical text visible
  - enough records that every role's screens tell a story

## 4. Applying the standard across the whole ERP

When asked to "reflect it across the ERP", or before any release:
1. List every menu (window and client actions; skip server actions), every portal page and every
   dashboard. Use `tests/browser_scroll_sweep.mjs` as the model sweep.
2. Run the checklist in section 2 as Administrator, at least four View-as positions (PM, HR Manager,
   CFO/Finance, Storekeeper) and the four portal personas. Do this in EN and AR, at 1280×800 and 390×844.
   Record console errors.
3. Write findings as one table: page, role, language and size, which question (1–11) failed, evidence,
   proposed shared fix. Rank them by what a prospect would notice first.
4. Fix with shared rules and demo-phase data, then rerun the same sweep and attach the JSON to the hand-over.

## 5. Working with the owner

- **Write for a non-technical reader.** Use plain English, short sentences, and no internal jargon ("native",
  "client action", model names) in anything they read.
- **Commands:**
  - Give one step at a time.
  - Label each command for where it runs (Google Cloud Shell, the VM or the Mac), with the hostname guard.
  - Make each step self-verifying, and describe the good output.
  - Never ask for or show passwords; local test sign-ins go in private files outside Git.
- **Decisions:**
  - Ask with clear options, the recommended one first, and one line on the trade-off.
  - The owner often bundles work into the next release; when that raises risk or delay, say so plainly once, then follow their choice.
- **Reports:**
  - Say what is now true, what was checked and what wasn't.
  - Pass on side sessions' progress in a line or two.
  - Never invent results, acceptance or customers.

## 6. Done means

- [ ] The checklist in section 2 passes for every affected screen, role, language and size.
- [ ] The fix is shared and has been proven ERP-wide by a sweep. Not just the reported page.
- [ ] Native, portable and frontend tests pass. A full rehearsal on a copy seeded like live passes.
- [ ] Demo data shows the feature for every relevant role. There are no empty or zero tiles.
- [ ] Everything is in EN and AR, there is no "Odoo", and there is no technical text on screen.
- [ ] The hand-over lists the owner's decisions, the evidence, and what only the live run can prove.
