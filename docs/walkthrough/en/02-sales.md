# Sales, tenders and estimates

[All chapters](README.md)

<a id="crm"></a>
## Opportunities, tenders and clarifications

**What it is for.** Use the opportunity and tender registers to preserve the invitation, client, bid decision and commercial history before an awarded project exists. Clarifications are questions and answers linked to the tender, not approved scope changes on an existing contract.

### Steps

1. Record the client, responsible salesperson or tender owner, expected value and tender deadline.
2. Record the bid/no-bid decision with its reason and supporting invitation or tender documents.
3. Add each clarification with its number, direction, specification reference and question. Record the response, response date and addendum when received.
4. Create or link the tender study. Keep the estimate, bid submission, negotiation and award stages distinct.
5. Assign the next activity to a named owner and date. Close it with the actual outcome; move lost opportunities to the appropriate lost stage and reason.

### Screens

<img src="../../../addons/jakh_core/static/documentation/pipeline-en.webp" alt="Opportunities by stage." width="900">

*Opportunities by stage.*<br>Menu: **Sales & tenders > CRM & opportunities > Sales > My pipeline**. Shown for: Tendering Manager.

### Check this

- A clarification changing quantities or specifications must be reflected in the reviewed estimate revision; an answered question does not automatically alter the BOQ.
- Sales teams, members and tags organise responsibility and reporting. They do not replace company/project access rules.
- Lead enrichment and mining need separately configured services and permissions; the presence of a menu is not evidence of a live service.

### Words used

- Expected revenue is a sales forecast, not posted income.
- Deadline is the tender cut-off, separate from the date of the next activity.
- Addendum identifies the client’s tender revision.
- Won/lost describes the opportunity; a project and contract still require the handover workflow.

<a id="estimate"></a>
## BOQ intake, estimating and award handover

**What it is for.** A tender study builds a cost and selling baseline from quantities, resource costs, indirect allocations, overhead and profit. Approval freezes its business basis. Award handover creates linked sales, project, WBS and contract records rather than a second independent budget.

### Steps

1. Create a draft study for the correct company, client and currency. Define buildings or zones when quantities vary by location.
2. For workbook intake, attach XLSX or CSV sources, select the sheet and header row, map columns and choose permitted product/cost-code defaults.
3. Preview the import. Resolve missing units, duplicate codes, ambiguous headers, invalid numbers and reconciliation differences before reviewing it.
4. Review and confirm the parsed rows, then commit them to the draft study. Import preview is not approval of the study.
5. Build direct unit costs from material, labour, equipment and subcontract resources. Review quantities, indirect allocation and the separate overhead/profit basis.
6. Submit for review, approve and freeze through the available approval route. Use the award handover once, then follow the generated links to project, quotation and contract.

### Screens

<img src="../../../addons/jakh_core/static/documentation/tenders-en.webp" alt="Tenders with their dates and their result." width="900">

*Tenders with their dates and their result.*<br>Menu: **Sales & tenders > Tender & estimating > Tender register**. Shown for: Tendering Manager.

<img src="../../../addons/jakh_core/static/documentation/estimates-en.webp" alt="BOQ estimates with cost and selling price." width="900">

*BOQ estimates with cost and selling price.*<br>Menu: **Sales & tenders > Tender & estimating > BOQ estimates**. Shown for: Tendering Manager.

### Check this

- Correct the source or mapping and preview again when totals disagree; do not type a matching total to conceal an import difference.
- Frozen estimates and awarded source lines are retained. Use the controlled change/revision process for subsequent scope changes.
- Creating a quotation does not by itself post revenue or collect cash. Confirm the generated project setup and release its WBS before charging execution costs.

### Words used

- Quantity × direct unit cost gives direct cost before allocated indirect costs.
- Cost budget and selling value are separate measures.
- Preview, Reviewed and Committed describe workbook intake; Draft, Submitted and Approved describe the study itself.
- A location quantity adjustment must reconcile to the approved total rather than create duplicate scope.

<a id="pdf-estimate-evidence"></a>
## PDF evidence and guided estimate intake

**What it is for.** Supporting PDFs preserve scope and mapping evidence beside the reviewed BOQ workbook intake. Page-referenced text helps the estimator inspect terms and resolve questions; it is not automatic OCR, a priced BOQ or an approved contract.

### Steps

