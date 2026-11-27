#!/usr/bin/env bash
# VM only, as root (run through systemd-run by the owner command). 27 November 2026.
# Owner chose to retire the older of the two R47 rollback points ("option 2"). Removes the STOPPED
# project-company demo container and that image's tags. The live document-control demo and its newest
# rollback (onboarding) stay. Volumes and release folders are not touched.
set -uo pipefail
stop() { echo "STOPPED before any change: $1"; exit 1; }
[[ "$(hostname)" == instance-20261015-185136 ]] || stop 'this runs only on the JAKH server.'
[[ $EUID -eq 0 ]] || stop 'it needs sudo.'
LIVE=jakh-demo-r47-document-control-live ROLLBACK=jakh-demo-r47-onboarding-live OLD=jakh-demo-r47-project-company-live
[[ "$(docker inspect -f '{{.State.Running}} {{.Image}}' "$LIVE" 2>/dev/null)" == "true sha256:e91d4725ef6a"* ]] \
  || stop "the live demo is no longer $LIVE on image e91d4725ef6a; return this line."
[[ "$(docker inspect -f '{{.State.Running}} {{.Image}}' "$ROLLBACK" 2>/dev/null)" == "false sha256:285686f952ef"* ]] \
  || stop "the newest rollback $ROLLBACK is not stopped on image 285686f952ef; return this line."
[[ "$(docker inspect -f '{{.State.Running}} {{.Image}}' "$OLD" 2>/dev/null)" == "false sha256:7082bb4d5702"* ]] \
  || stop "$OLD is not stopped on image 7082bb4d5702; return this line."
grep -rqsF -- "$OLD" /etc/systemd/system /etc/cron.d /etc/crontab && stop "a service or timer names $OLD; return this line."
echo "before: $(df -h / | tail -1)"
echo "unique size of image 7082bb4d5702: $(docker system df -v 2>/dev/null | awk '$3 ~ /^7082bb4d5702/ {print $(NF-1)}' | head -1)"
docker rm "$OLD" >/dev/null && echo "removed stopped container $OLD"
if docker ps -aq | xargs -r docker inspect -f '{{.Image}}' | grep -q '^sha256:7082bb4d5702'; then
  echo "KEPT image 7082bb4d5702: another container still uses it"
else
  tags=$(docker image inspect -f '{{join .RepoTags " "}}' 7082bb4d5702)
  docker rmi $tags >/dev/null 2>&1 && echo "removed image 7082bb4d5702 ($tags)" || echo "KEPT image 7082bb4d5702: removal refused"
fi
echo "after: $(df -h / | tail -1)"
echo 'Finished. Return the result.'
