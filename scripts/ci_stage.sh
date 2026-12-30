#!/bin/bash
# One stage of a CI job: its output in the log, and how it ended as an annotation on the run.
set -uo pipefail
name=$1; shift
mkdir -p work
started=$SECONDS
"$@" 2>&1 | tee work/stage.log
status=${PIPESTATUS[0]}
kind=$([ "$status" = 0 ] && echo notice || echo error)
tail -n "$([ "$status" = 0 ] && echo 60 || echo 45)" work/stage.log | tail -c 30000 | python3 -c '
import sys
text = sys.stdin.read().replace("%", "%25").replace("\r", "").replace("\n", "%0A")
print("::%s title=%s::%s" % (sys.argv[1], sys.argv[2], text))' "$kind" "$name ($((SECONDS - started)) s)"
exit "$status"
