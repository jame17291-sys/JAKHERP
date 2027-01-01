import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { startCrm } from './helpers.mjs';

const sent = [];
const mailer = async message => { sent.push(message); return true; };
const renderPdf = async page => Buffer.from(`%PDF-1.7 synthetic ${page.length}`);

describe('billing: proforma, tax invoice, credit note, payment, receipt, statement', () => {
  let crm;
  let companyId;
  let quoteId;
  before(async () => {
    crm = await startCrm({ mailer, renderPdf });
    await crm.login();
    const deal = await crm.request('POST', '/api/deals', { company: { name: 'Billing Contracting LLC', emirate: 'dubai' }, title: 'Billing deal', price_cents: 700, stage: 'proposal',
      source: 'referral', users: 10, implementation_cents: 200000 });
    companyId = (await crm.request('GET', `/api/deals/${deal.data.id}`)).data.company.id;
    await crm.request('POST', '/api/contacts', { company_id: companyId, name: 'Accounts Person', email: 'accounts@example.com' });
    await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com', tax_number: '100000000000003', bank_name: 'Synthetic Bank', bank_iban: 'AE000000000000000000000' });
    quoteId = (await crm.request('POST', '/api/quotes', { deal_id: deal.data.id })).data.id;
    const quote = (await crm.request('GET', `/api/quotes/${quoteId}`)).data.quote;
    await crm.request('PATCH', `/api/quotes/${quoteId}`, { version: quote.version, billing_cycle: 'quarterly' });
  });
  after(() => crm.stop());

  test('the agreement starts as draft version 1 and is stamped on a quotation when it is sent', async () => {
    const { documents } = (await crm.request('GET', '/api/legal')).data;
    assert.equal(documents.length, 1);
    assert.equal(documents[0].status, 'draft');
    const legal = (await crm.request('GET', `/api/legal/${documents[0].id}`)).data;
    assert.match(legal.filled, /laws of the United Arab Emirates/);
    assert.match(legal.filled, /\[emirate to be confirmed\]/, 'the courts stay a visible placeholder');
    assert.match(legal.filled, /GNU Lesser General Public License version 3/);
    let quote = (await crm.request('GET', `/api/quotes/${quoteId}`)).data.quote;
    assert.equal(quote.tax_bp, 500, 'with a TRN, 5% UAE VAT');
    let sentQuote = (await crm.request('POST', `/api/quotes/${quoteId}/status`, { version: quote.version, status: 'sent' })).data;
    assert.equal(sentQuote.quote.agreement_version, null, 'an order never refers to a draft nobody published');
    assert.doesNotMatch(sentQuote.terms, /Subscription Agreement/);
    quote = (await crm.request('POST', `/api/quotes/${quoteId}/status`, { version: sentQuote.quote.version, status: 'draft' })).data.quote;
    assert.equal((await crm.request('POST', `/api/legal/${documents[0].id}/publish`, {})).data.document.status, 'published');
    sentQuote = (await crm.request('POST', `/api/quotes/${quoteId}/status`, { version: quote.version, status: 'sent' })).data;
    assert.equal(sentQuote.quote.agreement_version, 1);
    assert.match(sentQuote.terms, /JAKH Subscription Agreement \(version 1\)/);
    await crm.request('PATCH', '/api/settings', { contract_basis: 'proposal', payment_terms_days: 21 });
    assert.equal((await crm.request('GET', `/api/quotes/${quoteId}`)).data.terms, sentQuote.terms, 'a sent quotation keeps the terms it was sent with');
    const fresh = (await crm.request('POST', `/api/quotes/${quoteId}/duplicate`, {})).data.id;
    const underProposal = (await crm.request('GET', `/api/quotes/${fresh}`)).data;
    assert.doesNotMatch(underProposal.terms, /Subscription Agreement/);
    assert.match(underProposal.terms, /5\. This quotation is an order under the proposal that both parties signed/);
    await crm.request('DELETE', `/api/quotes/${fresh}`, {});
    await crm.request('PATCH', '/api/settings', { contract_basis: 'agreement', payment_terms_days: 14 });
    assert.equal((await crm.request('PATCH', `/api/legal/${documents[0].id}`, { body: 'changed' })).status, 400, 'a published version is not changed');
    const next = await crm.request('POST', `/api/legal/${documents[0].id}/version`, {});
    assert.equal((await crm.request('GET', `/api/legal/${next.data.id}`)).data.document.version, 2);
  });

  test('a proforma from the quotation, then the tax invoice from the proforma', async () => {
    const proforma = await crm.request('POST', `/api/quotes/${quoteId}/invoice`, { kind: 'proforma' });
    assert.equal(proforma.status, 200, JSON.stringify(proforma.data));
    let d = (await crm.request('GET', `/api/invoices/${proforma.data.id}`)).data;
    assert.equal(d.invoice.kind, 'proforma');
    assert.deepEqual(d.lines.map(line => [line.quantity, line.unit_cents, line.tax_bp]), [[10, 2100, 500], [1, 200000, 500]], 'one quarter of the subscription and the one-off fee, with VAT');
    const issuedProforma = (await crm.request('POST', `/api/invoices/${proforma.data.id}/issue`, { version: d.invoice.version })).data;
    assert.match(issuedProforma.invoice.number, /^JAKH-PF-\d{4}-0001$/);
    const page = (await crm.request('GET', `/api/documents/invoice/${proforma.data.id}`)).data;
    assert.match(page, /Proforma invoice/);
    assert.match(page, /This is not a tax invoice/);

    const invoice = await crm.request('POST', `/api/invoices/${proforma.data.id}/convert`, {});
    d = (await crm.request('GET', `/api/invoices/${invoice.data.id}`)).data;
    assert.equal(d.source.status, 'converted');
    const refused = await crm.request('POST', `/api/invoices/${invoice.data.id}/issue`, { version: d.invoice.version });
    assert.equal(refused.data.field, 'company_address', 'a tax invoice needs the customer address');
    const company = (await crm.request('GET', `/api/companies/${companyId}`)).data.company;
    await crm.request('PATCH', `/api/companies/${companyId}`, { version: company.version, address: 'Office 1, Synthetic Tower\nDubai', trn: '100000000000011' });
    d = (await crm.request('GET', `/api/invoices/${invoice.data.id}`)).data;
    const issued = (await crm.request('POST', `/api/invoices/${invoice.data.id}/issue`, { version: d.invoice.version })).data;
    assert.match(issued.invoice.number, /^JAKH-INV-\d{4}-0001$/);
    assert.equal(issued.totals.net_cents, 21000 + 200000);
    assert.equal(issued.totals.tax_cents, Math.round(221000 * 0.05));
    const tax = (await crm.request('GET', `/api/documents/invoice/${invoice.data.id}`));
    assert.match(tax.data, /Tax invoice/);
    assert.match(tax.data, /TRN/);
    assert.match(tax.data, /Total in AED \(1 USD = 3\.6725 AED\)/);
    assert.match(tax.data, /AE000000000000000000000/, 'the bank details are printed');
    assert.match(tax.headers.get('content-security-policy'), /frame-ancestors 'self'/);
    assert.doesNotMatch(tax.headers.get('content-security-policy'), /script-src/);
  });

  test('payments are applied oldest first, a receipt is made, a credit note settles the rest', async () => {
    const { invoices } = (await crm.request('GET', '/api/invoices?status=open&kind=invoice')).data;
    const invoice = invoices[0];
    const total = invoice.amount_cents;
    const partial = await crm.request('POST', '/api/payments', { company_id: companyId, amount_cents: 100000, currency: 'USD', reference: 'TT-SYN-1' });
    const receipt = (await crm.request('GET', `/api/payments/${partial.data.id}`)).data;
    assert.match(receipt.payment.number, /^JAKH-RC-\d{4}-0001$/);
    assert.equal(receipt.allocations[0].balance_cents, total - 100000);
    assert.match((await crm.request('GET', `/api/documents/receipt/${partial.data.id}`)).data, /Payment receipt[\s\S]*TT-SYN-1/);
    assert.equal((await crm.request('GET', `/api/invoices/${invoice.id}`)).data.invoice.status, 'sent', 'partly paid stays open');

    const credit = await crm.request('POST', `/api/invoices/${invoice.id}/credit`, {});
    let note = (await crm.request('GET', `/api/invoices/${credit.data.id}`)).data;
    assert.equal(note.totals.total_cents, total);
    // credit only the one-off line: remove the subscription line, keep implementation, reduce it
    for (const line of note.lines.slice(0, 1)) note = (await crm.request('DELETE', `/api/invoices/${credit.data.id}/lines/${line.id}`, { version: note.invoice.version })).data;
    const rest = total - 100000;
    note = (await crm.request('PATCH', `/api/invoices/${credit.data.id}/lines/${note.lines[0].id}`, { version: note.invoice.version, unit_cents: Math.round(rest / 1.05), tax_bp: 500 })).data;
    const left = rest - note.totals.total_cents;
    const issuedNote = (await crm.request('POST', `/api/invoices/${credit.data.id}/issue`, { version: note.invoice.version })).data;
    assert.match(issuedNote.invoice.number, /^JAKH-CN-\d{4}-0001$/);
    const after = (await crm.request('GET', `/api/invoices/${invoice.id}`)).data;
    assert.equal(after.balance_cents, Math.max(0, left));
    const statement = (await crm.request('GET', `/api/companies/${companyId}/statement`)).data;
    assert.deepEqual(statement.rows.map(row => row.type), ['invoice', 'payment', 'credit_note']);
    assert.equal(statement.rows.at(-1).balance_cents, left);
    assert.match((await crm.request('GET', `/api/documents/statement/${companyId}`)).data, /Statement of account/);
  });

  test('email: the document as a PDF attachment, from the public address; a draft invoice is issued first', async () => {
    const draft = await crm.request('POST', `/api/customers/${0 || 1}/invoice`, {});
    assert.equal(draft.status, 404, 'no subscription with that id in this database');
    const fresh = await crm.request('POST', '/api/invoices', { company_id: companyId, description: 'Training day', amount_cents: 150000, currency: 'USD' });
    assert.equal((await crm.request('POST', '/api/emails', { type: 'invoice', id: fresh.data.id, to: 'not-an-email', subject: 'x', message: 'y' })).data.field, 'to');
    const result = await crm.request('POST', '/api/emails', { type: 'invoice', id: fresh.data.id, to: 'accounts@example.com', cc: 'boss@example.com',
      subject: 'Invoice from JAKH', message: 'Hello,\n\nPlease find the invoice attached.' });
    assert.equal(result.status, 200, JSON.stringify(result.data));
    assert.match(result.data.attachment, /^JAKH-INV-\d{4}-0002\.pdf$/);
    const [message, copy] = sent.slice(-2);
    assert.equal(message.replyTo, 'hello@example.com');
    assert.equal(message.to, 'accounts@example.com');
    assert.match(message.text, /\/portal\/auth\?t=/);
    assert.deepEqual(message.cc, [], 'nobody else gets the link that signs in as the contact');
    assert.equal(copy.to, 'boss@example.com');
    assert.doesNotMatch(copy.text + copy.html, /portal\/auth/);
    assert.equal(copy.attachments.length, 1, 'the copy has the document');
    assert.equal(message.attachments[0].content.subarray(0, 5).toString(), '%PDF-');
    const issued = (await crm.request('GET', `/api/invoices/${fresh.data.id}`)).data;
    assert.equal(issued.invoice.status, 'sent');
    assert.equal(issued.emails[0].status, 'sent');
    const pdf = await crm.request('GET', `/api/documents/invoice/${fresh.data.id}/pdf`, undefined, { raw: true });
    assert.equal(pdf.headers.get('content-type'), 'application/pdf');
  });

  test('sending a draft quotation by email marks it sent', async () => {
    const quote = (await crm.request('POST', '/api/quotes', { company_id: companyId })).data;
    const result = await crm.request('POST', '/api/emails', { type: 'quote', id: quote.id, to: 'accounts@example.com', subject: 'Your quotation', message: 'Attached.' });
    assert.equal(result.status, 200, JSON.stringify(result.data));
    assert.equal((await crm.request('GET', `/api/quotes/${quote.id}`)).data.quote.status, 'sent');
  });
});

