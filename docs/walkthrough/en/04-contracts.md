# Contracts, changes and letters

[All chapters](README.md)

<a id="contract"></a>
## Client contracts, measurement and cash documents

**What it is for.** The client contract retains the awarded BOQ and reviewed commercial terms. Measurement, certification, invoice posting and cash collection are separate events. Contract cash documents handle advances and retention through their own approvals and invoices.

### Steps

1. Review the contract’s company, client, BOQ, locations, currency, retention, advance recovery and finance accounts before submitting execution documents.
2. Prepare a payment certificate using the native prepare-lines action; enter cumulative measured quantities against the eligible original and approved variation lines.
3. Review period values, prior certification, retention and advance recovery. Submit through the technical, project/commercial and finance stages available on that document.
4. Create the invoice from the approved certificate. Check and post it in accounting; record collection and reconciliation separately.
5. Use approved contract cash documents to invoice advances or release retention when conditions are met.
6. Before final account closure, resolve remaining scope, supplier/owner settlement, advances, retention, field evidence and actual-cost sources through the closeout checks.

### Screens

<img src="../../../addons/jakh_core/static/documentation/contracts-en.webp" alt="Contracts with their projects and clients." width="900">

*Contracts with their projects and clients.*<br>Menu: **Commercial > Contracts & measured BOQ**. Shown for: Commercial Manager.

<img src="../../../addons/jakh_core/static/documentation/contract-en.webp" alt="One contract with its measured items." width="900">

*One contract with its measured items.*<br>Menu: **Commercial > Contracts & measured BOQ**. Shown for: Commercial Manager.

<img src="../../../addons/jakh_core/static/documentation/certificates-en.webp" alt="Payment certificates, from submitted to paid." width="900">

*Payment certificates, from submitted to paid.*<br>Menu: **Commercial > Payment certificates**. Shown for: Commercial Manager.

<img src="../../../addons/jakh_core/static/documentation/certificate-en.webp" alt="One certificate with the measured quantities." width="900">

*One certificate with the measured quantities.*<br>Menu: **Commercial > Payment certificates**. Shown for: Commercial Manager.

### Check this

- Certificate approval is not receipt of money and may not yet be a posted invoice.
- Do not reduce historical cumulative measurement to hide an over-certification; use the controlled correction/revision path appropriate to the source.
- Closing a final account can seal the project and archive it. Check unresolved documents before closeout rather than forcing its status.

### Words used

- Gross measurement, net certificate, invoiced amount and collected amount can differ legitimately.
- Retention is withheld under the reviewed terms.
- Advance recovery reduces the outstanding advance; it is not a second sale.
- Final account is a controlled closeout, not a report formatting action.

<a id="changes"></a>
## Changes, claims, revisions and guarantees

**What it is for.** Log the event when it happens, then separate the commercial assessment from approval and accounting. A change event can link owner/subcontract variations and claims without duplicating their value. Guarantees record security obligations and expiry/recovery monitoring.

### Steps

1. Record the instruction, drawing, RFI or other origin, date, reference, contract basis, scope description and initial cost/value/time impact.
2. Prepare the owner or subcontract variation against the correct project, WBS, party, unit and scope. Price and approve it through its route.
3. For a post-award BOQ revision, identify additions/omissions and changed items with reason and location. Submit the reviewed revision rather than editing the frozen award.
4. For a claim, record the awareness date, notice date, detailed submission and continuing effect; review the system’s calculated deadlines with the contract administrator.
5. Record the agreement/determination and granted value/time only from a reviewed outcome. Keep requested and granted values separate.
6. Maintain guarantee issuer, beneficiary, type, amount, validity and release status; review expiries and advance-related balances regularly.

### Screens

<img src="../../../addons/jakh_core/static/documentation/variations-en.webp" alt="Variations with their value and their approval." width="900">

*Variations with their value and their approval.*<br>Menu: **Commercial > Variations**. Shown for: Commercial Manager.

<img src="../../../addons/jakh_core/static/documentation/notice-clauses-en.webp" alt="Notice periods of the contract that start a reminder." width="900">

*Notice periods of the contract that start a reminder.*<br>Menu: **Commercial > Contract notice clauses**. Shown for: Construction Director.

### Check this

- An approved variation can change contractual value or budget according to its settings; it does not by itself post a sales invoice or collect money.
- Claim deadlines shown by software are tracking calculations. Confirm the applicable contract provisions before relying on a deadline.
- A guarantee reaching its date does not prove the bank or beneficiary released it; record actual release evidence.

### Words used

