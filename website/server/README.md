# Enquiry delivery backend

The form posts JSON to `POST /api/enquiries`. Mail is sent by this Node backend;
the destination and SMTP credentials never belong in client code, HTML, `mailto:`
links, public files, Vite configuration values prefixed with `VITE_`, or `dist/`.
No messages are stored locally. No SMTP messages were sent during development tests.

## Configuration still required before accepting enquiries

Provision these variables privately through the deployment's secret manager or
service environment outside the checkout. Do not paste credentials into chat.

| Variable | Required value |
| --- | --- |
| `PUBLIC_ORIGIN` | Exact public origin, such as `https://example.com`, with no trailing slash or path |
| `ENQUIRY_RECIPIENT` | The owner's chosen destination mailbox, configured only on the server |
| `ENQUIRY_INTAKE_URL` | Gateway internal listener that saves enquiries in JAKH ERP (see `deploy/ENQUIRIES.md`); email becomes the fallback |
| `ENQUIRY_INTAKE_KEY` | Server-only bearer key (32+ characters); JAKH ERP stores only its SHA-256 |
| `CHAT_AI_ENABLED` | `true` only to enable the optional free AI; FAQ always works |
| `CLOUDFLARE_WORKERS_FREE` | `true` only after the operator verifies Workers Free without paid Workers or AI Gateway credits |
| `CLOUDFLARE_ACCOUNT_ID` / `CLOUDFLARE_AI_TOKEN` | Private account ID and a Workers AI token, never public assets |
| `CHAT_DAILY_LIMIT` | At most 30 AI answers/day. Provider quota is authoritative across restarts. No retries or paid fallback |
| `SMTP_HOST` | An approved SMTP provider's hostname |
| `SMTP_PORT` | Provider port; defaults to `587` |
| `SMTP_SECURE` | `true` for implicit TLS (usually port 465), `false` for mandatory STARTTLS (usually 587) |
| `SMTP_USER` | Provider-issued SMTP username |
| `SMTP_PASS` | Provider-issued SMTP password/app password |
| `SMTP_FROM` | A single sender mailbox verified by that provider; no display-name syntax |
| `BREVO_API_KEY` | Optional instead of `SMTP_HOST`/`USER`/`PASS`: a Brevo API key restricted to Transactional email; sends over HTTPS from `SMTP_FROM` (jakh.net is authenticated in Brevo) |
| `HOST` / `PORT` | Standalone listener; defaults to `127.0.0.1:4173` |
| `TRUST_PROXY_LOOPBACK` | Set `true` only for the local proxy configuration described below; default is false |
| `TRUST_PROXY_IP` | Optional one exact fixed proxy IP on a dedicated Docker network; no ranges, lists or hostnames. Default empty. The gateway must overwrite X-Forwarded-For. |

The receiving mailbox does not have to be the SMTP provider. The provider and its
verified sender must be selected, with any required DNS sender verification
completed. Missing configuration returns HTTP 503 with an explicit unsent message.
SMTP failures and rejected recipients return an error; the frontend must preserve
the visitor's input and show that error. Success means the SMTP server accepted
the recipient, rather than a guarantee of final inbox delivery.

Install the production dependency `nodemailer` through the project's package lock.
The standalone server is `node server/index.mjs`; it serves only `dist/client/`
alongside the enquiry endpoint. Build the frontend first. A static-only host or
the existing Sites worker does not run this Node backend: such a deployment needs
an explicitly configured backend route; otherwise the form must show unavailable.
Do not ship a fake-success fallback.

The server reads `dist/client/site-routes.json`, generated from the browser-safe
`scripts/site-routes.mjs` registry. It serves 36 canonical pages under `/en/` and
`/ar/`, redirects `/` to `/en/`, normalizes only declared equivalent aliases,
and returns a real 404 for unknown marketing paths. Enquiry responses carry
`X-Robots-Tag: noindex, nofollow`, including success and error responses.
Only exact canonical pages from the generated registry send
`Cache-Control: public, max-age=0, s-maxage=300, must-revalidate`. These pages
contain no personalized or authenticated content. The CDN may retain them for
five minutes; browsers must revalidate. Cloudflare HTML eligibility must match
the canonical English/Arabic pages, declared aliases, sitemap and robots paths from
`dist/client/site-routes.json`; respect origin cache and browser TTL directives. Purge
both exact public URLs after any landing HTML deployment. Stable assets retain
`no-cache`, hashed JS/CSS/fonts remain immutable, and enquiries stay `no-store`.

