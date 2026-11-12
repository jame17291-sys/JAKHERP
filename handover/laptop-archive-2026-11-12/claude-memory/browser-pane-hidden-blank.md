---
name: browser-pane-hidden-blank
description: JAKH pages render blank in the in-app browser when the pane is hidden; show the pane before browser checks
metadata:
  node_type: memory
  type: feedback
  originSessionId: 0da69caa-06ca-4f7a-b53b-406faed202bc
  modified: 2026-10-30T19:01:22.243Z
---

When the in-app Browser pane is hidden, JAKH ERP (Owl) pages load their scripts but never mount:
the body stays empty and no console error appears. It looks like a boot failure but is only the
background page not running animation frames. Before browser verification, call
`mcp__ccd_view__show_pane` with pane "preview" and use the tab that `tabs_context` reports as active.

**Why:** on 30 Oct 2026 this cost a long false investigation of a "blank home page" on nr25.
**How to apply:** if a JAKH page is blank with no errors, check `tabs_context` ("pane is currently
hidden") first. Also: after changing SCSS/JS, restart the preview server (asset bundles are cached
until restart), and clear sessionStorage if an action shows stale help/domain after an upgrade.
Related: [[release-command-handoff]].
