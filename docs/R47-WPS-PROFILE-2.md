# WPS file profile 2 — provider test checklist

Profile `al-ansari-uae-reference-2` is a **draft**. No provider has accepted it.
Nothing in JAKH sends a file anywhere: a person sends the test file through the
provider's agreed test channel. Profile `al-ansari-uae-reference-1` is unchanged
and stays the default.

## What profile 2 changes

| Case | Profile 1 | Profile 2 |
|---|---|---|
| Approved overtime on the payslip | Refused | EDR variable transfer = overtime; fixed transfer = net pay − overtime |
| Days paid in part (half-pay sick leave, half days) | Refused | Allowed; the reduction is in the fixed transfer |
| Whole unpaid days | EDR leave column | EDR leave column (unchanged) |
| Variable pay breakdown records (EVP) | None | None |
| Records, field order, file name, SCR | — | Unchanged from profile 1 |

The lines must still reconcile to the posted payslip: basic + allowances +
variable = gross, and gross − deductions = net. Deductions larger than the fixed
pay are refused.

## Before the test

1. People → Company WPS providers: choose **Reference draft 2** for the company.
   Any earlier provider acceptance stops counting at once; production files are
   refused until step 6.
2. Post a payroll month through the normal controls: one HR manager prepares,
   a second approves, Finance posts.
3. Generate the **test** WPS file. Its name starts `TEST_NOT_FOR_PAYMENT_`.

To show the layout before a real month exists, `scripts/wps_profile2_samples.py
--out FOLDER` writes three synthetic files (overtime, a half-pay day, unpaid
days) with made-up identifiers. Use them only where the provider allows
synthetic data.

## Questions for the provider

- Is the variable transfer the right place for overtime, with nothing else in it?
- Are EVP (variable pay breakdown) records required with a variable transfer?
- For a month with half-pay days, is a lower fixed transfer with no leave days
  accepted, or must those days be reported, and how?
- Is the leave column whole unpaid days only?
- Does the test channel need the `.SIF` name without the test prefix?

## After the test

4. Record the provider's written answers and the date.
5. Finance selects the exact test export, enters the provider's acceptance
   reference and response, and records the acceptance.
6. Only then can Finance generate production files with profile 2.

If the provider asks for any change to the layout or its meaning, that is a new
profile version and a new test. Do not edit amounts or invent components to
make a file pass.
