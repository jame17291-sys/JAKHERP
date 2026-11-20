# Primavera P6 EPPM schedule snapshot

JAKH can prepare an XML input for its existing Schedule Import workflow from the
P6 EPPM Release 26 REST endpoints. The tool is a release candidate. It has been
tested with synthetic Oracle responses and requires acceptance on an authorized
P6 EPPM test project before customer use.

Use the customer-approved P6 endpoint with a short-lived OAuth access token for
a read-only user scoped to the selected project. Keep the token in an owner-only
file outside the checkout. Run the tool from the customer's authorized
environment into a private directory.

```sh
python scripts/p6_schedule_snapshot.py \
  --base-url https://p6.example.invalid/p6ws/restapi \
  --token-file /private/p6-read-token \
  --project-object-id 7 --project-code QA-PROJECT \
  --expected-wbs 4 --expected-activities 320 --expected-relationships 290 \
  --output /private/qa-project.xml
```

The counts must come from the customer's reviewed test-project inventory.
Count all returned activities, WBS rows and relationships with successors in
the chosen project. Use a stable P6 project while collecting the snapshot.
The tool checks the project identity and rereads the project header after
fetching the data. It refuses an incomplete count, foreign WBS or activity,
cross-project predecessor, or changed project header. These checks do not
establish a transactional snapshot across the four Oracle endpoints.

In the test copy of JAKH, select the corresponding JAKH project in Schedule
Import and choose **Check file**. Review the WBS mapping, activity count,
registered dates, progress, milestone and predecessor results. Use a complete
snapshot because applying a schedule import can archive activities missing
from the new file. The current JAKH importer displays schedule dates and
uses its existing eight-hour day convention for duration, float and lag.
Compare Oracle's returned units, data date and calendars on the test project.

This checkpoint covers P6 EPPM schedule retrieval and reviewed manual import.
Approved outbound progress, cost reconciliation, Primavera Cloud, Unifier and
BIM-linked 4D playback each require separate implementation and acceptance.

[Oracle OAuth guide](https://docs.oracle.com/en/industries/construction-engineering/primavera-p6-project/26/rest-api/D99930.html),
[Project](https://docs.oracle.com/en/industries/construction-engineering/primavera-p6-project/26/rest-api/op-project-get.html),
[WBS](https://docs.oracle.com/en/industries/construction-engineering/primavera-p6-project/26/rest-api/op-wbs-get.html),
[Activity](https://docs.oracle.com/en/industries/construction-engineering/primavera-p6-project/26/rest-api/op-activity-get.html),
and [Relationship](https://docs.oracle.com/en/industries/construction-engineering/primavera-p6-project/26/rest-api/op-relationship-get.html).
