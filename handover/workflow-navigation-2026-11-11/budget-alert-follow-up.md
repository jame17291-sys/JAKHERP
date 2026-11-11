# Cost-type budget overrun highlights — source-only follow-up

The owner found negative Remaining figures rendered in ordinary text in the WBS
Cost control breakdown. The native top-level monetary fields had decoration
rules, but the computed HTML breakdown had none. Its existing calculation is
budget minus the greater of commitments and actual cost, independently by cost
type. The total forecast variance uses revised budget minus approved forecast;
a positive total therefore does not rule out individual category overruns.

The renderer now gives an overrun row a danger background, red bold remaining
amount and explicit translated “Over budget” label, plus a red warning above the
table when any category is over budget. Comparison uses currency precision.
The remaining/exposure formula, posted figures, budget, forecast and access rules
are unchanged. Incoming receipts are not added to actual cost or double counted
with commitments. Labels and formatted values remain escaped.

Four new rendering regressions cover the owner's two negative examples,
commitment-versus-actual exposure, positive/zero/currency-rounded values and HTML
escaping. Full local source regression passes 751 tests. Arabic catalog entries
and their transport checksums are included.

This correction is not deployed. Include `models/cost_control.py` and the Arabic
catalog in the next reviewed operations runtime/module upgrade, alongside the
pending core journey-widget fix. Do not rerun the completed R23 helper; it does
not include the changed model source in its overlay inventory. The new release
still requires current-host identity, matched recovery, retained rollback and
actual browser verification of both corrections.
