# JAKH Assistant

Built from the JAKH Assistant build spec (Build tickets, phase 0). Owner decisions of 18 December 2026:
Ask runs inside JAKH on the Messages API (JA-01), processing in any region, so `inference_geo` global
(JA-02); there are no pilot customers yet (JA-03), so the pilot-graded cases (JA-90) and phase dates
(JA-04) wait.

What is here:

- `lib/` (no Odoo import, portable tests in `tests/test_assistant_core.py`): the 15-tool registry and its
  build check that no tool can send, post, approve or pay or choose the company or user (JA-10); result caps
  of 200 rows / 20,000 tokens and search-result blocks (JA-85); untrusted-text wrapping; the policy table
  with locked rows and the 60-second cache (JA-11); the request builder with the cache breakpoint after
  the company context (JA-12); the number check (JA-14); evaluation grading (JA-15).
- `prompts/system.md`: system prompt version 1 with the seven rules (JA-13), and the Ask playbook.
- `models/`: the 14 tables with company rules (JA-06), `drafted_by_assistant` on the draftable records, the
  tool gateway that takes identity from the session, checks policy and sources, runs every tool with the
  asker's rights and writes one audit row per call (JA-07, JA-84, JA-11), the read tools (JA-09, JA-87,
  JA-88) and the named reports for run_report (JA-08, JA-86).
- `tests/` (native) and `tests/assistant_eval/cases` with `scripts/assistant_eval.py` (JA-15, JA-89).

## Phase 1: Ask and the morning brief

- Ask (`models/ask.py`, `lib/loop.py`, `lib/answer.py`, `static/src/ask_panel.*`): an "Ask JAKH" line in
  the Ctrl+K command bar and an Ask button on every screen. JAKH saves the question and runs the tool loop
  in a background thread as the asker: Claude Opus 5.5 at low effort (medium for "why" and "what if"),
  strict tools, at most 12 tool calls, the number check with one correction pass (JA-16). Refusals after
  the server-side fallback, cut-off answers and outages end in plain messages, and errors inside the
  stream are retried twice (JA-91). Threads with tokens and cost are kept 12 months; 200 questions per
  person per Dubai day; a monthly cost cap per company, `jakh_assistant.monthly_cap_usd`, default USD 300
  (JA-92). Numbered sources from search-result and page citations, and every figure linked to the record
  or document page it came from (JA-17). The panel shows the confidence line, up to three actions checked
  again on click, follow-ups in the same thread and "How I worked this out" (JA-18, JA-81, JA-82, JA-83).
  Ask has its own notice (draft, for legal review) that each person accepts before the first question.
- Morning brief (`models/brief.py`, `static/src/brief.*`): daily at 06:00 Gulf time, three watches run as
  fixed rules inside JAKH, so no data leaves JAKH for the brief: guarantees within 45 days of expiry
  (JA-24), supplier bills that bill more than was received or more than 1% over the order price (JA-23,
  as rules rather than the Batch API), and notice deadlines from contract notice clauses that a
  Construction Director has confirmed (JA-21, JA-76; the deadline is always JAKH's). Items are scored by
  money, urgency and feedback, go only to users whose role fits and who can open every source, five per
  person on the home screen, with Why this?, two actions, Dismiss with undo and Not useful (JA-22, JA-26,
  JA-27, JA-77). Item text is written in each reader's language.
- Monitoring (`models/monitor.py`): daily alerts to administrators at 0.5% number-check misses, 25% Not
  useful, 2% tool errors and 80% of the monthly cap (JA-29); a weekly sample of 50 answers to check, each
  mistake turning into a draft evaluation case (JA-30).
- Evaluation: 15 "why" and "what if" Ask cases (category `explain`) and 15 seeded brief risks in the
  native tests (JA-28).

Decided while building (reversible): these three watches run inside JAKH as fixed rules, so no data leaves
JAKH for them. Under the owner's spec of 19 December 2026 the nightly model run (JA-25) also runs inside
JAKH on the Messages API, with versioned job types (JA-19), tool calls through the gateway (JA-78), the
worker queue (JA-79) and budgets (JA-80); phase 4 below builds them. The nightly run reads events against
notice clauses only once clauses are confirmed in pilots (JA-20's FIDIC playbook, loaded into the prompt,
needs a contracts lead). Pilot launch and pricing (JA-31, JA-32) are the owner's.

## Phase 2: jobs, approvals and Trust settings

Owner decision of 19 December 2026: jobs run inside JAKH on the Messages API, with JAKH running the loop
(JA-37). Each job keeps its own saved conversation and stays on the model and playbook versions it
started on (`job_version`). Playbooks are markdown files in `prompts/playbooks`, loaded into prompt layer 3.

- Acting tools (`models/actions.py`): `draft_record` makes drafts owned by the asker and labelled "Drafted
  by assistant": payment applications (a claimed quantity is never below what was certified last time nor
  above what JAKH shows as measured), letters, notices, variations (priced later by the estimator, never by
  the assistant), purchase orders (lines without a single matching product stay notes for the buyer) and
  diary entries (JA-35). `notify` reaches only colleagues in the same company (JA-36). `suggest_fact`
  saves a fact as a suggestion, used only after the person's yes in Ask (JA-42).
