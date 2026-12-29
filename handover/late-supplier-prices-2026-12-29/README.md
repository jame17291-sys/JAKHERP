# Supplier prices that arrive after the goods were used
29 December 2026 · source only, not committed, published or deployed · all figures synthetic

**The problem.** Goods are valued at the order price until the supplier bills them. When some had already been issued to site, a bill at another price was refused. In other cases it was accepted and the difference never reached the project.

**What happens now.** The bill posts. The goods still in stock and the goods already used both take the billed price. The difference is posted with the bill as one new journal entry and one new cost line on the same project, WBS and accounts. Nothing posted earlier changes. A note on the bill gives the amount and the entry.

**Example.** Ten units are ordered at 10 and four are issued. The bill says 12. The project's cost goes from 40 to 48, and the six units in stock are worth 72.

| Case | Result |
|---|---|
| Bill, credit note, debit note, bill set back to draft, change of the order price, landed cost | The difference follows |
| Average cost, first in first out, valuation by lot | The difference follows |
| Standard cost | The bill posts; the cost stays at the standard, as it should |
| Credit or debit note for the price only | The billed quantity no longer changes |
| Goods sent back to the supplier | They take the billed price once everything kept is billed |
| Closed project | Its cost stays. The amount stays in the consumption account and the note names the project |
| Locked month or stock closing | The entry goes into the open period |
| Fuel issues, lost returnable items, recorded scrap losses | Their stored cost follows |
| Fabrication batches | Unchanged: their own cost check, with two Finance users |
| Editing the value, quantity or date of a posted issue by hand | Still refused |

**Files.** `addons/jakh_operations/models/late_prices.py` holds the correction. Smaller changes are in `landed_costs.py`, `material_lifecycle.py`, and in `fuel.py` and `returnables.py` of `jakh_resources`. The help article on invoices has one new line in English and Arabic.

**Upgrade.** Versions: operations 20.0.6.30.0, resources 20.0.1.53.3, core 20.0.2.36.14. The upgrade step calculates the billed quantity again for orders with a credit or debit note. It posts nothing. Differences lost before the upgrade are not searched for; the normal stock closing shows them.

**Evidence.** See the test log in [CONTINUATION.md](../manufacturing-pilot/CONTINUATION.md). The reasons are decisions D62 to D68 there.
