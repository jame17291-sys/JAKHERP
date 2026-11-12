# Fresh matched backup before the R19 populated-demo rehearsal.
# Briefly pauses and restarts only the existing r14 ERP demo.
(
  set -e
  cd "$HOME/jakh-publish-dcwaWA/source"
  git fetch origin main
  JAKH_R19_BACKUP=$(mktemp)
  git show 8977c7aa114cccc67749cbfb8b52947da28305d1:deploy/release/demo_upgrade_backup.py > "$JAKH_R19_BACKUP"
  printf '%s  %s\n' 'cbd68bd244b0eebd2c1fbea7aa51ef4b735698aa93744fac932ef0cbb33a9920' "$JAKH_R19_BACKUP" | sha256sum --check -
  gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'sudo python3 -B - backup --preparation demo-20261109-r19-preparation --library-root /home/jame17291/.jakh-releases/website-20261104-r13/source/deploy/release' < "$JAKH_R19_BACKUP"
)