- ROM is an initial assessment, not an agreed price.
- Addition and omission have opposite effects.
- Claimed, agreed and determined amounts describe different stages.
- Guarantee balance differs from cash paid or received.

<a id="portal"></a>
## Contract administration and external portals

**What it is for.** RFIs, Engineer submittals, client responses and payment applications share controlled project and party context. The ball-in-court register tracks who must respond and when. Portal access is limited to enrolled parties, projects and permitted documents.

### Steps

1. Assign the project’s client, consultant and subcontract parties through authorized access setup. Select discipline or project restrictions where applicable.
2. Raise an RFI with its subject, question, drawing/specification references and responsible person; submit it to the configured Engineer party.
3. For a submittal, select the correct controlled document revision and submit that revision in the document register before sending it to the Engineer.
4. Record the received response and review code. Apply the Engineer’s code to the controlled revision through its action, then close or resubmit according to that outcome.
5. Use the payment application workflow for an external application and keep it linked to, but distinct from, the internal measurement/certificate and invoice.
6. Review ball-in-court, due date and overdue days. A resubmission uses a later revision and retains the previous submission’s history.

### Screens

<img src="../../../addons/jakh_core/static/documentation/drawings-en.webp" alt="Drawings with their revisions." width="900">

*Drawings with their revisions.*<br>Menu: **Contract administration > Document control > Drawings**. Shown for: Document Controller.

<img src="../../../addons/jakh_core/static/documentation/rfis-en.webp" alt="Questions to the engineer and whose turn it is." width="900">

*Questions to the engineer and whose turn it is.*<br>Menu: **Contract administration > Requests for information (RFI)**. Shown for: Document Controller.

<img src="../../../addons/jakh_core/static/documentation/submittals-en.webp" alt="Submittals and their decisions." width="900">

*Submittals and their decisions.*<br>Menu: **Contract administration > Submittals**. Shown for: Document Controller.

### Check this

- Sending a draft or wrong revision is blocked to protect the Engineer’s review basis.
- A portal party cannot be given another project’s records simply by copying a URL. Company, project, party and discipline checks still apply.
- Closed, superseded or coded submissions retain their evidence. Raise the next controlled revision instead of changing submitted content.

### Words used

- Ball in court identifies the responsible party, not automatic legal liability.
- Response code and document approval are related but separate actions.
- Submitted date and due date preserve the original timeline.
- Resubmission is linked history, not a replacement of the old file.

<a id="correspondence"></a>
## Letters, transmittals and samples

**What it is for.** One register for each letter, drawing issue and sample of a project, with its number, its answer and its evidence.

### Steps

1. Add the parties of the project first: client, engineer, consultants and suppliers.
2. Open Project correspondence, choose the type, the sender or the recipients, and the original reference. Attach the letter or the email.
3. Give the letter an owner and a due date when it needs an answer. Choose Register now to give it a number and lock it.
4. Choose Record Reply on the original letter to file the answer. The letter then shows as answered.
5. Send drawings with a transmittal. Choose the exact revisions, and send it to the portal when the recipient has access.
6. Send a sample with a sample number and a due date. File the decision of the engineer as a reply.
7. When a type needs approval, set its steps in Correspondence approval steps and choose Request Approval before registering.

### Screens

<img src="../../../addons/jakh_core/static/documentation/letters-en.webp" alt="The letter register of a project." width="900">

*The letter register of a project.*<br>Menu: **Contract administration > Project correspondence**. Shown for: Document Controller.

<img src="../../../addons/jakh_core/static/documentation/letter-en.webp" alt="One letter with its reply and its evidence." width="900">

*One letter with its reply and its evidence.*<br>Menu: **Contract administration > Project correspondence**. Shown for: Document Controller.

<img src="../../../addons/jakh_core/static/documentation/transmittals-en.webp" alt="Drawings and documents that were sent." width="900">

*Drawings and documents that were sent.*<br>Menu: **Contract administration > Transmittals**. Shown for: Document Controller.

<img src="../../../addons/jakh_core/static/documentation/samples-en.webp" alt="Samples sent to the engineer." width="900">

*Samples sent to the engineer.*<br>Menu: **Contract administration > Sample requests**. Shown for: Document Controller.

### Check this

- A registered letter cannot be changed. File a reply or a new letter.
- A transmittal takes revisions that are past draft, one for each document.
- The person who writes a letter cannot approve it.

### Words used

- Transmittal: the record that says which drawing revisions were sent, to whom and when.
- Original reference: the number that the sender wrote on the letter.
- Party: a company that takes part in the project.
- Sample request: a sample sent to the engineer for a decision.
