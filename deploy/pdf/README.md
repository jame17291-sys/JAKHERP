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
docker run -d --name jakh-pdf \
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

The host must allow unprivileged user namespaces. Check this on the VM
(Debian 12 enables them by default):

```
cat /proc/sys/kernel/unprivileged_userns_clone   # 1 (Debian)
cat /proc/sys/user/max_user_namespaces           # greater than 0
```

Ubuntu 24.04 also restricts them through AppArmor
(`kernel.apparmor_restrict_unprivileged_userns`). The CI job turns that off
on its runner to match the Debian production host.
