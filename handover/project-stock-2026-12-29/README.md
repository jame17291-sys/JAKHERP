# Project account on site issues, and stock kept for one project
29 December 2026 · source only, not deployed · all figures synthetic

Two points were open in the standard ERP after the supplier price correction. The owner approved both. They apply to every customer, with or without fabrication.

## 1. The project account is charged when material is issued to site

**The problem.** The journal of a site issue carried no project account. The project's account and project control differed until the supplier billed, and the charge then came from the bill.

**What happens now.** The issue charges the project account. The supplier's bill does not charge it again. A price difference that comes later goes to the same account.

| Case | Result |
|---|---|
| Material issued to site, returned from site, lost returnable items, scrap losses | The project account follows at once |
| Goods for stock, billed before they are issued | Charged on issue only |
| Services and goods that are not stocked | Unchanged: the bill charges the project |
| Fabrication batches | Unchanged: their own cost entries |

## 2. Stock bought for one project

**This is off.** A company switches it on in Settings, Purchase, "Keep stock for the project it was bought for". While it is off nothing changes in the stores. Speak to the storekeepers before switching it on.

**What happens when it is on.** Material bought for a project is kept for it. Another project can issue only what nobody holds. To use more, someone asks. The manager of the project that holds the stock, or a Director, decides, and never the person who asked. The reason, the decision and the people stay on record.

**Example.** A store has 15 plates and 10 were bought for Harbour Tower. Creek Villas needs 8. It can take 5. It asks for 3, and Harbour Tower's manager releases them.

| Case | Result |
|---|---|
| Material returned from site | Kept for the project again |
| Stock in a project's own site store | Belongs to that project, unless bought for or released to another |
| Closed project | Holds nothing; its stock is free for all |
| Open release request | Blocks the final closing of either project |
| Money | None moves with a release. The project that uses the material pays when it is issued |
| Fabrication | Workshop orders follow the same rule. An approved loan between batches also writes the release |

**Not covered.** Stock moved between two general stores stays with the project in the first one. Stock counts, sales, fuel and plant repairs are not checked. Loans between batches that were approved while the setting was off have no release record.

**Where to look.** Stores & inventory has two new lists: "Stock kept for projects" and "Releases of project stock". The site material request shows how much is kept for others and has the button "Ask to use project stock". The help article on stores has two new lines in English and Arabic.

## Upgrade

Versions: operations 20.0.6.31.0, resources 20.0.1.53.4, core 20.0.2.36.15, fabrication 20.0.14.1.0. The upgrade moves the project account from posted supplier bills for stock to the site issues that used it. Amounts, ledger accounts, dates and project cost entries stay as they are. The project account's own entries move with it, so a project whose stock was billed but not yet issued shows less cost there after the upgrade, and the rest on issue. The Purchase setting stays off.

## Evidence

See the test log in [CONTINUATION.md](../manufacturing-pilot/CONTINUATION.md) and decisions D69 to D76 there. The code is in `addons/jakh_operations/models/project_stock.py`, `material_workflow.py`, `late_prices.py` and, for fabrication, `keeping.py`.
