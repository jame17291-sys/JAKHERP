"""Database-free core of the JAKH Assistant (build spec, phase 0).

Everything here is plain Python with no Odoo import, so it is tested by the portable suite
(tests/test_assistant_core.py) and reused by the evaluation harness (scripts/assistant_eval.py).
The Odoo side (tables, the tool gateway that runs these tools with the asker's rights, the
settings screen) imports these modules; it never re-implements them.
"""
