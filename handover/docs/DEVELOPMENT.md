# Local development

Open the root folder in Claude Code and read CLAUDE.md. Run commands from this
folder unless stated otherwise. Local dependencies are separated from source.

## ERP checks

The relocated virtual environment, lean native source and reviewed RTL compiler
were verified together in this folder: **240 Python tests passed with zero
skips**, followed by all nine frontend suites including their native-source
branches. The logs are in `evidence/erp/`. These checks do not access a business
database or establish new deployment acceptance.

Run the following from the consolidated root. Keep both environment variables
set for the Python and frontend checks:

```sh
cd erp
export JAKH_NATIVE_SOURCE=../.local-tools/native-source
export JAKH_RTLCSS=../.local-tools/rtlcss/node_modules/.bin/rtlcss
../.venv/bin/python -B -m unittest discover -s tests -p 'test_*.py'
node tests/test_navigation_frontend.mjs
node tests/test_dashboard_frontend.mjs
node tests/test_language_switch_frontend.mjs
node tests/test_routes_frontend.mjs
node tests/test_crm_guidance_frontend.mjs
node tests/test_designer_frontend.mjs
node tests/test_admin_identity_frontend.mjs
node tests/test_editor_spreadsheet_identity_frontend.mjs
node tests/test_ui_identity_frontend.mjs
node tests/test_meeting_recording_frontend.mjs
```

The reviewed RTLCSS 4.3.0 compiler is already installed in
`.local-tools/rtlcss/`. If rebuilding local tools after removing that generated
directory, run this once from the consolidated root; the destination must not
already exist:

```sh
.venv/bin/python -B erp/scripts/install_rtlcss.py \
  --destination "$PWD/.local-tools/rtlcss"
```

The installer verifies the bundled source/provenance, uses offline npm
installation and disables lifecycle scripts. Missing optional native tools
cause skips and should not be reported as acceptance. Native
business-database tests require a new, marked synthetic target; do not run them
on retained records or production. See docs/FRAMEWORK.md for offline source and
PostgreSQL tooling, rebuild commands and the Python base interpreter dependency.

## Website

```sh
cd /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/website
npm ci
npm run build
node --test tests/*.test.mjs scripts/*.test.mjs server/*.test.mjs
npm run dev -- --host 127.0.0.1
```

The Vite development preview runs locally. The production Node server is
`npm start` after build. Configure a private mail environment only when real
sending is intended; `server/.env.example` contains no credentials. Tests use
injected mail transports. Do not send a real enquiry solely for a regression.

## Gateway

After building the website, run:

```sh
cd /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/gateway
node build-routes.mjs
node --test build-routes.test.mjs
```

The candidate map is separate from the preserved published configuration.
Follow gateway/README.md for tests and the reference-only Compose file.
A new website release must retain assets used by currently cached pages,
validate route/cache/API boundaries and purge only the approved public URLs.

## Version control

Use Git inside erp/. Preserve existing uncommitted changes before creating a
new baseline. The website is an exact source snapshot with manifests and cleanup
provenance. There is no new umbrella Git remote. Review publication candidates
with the existing source safety checker; never add private recovery, dependencies,
archives, database files, environment secrets or logs to Git.
