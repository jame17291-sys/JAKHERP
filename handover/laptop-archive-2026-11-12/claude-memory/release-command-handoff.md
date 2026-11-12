---
name: release-command-handoff
description: How to hand production commands to the owner (Mac vs Cloud Shell vs VM) so they run in the right terminal
metadata:
  node_type: memory
  type: feedback
  originSessionId: aeecd260-47ed-4fb6-a83d-fc5aab0c4e89
  modified: 2026-10-30T20:00:00.000Z
---

When giving the owner commands for a release, label every block with the terminal and the prompt it must show (`jameelkhabaze@Mac`, `jame17291@cloudshell`, `jame17291@instance-20261015-185136`), keep one command per place where possible, and make the VM side verify itself (e.g. extract to a temp dir, check the exact commit, only then move into place) instead of relying on hash comparisons by hand. Run long stages with `sudo nohup setsid … &` plus a `while pgrep …; do sleep 20; done` waiter.

**Why:** during the r5 release (22-23 Oct 2026) Mac steps were run in Cloud Shell and Cloud Shell steps on the VM several times; `gcloud` is not installed on the Mac; the private repo cannot be cloned in Cloud Shell without GitHub sign-in, so source travels Mac → Cloud Shell upload → `gcloud compute ssh … < ship.tar.gz`.

On 23 Oct 2026 (demo split) the owner also typed a VM command into the Claude Code app's own `!` shell, which runs on the Mac. Say plainly that these commands run in Cloud Shell or on the VM, never in this app's terminal, and that outputs are pasted as text.

On 24 Oct 2026 (r8) "run the `gcloud compute ssh … < ship.tar.gz` line it prints" was skipped: the owner ran the plain interactive `gcloud compute ssh` next to it, and every VM stage then failed with "No such file" (only the paused reset timer changed). Spell out the send command itself as its own block, and start the VM steps with a check that chains with `&&` and prints the shipped commit (`test -f "$R" && git -C …/source log --oneline -1`). After an aborted run, hand over the next part with a checkpoint (paste after `rehearse`) before the cut-over.

On 25 Oct 2026 (r10) the owner ran every code block in order, including the rollback command given "only if something goes wrong" after the steps: r10 was rolled back after passing, and a second cut-over needed manual clean-up. Never put rollback or other emergency commands in a runnable code block next to the steps; describe them in prose (or give them only when needed). The same night VM blocks were run in Cloud Shell twice and Cloud Shell blocks on the VM; consider starting each VM block with a hostname check (`test "$(hostname)" = instance-20261015-185136 &&`) so it refuses in the wrong place.

On 30 Oct 2026 (website R12) the owner was still logged in to the VM from the ERP release and ran the Cloud Shell blocks there: `~/jakherp-r6` missing, and the VM's gcloud generated a stray SSH key before failing on scopes. Guard Cloud Shell blocks too, with `[ "$(hostname)" != instance-20261015-185136 ] &&`, and when a release follows another in the same session, tell the owner to `exit` the VM first.

**How to apply:** any time production steps are handed over; see [[uae-only-calendar]] for demo-data date rules.
