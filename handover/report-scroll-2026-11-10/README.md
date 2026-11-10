# Report hub scrolling — 10 November 2026

The owner reported that demo action-873 cuts off the report cards. The signed-in
live browser reproduced the issue: .jakh-area.jakh-hub.o_action is a native flex
column with overflow:hidden despite content much taller than its viewport. The
report data was loaded (78 cards in 13 sections), but the root could not scroll.
Native action selectors overrode the shorter custom .jakh-area rule.

Core 20.0.2.27.0 adds scoped native-action selectors for JAKH home/area pages
(the report hub shares jakh-area). They use block flow, a constrained 100% height,
zero minimum dimensions, vertical scrolling and stable visible scrollbars. Native
forms/lists and the page body are not globally restyled. Existing responsive card
layout, filtering, report actions, menus and permissions remain unchanged.

A temporary DevTools stylesheet tested these same properties against the actual
signed-in public report DOM. Desktop scrolling reached all 78 cards through the
last System and governance section. At a 390 px viewport, a temporary RTL direction
test retained one card column, no horizontal overflow, and reached the final
section. This was a geometry/direction test, not a claim of Arabic content review.
The temporary stylesheet and device override were removed, and the agent-created
test tab was closed. The server was not changed by browser testing. A screenshot
of the corrected browser preview was saved in the chat's user-facing outputs.

Seven compiled scrolling tests, six tests using the actual reviewed native RTL
compiler, 54 portable publication tests, navigation (50 assertions) and handbook
frontend checks pass. See verification.json. The prior hierarchy-index model
correction and its 14 native tests remain unchanged except the source version.

## Combined R22 hosted package

Use the latest pinned deploy/release/run_public_form_navigation.sh. It includes
all previous form, grouping and menu-index corrections plus this stylesheet.
Twenty-six product files and 12 control files are transported with checked hashes.
It accepts the exact R19 parent, completed R20 form update, or exact completed R21
update from f7e0dbf776f5e2f7df48d702a063af59554a6e5f, including matching private
receipt, source, immutable image, original guard recipe, module versions and
nightly golden. Unknown/incomplete updates and concurrent maintenance are refused.

The new app/release is jakh-demo-r22-live / jakh-demo-20261110-r22. Existing safety
checks remain: isolated fresh physical-copy upgrade, exact user action visibility,
menu index consistency, original business/Studio/credential protection, matched
cloud-verified final recovery pair, governed PDFs, bounded response-time guard,
HTTP/websocket and daily/nightly restore tests before public routing. Progress
streams from the VM journal. Do not start a second copy after SSH loss.

**Hosted R22 is pending owner-run execution and its final receipt.** Last confirmed
public release remains R19; the owner supplied the older menu-review result rather
than an R21 publication receipt. The controller can safely identify either known
completed parent without assuming that prior publication happened. Direct agent
SSH was rejected by automatic approval review, so VM execution remains owner-run.
