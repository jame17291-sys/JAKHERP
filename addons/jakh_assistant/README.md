# JAKH Assistant — phase 0 foundations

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

Not here yet: no screen, Ask panel or model call (phase 1); draft, propose, fix and notify tools; the
Anthropic key is jakh_ai's (saved by an administrator in Settings, never in chat); a live evaluation run
costs money and runs only on the owner's approval of its budget.
