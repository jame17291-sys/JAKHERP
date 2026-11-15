# Sandboxed PDF service

The three governed JAKH reports print through Chromium. In production, the
hardened ERP container cannot start Chromium's sandbox. It runs with
`--cap-drop ALL`, `no-new-privileges` and Docker's default seccomp profile.
The browser therefore runs in a separate container, and the code never uses
`--no-sandbox`.

| Piece | File |
|---|---|
| Renderer (shared) | `addons/jakh_operations/pdf_browser.py`: offline headless Chromium, sandbox on, one 45 s budget |
| Service | `addons/jakh_operations/pdf_service.py`: `POST /render`, `GET /health`; token required; at most 2 renders at once |
| ERP client | `addons/jakh_operations/models/pdf_renderer.py`: uses the service when `JAKH_PDF_SERVICE_URL` is set |
| Seccomp profile | `deploy/pdf/chromium-seccomp.json` |

The ERP keeps every permission check, the HTML sanitising, and the PDF
validation and merge. The service receives only sanitised, self-contained
documents. It holds no database credentials and no business data, and it
never logs document content.

## Container

It uses the same release image as the ERP, so Chromium and the Arabic fonts
are already present. Only the command differs.

```
docker run -d --name jakh-pdf --init \
  --user 101:101 --read-only --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  --cap-drop ALL --security-opt no-new-privileges \
  --security-opt seccomp=deploy/pdf/chromium-seccomp.json \
  --memory 1g --pids-limit 256 --shm-size 256m \
  --network jakh-pdf-net \
  -e HOME=/tmp -e XDG_CACHE_HOME=/tmp -e JAKH_PDF_SERVICE_PORT=8070 \
  -e JAKH_PDF_SERVICE_TOKEN_FILE=/run/control/pdf-token \
  -v <private token file>:/run/control/pdf-token:ro \
  --entrypoint /usr/local/bin/python <release image> -B /opt/jakh-runtime/addons/jakh_operations/pdf_service.py
```

- **Network:** `jakh-pdf-net` is created with `docker network create --internal`,
  so it has no route to the internet. The ERP container is attached to it too
  (`docker network connect --alias pdf jakh-pdf-net <erp>`). The ERP gets
  `JAKH_PDF_SERVICE_URL=http://pdf:8070/render` and
  `JAKH_PDF_SERVICE_TOKEN_FILE` pointing at the same token, mounted read-only.
- **Token:** at least 32 random characters, in a root-only file mounted
  read-only into both containers. The release tooling creates it. It never
  goes into Git, logs or chat.
- **Health:** `GET /health` returns `{"ok": true, "browser": true}`.
- **Processes (`--init`):** docker-init is PID 1 and reaps every process Chromium
  leaves behind. Each render stops the browser with its whole process group
  (`pdf_browser.stop_browser`); Chromium's crash handler starts its own session
  and exits by itself once the browser is gone, so someone must reap it. Without
  `--init` the service is PID 1 and reaps orphans itself (`pdf_service.reap_orphans`).
  On 15 November 2026 the live `jakh-pdf-r19` (no `--init`, older code) held 161
  zombies after 40 hours, 164 of its 256 tasks, and every governed PDF failed with
  HTTP 422 until the container was restarted. A refused render now logs its reason
  code (`render refused 422: chromium-start-failed (processes …, zombies …)`).
  Releases overlay the image but never recreate this container: to move it to
  `--init` and the running app's image, use `deploy/release/run_pdf_service_init.sh`
  (`handover/pdf-service-zombies-2026-11-15/README.md`).

## Seccomp profile

`chromium-seccomp.json` is Docker's default profile from moby `v27.3.1`
(`https://raw.githubusercontent.com/moby/moby/v27.3.1/profiles/seccomp/default.json`,
SHA-256 `9c1025c88ccaa517b648da571961838744ea2137f176bfe6a48b21294cae9c76`)
with one rule added.
- The added rule allows `clone`, `unshare`, `setns` and `chroot`.
- Chromium's user-namespace sandbox needs these calls. The default profile
  allows them only to containers holding `CAP_SYS_ADMIN` or `CAP_SYS_CHROOT`.
- The PDF container still has no capabilities. The kernel lets it create
  only unprivileged user namespaces.

## Host requirement

The host must allow unprivileged user namespaces:

```
cat /proc/sys/kernel/unprivileged_userns_clone   # 1, or absent
cat /proc/sys/user/max_user_namespaces           # greater than 0
cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns   # 1 on Ubuntu 24.04
```

The production VM is **Ubuntu 24.04** (observed 23 October 2026), where
AppArmor restricts unprivileged user namespaces for every process. That
restriction stays on. The reviewed profile `apparmor-jakh-pdf.txt` (Docker's
`docker-default` rules plus `userns`) allows them to the PDF container only:

- `sudo python3 deploy/release/release.py pdf-apparmor` checks its SHA-256,
  parse-checks it, installs it as `/etc/apparmor.d/jakh-pdf` (root, 0644, so it
  loads again after a reboot) and loads it in enforce mode. It refuses to
  overwrite a different profile of that name. No downtime.
- `rehearse` and `cutover` then start the PDF container with
  `--security-opt apparmor=jakh-pdf`, and refuse to start it on a restricting
  host until the profile is installed and loaded.
- Rolling a release back removes the PDF container, not the profile; an unused
  profile changes nothing else.

The CI `pdf-service` job runs on Ubuntu 24.04 with the restriction on, loads
the same profile and renders a bilingual PDF through the service under it.