Pages, assets and the 404 send `PAGE_POLICY` as their content security policy: the site's
own files only, no inline script or style, and no framing. The four printable HTML downloads
send `DOWNLOAD_POLICY` instead: inline styles and no script of their own. Both allow one script
from elsewhere: Cloudflare Web Analytics' beacon (`CLOUDFLARE_ANALYTICS`), which Cloudflare adds
to HTML on its way to a browser and which reports to `/cdn-cgi/rum` or `cloudflareinsights.com`.
It is not in the build, so only a browser on the live site shows it. Every answer also
sends `X-Frame-Options: DENY`, a `Permissions-Policy` and
`Cross-Origin-Opener-Policy: same-origin`. The gateway adds HSTS, nosniff and the referrer
policy to every jakh.net answer, so the server does not repeat them.
`tests/security-headers.test.mjs` fails when a built page needs something the policy refuses.
A new external font, script, image or analytics service therefore needs a reviewed policy
change too.

## Vite development integration

Import `createEnquiryMiddleware` from `./server/enquiries.mjs` in `vite.config.mjs`,
and install it in a plugin's `configureServer(server)` hook with
`server.middlewares.use(createEnquiryMiddleware())`.

The local-development fallback accepts only an Origin equal to the request's HTTP
host. The production origin must be configured explicitly. No CORS permissions are
issued; absent, null and foreign browser origins are rejected.

Payload fields are `name` (2–100 characters), `email`, `company` (1–120),
`message` (10–3000), `type` (`demo` or `contact`), and `website` (an empty hidden
honeypot). The request must use `Content-Type: application/json`, with at most 8KiB
of UTF-8 JSON. Single-line fields reject control characters, including CR/LF. Mail
is plain text and never interprets visitor input as HTML or mail headers.

## Deployment assumptions

Keep the standalone listener private behind a TLS reverse proxy. Route
`/api/enquiries` to this Node service, preserving the public `Origin`; disable
request-body/access logging for this endpoint and do not log SMTP exceptions or
service environment values. Limit request bodies and timeouts at the proxy too.

On an SMTP exception the private service log emits a JSON
`enquiry_smtp_failure` event. Optional fields are restricted to fixed SMTP error
codes, fixed command names and an integer status from 100 to 599. The exception
message, server response text, envelope, addresses, credentials and visitor input
are never logged; unknown values are omitted. The public response remains generic.

Rate limiting defaults to five attempts per remote IP in 15 minutes, with bounded
memory. For a proxy connected through `127.0.0.1` or `::1` only,
`TRUST_PROXY_LOOPBACK=true` permits one validated `X-Forwarded-For` address. The
proxy must **overwrite** that header with the connecting client's IP, never trust
or append a visitor-supplied value. Non-loopback proxy headers are ignored. Do not
expose the Node listener publicly with proxy trust enabled. IPv6 mapped loopback
is also recognised. Multiple instances need a shared limiter or a gateway limit;
this limiter is process-local and resets on restart.

For a gateway in a different container, the gateway's dedicated network IP can
instead be set as `TRUST_PROXY_IP`. Only that exact source (including its IPv4
mapped IPv6 form) may supply one validated forwarded IP. Other sources ignore the
header. The website must not join the application's database network; the gateway
can join both networks while the website keeps a separate SMTP-enabled bridge.

Use a supported Node LTS runtime. Run `node --test server/*.test.mjs` for local,
injected-transport tests. Tests do not require credentials and never contact SMTP.
Configure the provider privately, then obtain a separately authorised real test
before claiming the deployed delivery path works.

## Visitor steps

`POST /api/steps` with `{"step":"tour_opened"}` (or `video_played`, `form_started`, `form_sent`) from this website's own
origin writes one line, `{"event":"visitor_step","step":"tour_opened"}`, to the private service log and answers 204.
Nothing about the visitor is read, logged or kept. One cap, 120 a minute for the whole site, limits a flood without
an address. `GET` lists the four names. `deploy/release/website_steps.py` turns the lines into weekly totals.
