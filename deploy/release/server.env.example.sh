# Copy to ~/.jakh-demo-release/server.env in Cloud Shell (chmod 600) and fill in the demo server.
# That copy stays in Cloud Shell and is never committed: the repository is public.
# Read by deploy/release/run_demo_release.sh and by every RUNBOOK.md that
# scripts/make_release_package.py writes. Each refuses to start while a value is missing.
JAKH_DEMO_VM=<account>@<instance>
JAKH_DEMO_ZONE=<zone>
JAKH_DEMO_PROJECT=<project>
