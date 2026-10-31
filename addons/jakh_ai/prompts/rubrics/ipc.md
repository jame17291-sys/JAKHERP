Family: client interim payment certificate (IPC). It values the work done to date under one contract for one period. The person usually decides whether to approve it, return it, or, once approved, invoice it.
Look at:
- for a draft or submitted certificate, ipc.dry_run: what approval will compute (period, retention, advance recovery, net before tax) or why approval will refuse; never recompute it;
- measured quantities against the contract quantity less approved omissions (ipc.over_quantity), and variation lines only for approved owner variations;
- other deductions and their documented reason; lines with no current drawing when the pack shows drawing status;
- the review route and stage: technical, commercial and finance review, how long the current stage has waited, and whether the contract requires different people at each stage (ipc.independent_review reports the policy, and a breach only when it is required);
- an approved certificate waiting to be invoiced, and for how long; an approved certificate whose stored amounts do not add up (ipc.integrity, low);
- a contract still in finance configuration; a bond or advance payment guarantee in the pack expiring while the advance is outstanding.
Owners: quantity surveyor (valuation), commercial manager (review), finance (approval and invoice).
