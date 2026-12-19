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

Decided while building (reversible): the nightly brief runs inside JAKH as rules, not as a Managed Agents
scheduled deployment (JA-19, JA-25, JA-78, JA-79, JA-80 are not needed for these watches); the model reads
nightly events against notice clauses only once clauses are confirmed in pilots (JA-20's FIDIC playbook
needs a contracts lead). Pilot launch and pricing (JA-31, JA-32) are the owner's.

Not here yet: draft, propose, fix and notify tools (phase 2); the Anthropic key is jakh_ai's (saved by an
administrator in Settings, never in chat); a live evaluation run costs money and runs only on the owner's
approval of its budget.