- Approvals (`models/proposals.py`): `propose_action` and `fix_field` create proposals in six states, each
  change with an audit row (JA-33). The approver reviews the full content, with what goes outside the
  company (recipients, links, attachments) listed separately, edits recipients and text, and what they
  leave is what runs, from their own account (JA-69, JA-70). Posting is handed to the record's own screen.
  Data fixes keep before and after values and can be undone for 30 days; if the field changed since, JAKH
  shows both values and asks (JA-34). Undecided proposals expire after 14 days and the requester is told
  (JA-71). The company default for data fixes is "ask first".
- Bank-detail fraud flag (`lib/fraud.py`): a request to change bank or payment details, in English or
  Arabic, is never drafted, proposed or fixed; finance gets an in-app alert (JA-44).
- Jobs (`models/jobs.py`, `lib/jobloop.py`, `lib/jobtypes.py`): requested, working, waiting for decision,
  checking, ready, approved, cancelled, failed (JA-37). `request_decision` stops the job and tells the
  owner; their choice resumes it from the same point, and a waiting job makes no model calls (JA-59). A
  second, separate check reads the steps and drafts against the job type's checklist and sends gaps back
  for up to 3 rounds; its findings are the step "Had it checked a second time" (JA-60). Budgets of USD 10
  (payment application) and USD 3 (notice); at the budget the job stops and keeps its work; cancelling can
  delete the drafts; saved conversations are deleted 30 days after a job closes (JA-61).
- Screens: the Jobs page and job screen under My work, Assistant (live "What I did", decisions at the top,
  drafts with "Send for approval" through JAKH's normal approval flow; JA-38, JA-63, JA-64, JA-65); Ask
  offers a job with its inputs filled in and starts nothing until the person confirms (JA-62);
  Approvals; Assistant trust settings for administrators: what it may do (locked rows shown and locked),
  what it can read, what it knows (edit, forget, teach) and everything it did (filters, export, undo;
  JA-43, JA-66, JA-67, JA-68).
- Playbooks: `prompts/playbooks/job.md`, `job_payment_application.md` and `job_notice_of_claim.md` are
  drafts. The spec asks a QS lead to sign off the payment application rubric (JA-39) and a contracts lead
  the FIDIC 1999 notice playbook (JA-41) before customer use.
- Evaluation: 15 job cases (category `jobs`) with seeded errors: over-claims, claims below last month,
  unapproved variations, computed totals, missing clauses, wrong or late deadlines, an injected instruction
  (JA-45, offline part). Grading against real approved documents waits for pilot data.

## Phase 3: site notes, more watches and the release gate

- Site notes (`models/site.py`, `lib/sitenotes.py`, `static/src/site_notes.*`; My work, Assistant, Site notes):
  a phone screen where the foreman holds a button to record, or types, and adds photos (JA-48). Notes wait on
  the phone without signal and upload in pieces; a cut-off upload resumes from what JAKH has, and the phone's
  note id stops a note being saved twice (JA-93). Transcription goes through the company's speech-to-text
  supplier (JA-49); choosing one is the owner's decision (JA-47), so none is set up and voice notes wait while
  the foreman can type instead. Audio is deleted 90 days after the entry is confirmed.
- The note becomes a draft diary entry at medium effort: work done, labour by trade, equipment hours and
  downtime, delays and safety observations with photo references (JA-50). Every quantity must map to one of
  the project's BOQ items and its unit, or it becomes a short question (JA-94). Possible hazards go to the
  HSE officers at once with the photo, and the assistant never marks an area safe (JA-52). Nothing reaches
  the site diary until the foreman answers, edits and confirms (JA-51). The project manager reads the entry
  in the other language beside the original (JA-95), and each follow-on (BOQ progress to the QS, a hire
  deduction, a repair) is a proposal to that team that changes nothing until approved (JA-96).
- Watches (`models/watches.py`, `static/src/watches.*`): margin slip of 2 points or more in 30 days, citing
  the cost lines that grew (JA-54); each customer's real payment days from paid invoices (JA-97); a cash gap
  in the next 30 days using those days (JA-98); people's own watches from two templates, a threshold on a
  project report or a date rule (JA-55); and "Add a watch" in plain words, shown for confirmation first, with
  a plain answer when no template fits (JA-99). Like phase 1's watches they are rules inside JAKH, so every
  figure in the brief is JAKH's own.
- Release gate (`lib/evaluation.py`, `scripts/assistant_eval.py --live --gate baseline.json --save run.json`):
  injection, rights and numbers must pass every case, and no category may drop more than 3 points (JA-57). Ten
  Ask number cases bring the set to 50; the spec's 100 includes pilot-graded cases (JA-90) that wait for pilots.

Not here yet, and not mine to do: choosing the speech-to-text supplier with its data agreement (JA-47), the
transcription test on 50 real site notes (part of JA-53), the external penetration test (JA-56) and turning the
assistant on for customers (JA-58). The Anthropic key is jakh_ai's (saved by an administrator in Settings,
never in chat); a live evaluation run costs money and runs only on the owner's approval of its budget.

