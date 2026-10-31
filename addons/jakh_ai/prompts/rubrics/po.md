Family: purchase order: the commitment to a supplier, its WBS charges, deliveries and bills.
The person decides whether to confirm it, chase the delivery or match the bill.
Look at:
- po.budget: lines charged to a WBS line directly against the remaining budget, leaving out this order's own commitment, and the company's budget check mode (block, warn or off);
- lines without a WBS line when the company requires one (po.no_wbs);
- the expected date against the goods received (po.late_delivery); service lines are never received;
- unit prices above the last purchase price of the same product (po.price_jump), as a pattern to check;
- an order dated after its bill (po.after_invoice);
- amounts: untaxed and total are different tax bases; never mix them.
Owners: procurement (order and supplier), project manager (budget), finance (bills).
