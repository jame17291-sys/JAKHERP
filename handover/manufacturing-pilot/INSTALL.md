# Install the ERP with the fabrication workshop

This package is the full build context of the ERP image for customers who chose fabrication. It was prepared and tested
on one local computer. It has not been deployed, and it is not a release until the owner approves it.

The normal customer route stays as it is: an approved commit on `main`, built by `deploy/release/customer_image.py` with a
new customer release identity. Use this package to review exactly what that image must contain, or to build a staging image.

## 1. Check the package

Compare the archive with the number you received separately, then check every file inside it.

```bash
sha256sum --check jakh-erp-fabrication-*.tar.gz.sha256
```

```bash
tar -xzf jakh-erp-fabrication-*.tar.gz
```

```bash
cd jakh-erp-fabrication-*/ && sha256sum --check --quiet SHA256SUMS
```

`PACKAGE.json` names the addon versions, the engine archive with its checksum, and the eleven modules that this edition adds
to the standard one.

## 2. Build the image

Run this on a Linux Docker host. The build downloads the engine archive and refuses it if the checksum differs.

```bash
docker build --platform linux/amd64 --file deploy/Dockerfile --tag jakh-erp-fabrication:staging .
```

The build ends with a dependency check. A failed check stops it.

## 3. New customer

1. Create four private secret files and the settings that `deploy/compose.yaml` names. Use one Compose project, one database
   and one file volume for each customer.
2. Start the database, then run the first setup once: `docker compose run --rm app init`. It refuses a database that already
   has tables.
3. Start the service and sign in as the owner.
4. Continue with section 5.

## 4. Existing customer

Never try this first on the live database.

1. Take a matched backup: the database and its file store from the same moment.
2. Restore both into a new, isolated project with outgoing mail off.
3. In that copy, stop the web service and run the installation offline with the new image:
   `python -m jakh_erp -c <configuration> -d <database> -i jakh_manufacturing --no-http --stop-after-init`.
4. Compare record counts and balances with the original. Sign in with one real person for each designation.
5. Repeat on the live system in an agreed window, with a fresh matched backup and the old image kept.

The installation adds modules, menus and two designations. It does not change existing projects, stock or postings.
People whose designation was edited by hand keep their edited rights. Review them under **Users & Access**.

## 5. Set up fabrication

| What | Who decides |
|---|---|
| Workshop location, work centres, their hourly cost and working hours | Production manager and Finance |
| Costing by average cost or first in, first out, with automatic valuation, on every material and product | Finance |
| Fabrication accounts, the correction limit and who bears lost production | Finance |
| Designations: Production Manager, Production Operator, Quality, Stores | Owner |
| Drawing revisions, tolerances and measured limits | The customer's engineers |
| Waste carriers and their permits | HSE |

The AED 200 labour and AED 100 overhead in the examples are test figures. Replace them with real rates.

## 6. Accept it before use

Run one small batch from request to site with real people: approval by a second manager, component inspection, production,
one rejected unit with its replacement, release, site issue, installation and acceptance. Then open **Fabrication cost
check** and confirm that every row says it matches.

## 7. Go back

- Before any fabrication record exists: restore the matched backup and start the old image.
- After fabrication records exist: do not uninstall the module, because that deletes its history. Stop using its menus,
  keep the image, and ask for a corrected package.
- The old image cannot open a database that this one upgraded. Always pair an image with its own backup.

## Not covered

Tax and e-invoicing, payroll law, engineering limits and load on your server need their own checks. Speed was measured on
one computer without a network. See the figures in `handover/manufacturing-pilot/CONTINUATION.md` of the source.
