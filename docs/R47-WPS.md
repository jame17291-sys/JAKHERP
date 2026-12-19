# R47 company WPS files — UAE reference draft

This candidate adds offline files, beginning with **Al Ansari Exchange — UAE**.
It does not connect to a bank, transfer money, certify provider compatibility or
enable production WPS on any company automatically. No provider has accepted a
JAKH file yet. All acceptance records created by automated tests are synthetic
and rolled back.

## Where the client configures it

Open **People → Company WPS providers**, choose the company and select its provider.
The company form and Payroll form also have **WPS settings** buttons. HR Managers
and Finance reviewers can maintain these settings; Finance records provider
acceptance and generates production files. Ordinary employees cannot read the
settings or export files. Company rules apply to settings, payroll and files.

The default is **Not selected**. **Other provider — mapping pending** records the
client's choice but refuses export: other providers need their own reviewed
adapter. This first adapter is UAE/AED only; it is not Saudi WPS/Mudad support.

Enter the employer WPS ID, employer bank routing code and the provider's
specification/version reference. Confirm these identifiers with the provider;
do not reuse another employer's routing information. On each employee, enter
the labour ministry person ID, employee salary-agent routing code and the salary
account/payroll-card identifier before preparing payroll.

Payroll preparation freezes employee identifiers, account and dated pay inputs
on the payslip. Later employee edits do not silently redirect that payroll.
Existing posted payslips without this snapshot cannot be exported. Do not rewrite
historical slips to fill it: review the historical period separately; prepare
future periods with complete inputs using the normal approval process.

## Test and acceptance workflow

1. Prepare, independently approve and post payroll through the existing controls.
2. Select **Generate test WPS file**. Check the employee count, net total and
   account details through authorized payroll access. Test filenames begin
   `TEST_NOT_FOR_PAYMENT_`. These are test artifacts, not authorized salary files.
3. Send the file separately through the provider's agreed **test** channel. Ask
   whether that channel requires the canonical `.SIF` filename without the test
   prefix; do not upload a test file to a payment channel. Obtain confirmation of
   the record layout, identifiers, routing, dates, deductions/net-pay mapping and
   file naming. Use synthetic details only where the provider permits them.
4. A Finance reviewer selects that company's exact current test export, records
   the provider acceptance reference and dated response, then chooses **Record
   provider test acceptance**. Local checks do not qualify as provider acceptance.
5. Only then can Finance generate a production file for that company. Settings,
   specification, country or currency changes invalidate the acceptance. A new
   provider or mapping must pass its own test. The production export retains its
   acceptance evidence, reviewer, time, exact file hash and configuration hash.

Files are immutable and private to authorized reviewers of the selected company.
Repeated production generation returns the same file rather than creating another
salary instruction. A replacement after settings changes is blocked for manual
provider review. Reversing payroll blocks further exports; it does not recall a
previously downloaded or submitted bank file. Export/download never changes payroll
to paid. Submission, bank responses and payment reconciliation remain separate.

## Reference format and deliberate limits

Profile `al-ansari-uae-reference-1` is a conservative **reference draft**, not a
claim that another bank's guide is an Al Ansari specification:

- ASCII CSV with CRLF; one company per file, one unique EDR per employee and one
  final SCR. Identifiers retain leading zeros. Employer ID is 13 ASCII digits,
  employee ID 14, routing codes 9; account identifier is 1–23 uppercase ASCII
  letters/digits. UAE IBANs additionally require length and checksum validation.
- EDR contains person ID, employee-agent routing, account, inclusive pay start/end,
  calendar-day count, fixed transfer, variable transfer and unpaid calendar days.
  Dates must remain within the payroll month. SCR includes employer/routing,
  UAE-local creation date/time, `MMYYYY`, count, exact transfer total and AED.
- Current R47 preparation supports fixed basic and cash allowances less approved
  deductions. EDR fixed transfer equals **net fixed pay**, variable transfer is
  `0.00`; it must reconcile exactly to the posted payslip. For example, 6,000 basic
  + 1,200 fixed allowances − 300 approved deductions exports 6,900, not 7,200.
  The provider must explicitly accept this mapping. Variable-pay EVP layouts,
  half-pay cases, nonstandard IDs/accounts and unsupported mappings fail closed
  and require a separately reviewed profile revision. Do not invent wage components
  to make a file pass.
- Profile `al-ansari-uae-reference-2` (December 2026) is a draft revision for
  approved overtime (EDR variable transfer) and days paid in part. Each company
  chooses its profile; choosing another clears its provider acceptance. See
  [the profile 2 provider checklist](R47-WPS-PROFILE-2.md).
- Canonical filename is employer ID + `YYMMDDHHMMSS.SIF`. The configured profile
  version participates in acceptance fingerprints; change it when layout semantics
  change, then retest with the provider.

## Official source documents

- [Al Ansari WPS booklet, November 2025](https://alansariexchange.com/wp-content/uploads/2019/10/Updated%20WPS%20BOOKLET%20NOV-2025.pdf?_t=1764334060):
  the employer must use the format specified by Al Ansari and its authorized
  submission channels. Its public booklet is not a complete current technical schema.
- [Al Ansari WPS key facts](https://alansariexchange.com/wp-content/uploads/2019/10/Key%20Fact%20Statement%20-%20WPS%20-%20EN.pdf):
  employer registration and submission arrangements.
- [CBUAE UAEWPS overview](https://centralbank.ae/en/our-operations/payments-and-settlements/uae-wages-protection-system-uaewps):
  UAE system context.
- [Emirates Islamic salary-file creation guide](https://www.emiratesislamic.ae/-/media/ei/pdfs/Business-Online/Salary-and-utility-payments/EI_businessONLINE_Salary_WPS_File_Creation_User_Guide.pdf)
  and [Dubai Islamic Bank reference guide v1.1](https://www.dib.ae/docs/default-source/wps-guidelines/wps-file-format-reference-guide_v1-1.pdf):
  reference EDR/SCR structure, period, totals and naming only. Their bank routing
  codes and acceptance rules are **not** copied as Al Ansari defaults.

## Reproducing checks

Portable: `python -m unittest discover -s tests -p 'test_r47*py'` (requires polib).
Native: `python tests/rehearse_r47_wps.py --fixture-work PRIVATE_FIXTURE_WORK` with
the existing reviewed, stopped synthetic quarterly fixture receipt and native
dependencies. It makes fresh matched database/filestore copies, upgrades both,
checks retained markers, exercises two companies and access/acceptance controls,
rolls back all test business transactions and stops its databases. Never point it
at customer or demo data. No provider connection or payment test is performed.

Deploy this feature only in a newly built and reviewed protected R47 candidate.
Prior cloud-image, restart and rollback evidence does not cover changed WPS code.
Keep all author encryption/signing keys outside public image contexts. Do not
replace an existing accepted image, enrollment or source key during this build.
