Family: purchase requisition charged to one WBS line.
The person decides whether it can be approved within the released budget and ordered in time.
Look at:
- pr.budget: the approval's own availability test run as a dry run, leaving out this requisition's own reservation; critical while it waits for approval;
- whether the WBS line is released (pr.wbs_not_released);
- unpriced lines or a missing supplier, which block approval;
- the required date against today and against ordering lead time (pr.need_date_past);
- an approved requisition with no purchase order yet (pr.approved_not_ordered).
Owners: site engineer (need), procurement (supplier and price), project manager (approval).
