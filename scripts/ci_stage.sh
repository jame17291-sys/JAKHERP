#!/bin/bash
# One stage of a CI job: its output in the log, and how it ended as annotations on the run (GitHub cuts
# each off at 4 KB and keeps ten, so the end of a longer output is spread over several).
set -uo pipefail
name=$1; shift
mkdir -p work
started=$SECONDS
"$@" 2>&1 | tee work/stage.log
status=${PIPESTATUS[0]}
kind=$([ "$status" = 0 ] && echo notice || echo error)
python3 - "$kind" "$name ($((SECONDS - started)) s)" <<'PY'
import sys
parts = ['']
for line in open('work/stage.log', errors='replace').read().splitlines()[-60:]:
    if parts[-1] and len(parts[-1]) + len(line) > 3500:
        parts.append('')
    parts[-1] += line[:3500] + '\n'
for number, part in enumerate(parts[-8:], 1):
    text = part.rstrip().replace('%', '%25').replace('\r', '').replace('\n', '%0A')
    print('::%s title=%s %d::%s' % (sys.argv[1], sys.argv[2], number, text or 'no output'))
PY
exit "$status"
