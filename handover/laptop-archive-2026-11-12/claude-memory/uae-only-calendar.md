---
name: uae-only-calendar
description: "JAKH demo/HR data must follow the UAE calendar only; public holidays come from official online announcements, never other countries"
metadata:
  node_type: memory
  type: feedback
  originSessionId: e3eb3b48-6ca2-4864-b4ec-6256029c4dd0
  modified: 2026-10-22T07:50:43.669Z
---

JAKH ERP data (demo seeds, HR time off, attendance, timesheets, dated documents) must reflect the UAE calendar year:
Jan–Dec leave years, the UAE Sat–Sun weekend (sites also work Saturday), and the official UAE private-sector public
holidays. Look the holiday dates up online (MoHRE announcements, Cabinet Resolution No. 27 of 2024, u.ae) and never
calculate Islamic dates. Do not add any other country to the logic: no upstream per-country CSVs, no generic
`holidays` package, no other countries' data.

**Why:** the owner said so on 22 Oct 2026 ("make sure the data reflect UAE calendar year … get info online, do not add
any other countries into your logic"). JAKH is a UAE contractor product.

**How to apply:** the reviewed list lives in `erp/scripts/uae_calendar.py` (covered through a stated end date). Before
seeding past that date, add the newly announced MoHRE dates. National Day 2026 was still unannounced on 22 Oct 2026.