1. Create or open a draft Reviewed BOQ intake linked to the intended estimate and company.
2. In Read and reference the source documents, attach a PDF and describe the scope or mapping question it supports. Save the source record.
3. Choose Read PDF evidence. JAKH accepts an unlocked PDF with a text layer, up to 20 MiB, 60 pages and 50,000 extracted characters. Scans need a separately reviewed transcription.
4. Review the extracted page references against the original PDF. The original bytes and SHA-256 remain the evidence; extraction does not resolve contract interpretation.
5. Use the existing BOQ workbook template or CSV structure to prepare quantities, units and rates. Use the existing English/Arabic heading detection and column mapping. Resolve product references, cost codes, formulas and expected totals.
6. Preview and reconcile all structured files. Supporting document bytes and the mapping question participate in the review fingerprint. Source documents freeze when the intake leaves Draft.
7. Confirm the reviewed intake and add its reviewed rows to the draft BOQ through the existing action. Estimate approval and contract/project handover remain separate controlled steps.

### Screens

<img src="../../../addons/jakh_core/static/documentation/boq-intake-en.webp" alt="BOQ files that are checked before they become an estimate." width="900">

*BOQ files that are checked before they become an estimate.*<br>Menu: **Sales & tenders > Tender & estimating > BOQ workbook intake**. Shown for: Tendering Manager.

### Check this

- Extracting evidence never creates estimate lines, contracts, budgets or approvals.
- Reset the preview before replacing a PDF or changing its purpose. Never change committed source evidence.
- Technical users cannot use the financial source-extraction action without the required intake permissions.

### Words used

- Source fingerprint: hash of reviewed inputs used to detect changes before commit.
- Page reference: location of the supporting text, not proof of interpretation or approval.
- Structured intake: reviewed workbook/CSV rows validated by the original BOQ controls.
- Unresolved mapping question: the scope, unit, quantity or rate issue a person must resolve against the original source before approval.

<a id="sales"></a>
## Quotations, sales orders and document templates

**What it is for.** Sales quotations record an offer and its terms. Award handover can create the construction quotation/project links from an approved estimate. Quotation PDF headers/footers and templates control presentation and reusable content, not approval of construction scope.

### Steps

1. Open the quotation generated by award handover, or create an authorized draft for the correct customer/company and currency.
2. Review product/BOQ quantities, units, prices, discounts, taxes, payment and validity terms before sending or confirmation.
3. Use an eligible quotation template for repeatable content; review copied lines and prices rather than assuming they are current.
4. Check the PDF preview, header/footer documents and customer-facing fields before sharing externally.
5. Confirm through the native order workflow and use the construction contract/certificate flow for governed measured billing.

### Screens

<img src="../../../addons/jakh_core/static/documentation/quotations-en.webp" alt="Quotations and their status." width="900">

*Quotations and their status.*<br>Menu: **Sales & tenders > Sales & quotations > Orders > Quotations**. Shown for: Tendering Manager.

### Check this

- A template or PDF is not an accepted customer contract.
- Native product margin is permission-restricted and is not the project’s complete CVR margin.
- Do not duplicate an award quotation to bypass the one-time estimate handover and its source links.

### Words used

- Quotation is a draft offer; confirmed sales order is a later state.
- Discount and profit markup are different pricing concepts.
- PDF presentation does not change the underlying measured quantities.
- Invoice status and payment status remain separate from order confirmation.

<a id="products"></a>
## Products, categories and units

**What it is for.** Products identify what is ordered, stored, issued, hired or billed. The product type, stock tracking, category, valuation and unit determine which workflow and accounting rules apply.

### Steps

1. Choose a product identity and base unit that match the real item. Use variants only for meaningful differences.
2. Set service versus storable/consumable treatment before operational use. Review the category’s construction cost type and consumable/returnable/serialised classification.
3. Configure purchase and sales units, prices, taxes and accounts with the responsible functions. Unit conversions must remain within compatible categories.
4. Set lot/serial tracking when needed and record actual identifiers during stock movements.
5. Maintain supplier prices and lead times separately from the product’s sales price and internal valuation cost.

### Screens

<img src="../../../addons/jakh_core/static/documentation/products-en.webp" alt="Products and services with their prices." width="900">

*Products and services with their prices.*<br>Menu: **Procurement > Purchasing > Products > Products**. Shown for: Procurement Officer.

### Check this

- A product master does not create stock.
- Changing tracking/valuation after movements can be restricted; use a reviewed migration rather than relabelling historical stock.
- Do not classify a returnable item as consumable merely to issue it through a material request.

### Words used

- Unit price, standard/valuation cost and internal hire rate are different values.
- Category settings may be inherited; inspect the effective treatment.
- Serial identifies one unit; lot identifies a batch.
- Returnable stock stays in custody until returned, lost or otherwise processed.
