# Independent check on the exact pinned Odoo nightly — 1 December 2026

A second session re-checked this branch at `2c88303` (release files pinned to `ae3e4f4`, unchanged since) after the
owner asked to "start option 1" (print standard documents through the sandboxed PDF service). Nothing here changes the
fix or the release steps in [README.md](README.md). **Not deployed; demo.jakh.net is unchanged.**

## Environment (synthetic, local)

| Piece | Value |
| --- | --- |
| Odoo source | the exact pinned nightly `odoo_20.0.20261012.tar.gz`, SHA-256 `53b2b33a…45018961` (matches `vendor.lock.json`), unpacked by `scripts/prepare_source.py` and assembled by `scripts/build_clean_runtime.py` |
| Python | 3.12.12 (Ubuntu's 3.12.3 is not usable: its `tokenize.untokenize` breaks doubled braces in f-strings, so `build_clean_runtime.py` produces a `SyntaxError` in the account sequence mixin; production is 3.12.14, CI uses the latest 3.12) |
| Database | PostgreSQL 16, new synthetic cluster via `scripts/native_staging.py prepare`; every module in `deploy/runtime-modules.json` installed with no error |
| Browser | Chrome for Testing 158 (`/opt/google/chrome/chrome`), sandbox on; `scripts/check_pdf_browser.py` passed under Odoo's memory cap |
| PDF service | `addons/jakh_operations/pdf_service.py` as its own non-root process with a token file; the ERP used `JAKH_PDF_SERVICE_URL` / `JAKH_PDF_SERVICE_TOKEN_FILE` as in production (`/health`: `{"ok": true, "browser": true}`) |
| RTL compiler | rtlcss 4.3.0 from `scripts/install_rtlcss.py`; Node must be on `PATH` (without it Arabic documents show "A css error occurred" — a setup error, reproduced and corrected here; production has Node) |

## Results

| Check | Result |
| --- | --- |
| Engine chosen for a quotation; web client status (`/report/get_pdf_engine_state`) | `jakh_chromium`; `ok` (no "Unable to find the PDF engine" notice) |
| Quotation EN; quotation AR; English quotation for an Arabic-named client | valid PDFs, 1 page each; Arabic right-to-left with Arabic labels and page number; the English one stays left-to-right |
| 46-line quotation | 4 pages, letterhead on every page, "Page 4 / 4", totals at the end |
| Pro forma EN and AR (`sale.action_report_pro_forma_invoice`) | valid PDFs, 1 page each |
| Two quotations printed together | 2 pages |
| Posted invoices EN and AR (`account.account_invoices`, UAE company) | valid PDFs; the Arabic one is the GCC "فاتورة ضريبية مبسطة" layout |
| Delivery slip, purchase order | valid PDFs |
| "Send PRO FORMA Invoice" and "Send" (mail composer, as the buttons do) | attachments `PRO FORMA - S…pdf` and `Quotation - S…pdf` created |
| Signed-in `/report/pdf/sale.report_saleorder/<id>` and the pro forma report | 200 `application/pdf` |
| Customer portal `/my/orders/<id>?access_token=…&report_type=pdf&download=true`, signed out | 200 `application/pdf`; wrong token 303, no PDF |
| Real web client (Chromium, 1440 px): quotation form → **Download** | downloaded `Quotation - S….pdf` (valid PDF); no notification, no console error |
| Native tests: `native_staging.py test --modules jakh_operations,jakh_portal` | **0 failed, 0 error(s) of 701 tests** (operations 455, portal 84, and the dependent addons updated with them); all 11 `TestJakhOfflinePdf` tests ran with the real browser |
| Portable tests (`python -B -m unittest discover -s tests`) | 1136 run; the same 38 failures/errors as on `main` `62dc109` (1132 run there), none new; they are in historical release-controller tests (`test_public_*`) |

Visual review of the rendered pages (EN/AR quotation, Arabic invoice, pro forma, the 46-line pages): letterhead,
addresses, line table, totals and footer are laid out as in the native print preview.

## Observations (no blocker)

- Arabic glyphs print in DejaVu Sans: `FONT_FALLBACK` lists `"Noto Sans","DejaVu Sans","Noto Sans Arabic"`, and Noto
  Sans has no Arabic, so DejaVu is chosen before Noto Sans Arabic. Swapping the last two would print Arabic in Noto Sans
  Arabic. Cosmetic; changing it now would change the pinned release file, so leave it for a later release.
- The rollout's rehearsal lays out a real demo quotation and the promotion checks the service's `/health`, but neither
  prints a PDF through the service on the VM. The owner's checks after Step 4 (Print in EN/AR, portal Download on a
  phone) are therefore the real end-to-end proof; keep them.
- GitHub Actions now starts jobs again; the website/gateway, source-check, native-regression and flat-base (classic)
  jobs fail on `main` as well, independently of this branch (stale `gateway/marketing-routes.conf`, the 38 historical
  tests above). That is a separate clean-up.

Not checked: the live VM, the live demo data and company layout, the Training Library overlays on the live server.