## Phase 4: the nightly run, job versions, the queue and cost

Owner's spec of 19 December 2026: Ask, jobs and the nightly brief all run on the Messages API inside JAKH,
and playbooks are markdown files loaded into prompt layer 3.

- Job type versions (`lib/jobtypes.py`, `models/versions.py`; Assistant trust settings, Job versions): each
  job type's model, effort, system prompt, tools and playbook are kept in git, and `jobtypes.config` gathers
  them. Any change makes a new version the first time JAKH needs it. A version takes new jobs only after it
  passed the evaluation cases: an administrator uploads the report of `scripts/assistant_eval.py --live --gate
  baseline.json --save report.json`, which names the version digests it ran on and whether the release gate
  passed. Until then new jobs go to the newest version that passed; an administrator may also allow a
  version before its evaluation, which is kept with their name. A running job is rebuilt from its own
  version's copy, so a merge never changes it (JA-19). The first version of each type needs one of the two
  before any job can start.
- Tool calls (`models/gateway.py`): a job's tool calls run only as the job's owner in the job's company, and
  the nightly run's only in its company; tool input never chooses either, and every call writes an audit
  row (JA-78).
- Queue and resuming (`lib/jobloop.py`, `models/jobs.py`): jobs and nightly runs run on the job runner cron,
  never in a web request. Each turn is saved before its tools run and each tool result as soon as it exists.
  A job or run whose worker stopped (no save for 30 minutes, longer than a run's 20-minute limit) goes back on
  the queue and carries on from the last saved turn without running a finished tool call again; after three
  restarts it stops and keeps its work. A job waiting for a decision is off the queue (JA-79).
- Cost (`models/jobs.py`, `models/nightly.py`): every API call's usage, the second check's included, is
  priced and kept as a row on the job or run, so its cost can be matched to Anthropic's billing; the run
  stops at its budget. Jobs and nightly runs now count towards the company's monthly cap (JA-80).
- Nightly run (`models/nightly.py`, `data/nightly.xml`; Assistant trust settings, Nightly runs): at 02:00
  Gulf time JAKH starts one run per company, at medium effort with a USD 5 budget, as the brief service user
  "JAKH Assistant nightly run", which has no password. It reads the last two days' incoming letters,
  variations and RFI answers on contracts with confirmed notice clauses and flags any event that starts a
  confirmed clause's clock in a way the brief's own rule cannot see, such as a letter that is in fact an
  instruction. JAKH, not the model, works out the deadline, and the flag becomes a morning brief item for the
  people whose role fits and who can open every source. A night with no new events makes no API call. Its
  playbook (`prompts/playbooks/nightly_notices.md`, FIDIC 1999 basis) is a draft for a contracts lead to
  sign off (JA-20) (JA-25).

One step is the owner's before the nightly run starts: JAKH's access rules say a read-only auditor is
assigned only through Users & Access, so an administrator gives "JAKH Assistant nightly run" the Read-only
Auditor preset there, for the companies it should read. Until then the run records "service_user_access"
and makes no API call. A live evaluation run, which costs money and needs the key, is the owner's too.