describe('without email or PDF service', () => {
  let crm;
  before(async () => { crm = await startCrm(); await crm.login(); });
  after(() => crm.stop());

  test('says so instead of pretending', async () => {
    const { data: { id: companyId } } = await crm.request('POST', '/api/companies', { name: 'Offline Co' });
    const { data: { id } } = await crm.request('POST', '/api/invoices', { company_id: companyId, description: 'Item', amount_cents: 100, currency: 'USD' });
    assert.equal((await crm.request('GET', `/api/documents/invoice/${id}/pdf`)).status, 503);
    assert.equal((await crm.request('POST', '/api/emails', { type: 'invoice', id, to: 'a@example.com', subject: 's', message: 'm' })).status, 503);
    assert.equal((await crm.request('GET', `/api/invoices/${id}`)).data.invoice.status, 'draft', 'nothing was issued');
  });
});

test('a draft document shows "Draft", never its internal placeholder number', async () => {
  const crm = await startCrm();
  await crm.login();
  const { data: { id: companyId } } = await crm.request('POST', '/api/companies', { name: 'Draft Number Co' });
  const { data: { id } } = await crm.request('POST', '/api/invoices', { company_id: companyId, description: 'Item', amount_cents: 100, currency: 'USD' });
  const page = (await crm.request('GET', `/api/documents/invoice/${id}`)).data;
  assert.doesNotMatch(page, /DRAFT-invoice/);
  assert.match(page, />Draft</);
  await crm.stop();
});
