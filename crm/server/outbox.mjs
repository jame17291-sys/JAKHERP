// Documents out of the CRM: the page for the screen, the PDF, and the email
// that carries it. Sending a draft quotation marks it sent; sending a draft
// invoice issues it first (a number is only given at issue).
import { get, insert } from './db.mjs';
import { businessSettings, iso, log, need } from './common.mjs';
import * as billing from './billing.mjs';
import * as docs from './documents.mjs';
import { quoteTotals } from './domain.mjs';
import { html } from './html.mjs';
import { isEmail } from './mailer.mjs';
import * as store from './store.mjs';
import { HttpError } from './validate.mjs';
import { ensurePortalUser } from './portal.mjs';

export const DOCUMENT_TYPES = ['quote', 'invoice', 'receipt', 'statement', 'agreement'];

/** { page(fonts), filename, language, companyId, contacts } for one document. */
export function documentFor(ctx, type, id) {
  if (type === 'quote') {
    const d = store.getQuote(ctx, id);
    const data = { ...d, totals: quoteTotals(d.quote, d.lines) };
    return { page: fonts => docs.quoteDocument(data, { fonts }), filename: `${d.quote.number}.pdf`, language: d.quote.language, companyId: d.quote.company_id,
      contacts: d.contacts, contact: d.contact, record: d.quote, title: d.quote.number };
  }
  if (type === 'invoice') {
    const d = billing.getInvoice(ctx, id);
    const number = d.invoice.status === 'draft' ? 'draft' : d.invoice.number;
    return { page: fonts => docs.invoiceDocument(d, { fonts }), filename: `${number}.pdf`, language: d.invoice.language, companyId: d.invoice.company_id,
      contacts: d.contacts, contact: d.contact, record: d.invoice, title: number };
  }
  if (type === 'receipt') {
    const d = billing.getPayment(ctx, id);
    return { page: fonts => docs.receiptDocument(d, { fonts }), filename: `${d.payment.number}.pdf`, language: d.payment.language, companyId: d.payment.company_id,
      contacts: d.contacts, record: d.payment, title: d.payment.number };
  }
  if (type === 'statement') {
    const d = billing.statement(ctx, id);
    return { page: fonts => docs.statementDocument(d, { fonts }), filename: `Statement ${d.company.name} ${d.today}.pdf`, language: d.language, companyId: id,
      contacts: d.contacts, record: d.company, title: `Statement ${d.today}` };
  }
  if (type === 'agreement') {
    const d = store.getLegal(ctx, id);
    return { page: fonts => docs.agreementDocument({ ...d.document, body: d.filled, head: d.head }, { fonts }), filename: `${d.document.title} v${d.document.version}.pdf`,
      language: 'en', companyId: null, contacts: [], record: d.document, title: `${d.document.title} v${d.document.version}` };
  }
  throw new HttpError(404, 'There is no such document.');
}

export async function pdfFor(ctx, type, id, renderPdf) {
  if (!renderPdf) throw new HttpError(503, 'PDFs are made by the PDF service on the server, which is not connected here. Use Print instead.');
  const document = documentFor(ctx, type, id);
  try {
    return { pdf: await renderPdf(document.page('embed')), filename: document.filename };
  } catch {
    console.warn(JSON.stringify({ event: 'crm_pdf_failure', type }));
    throw new HttpError(502, 'The PDF could not be made just now. Try again, or use Print.');
  }
}

function emailHtml(message, documentPage) {
  const note = String(html`<div style="font:14px/1.6 Arial,sans-serif;color:#14242f;white-space:pre-wrap;max-width:640px">${message}</div>`);
  if (!documentPage) return `<!doctype html><html><body>${note}</body></html>`;
  // Without a PDF the document itself is the email: the note above it.
  // A function, so "$&" or "$'" typed in the message is text, not a replacement pattern.
  return documentPage.replace('<div class="page">', () => `<div class="page">${note}<hr style="border:0;border-top:1px solid #e1e7e8;margin:18px 0">`);
}

export async function sendDocument(ctx, input, { mailer, renderPdf, portal = null }) {
  if (!mailer) throw new HttpError(503, 'Email is not set up on this server (Brevo key and sender), so nothing was sent.');
  const type = DOCUMENT_TYPES.includes(input.type) ? input.type : null;
  const id = Number(input.id);
  if (!type || type === 'agreement' || !Number.isInteger(id) || id < 1) throw new HttpError(400, 'Choose what to send.');
  const settings = businessSettings(ctx.db);
  if (!isEmail(settings.business_email)) throw new HttpError(400, 'Add the public email address in Settings → Letterhead first. Customers reply to it.');
  const to = typeof input.to === 'string' ? input.to.trim() : '';
  if (!isEmail(to)) throw Object.assign(new HttpError(400, 'Enter the recipient email address.'), { extra: { field: 'to' } });
  const cc = (typeof input.cc === 'string' ? input.cc.split(/[,;\s]+/) : []).map(item => item.trim()).filter(Boolean);
  if (cc.length > 5 || cc.some(item => !isEmail(item))) throw Object.assign(new HttpError(400, 'Check the copy addresses.'), { extra: { field: 'cc' } });
  const subject = typeof input.subject === 'string' ? input.subject.trim() : '';
  const message = typeof input.message === 'string' ? input.message.replace(/\r\n?/g, '\n').trim() : '';
  if (!subject || subject.length > 200 || /[\u0000-\u001f]/.test(subject)) throw Object.assign(new HttpError(400, 'Enter a subject of one line.'), { extra: { field: 'subject' } });
  if (!message || message.length > 10000) throw Object.assign(new HttpError(400, 'Write a short message.'), { extra: { field: 'message' } });

  // Draft invoices get their number before they leave.
  if (type === 'invoice') {
    const invoice = need(get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', id), 'invoice');
    if (invoice.status === 'draft') billing.issueInvoice(ctx, id, { version: invoice.version });
  }
  const document = documentFor(ctx, type, id);
  let attachment = null;
  if (renderPdf) {
    try {
      attachment = { name: document.filename, content: await renderPdf(document.page('embed')) };
    } catch {
      console.warn(JSON.stringify({ event: 'crm_pdf_failure', type }));
      throw new HttpError(502, 'The PDF could not be made, so nothing was sent. Try again in a minute.');
    }
  }
  // A recipient who is a contact of the customer gets a sign-in link to this document in the portal.
  let text = message;
  const contact = portal && document.companyId ? get(ctx.db, 'SELECT id FROM contacts WHERE company_id = ? AND email = ?', document.companyId, to) : null;
  if (contact) {
    const user = ensurePortalUser(ctx.db, contact.id, iso(ctx), { reactivate: false });
    const target = { quote: `/portal/quotes/${id}`, invoice: `/portal/invoices/${id}`, receipt: `/portal/payments/${id}`, statement: '/portal/invoices' }[type];
    if (user && target) {
      const arabic = document.language === 'ar';
      const lead = type === 'quote' ? (arabic ? 'للاطلاع على العرض وقبوله إلكترونياً' : 'View and accept it online') : (arabic ? 'للاطلاع عليه في بوابة العملاء' : 'View it in your customer portal');
      text = `${message}\n\n${lead}:\n${portal.issueLink(user.id, target, { days: 7 })}`;
    }
  }
  const row = { kind: type, record_id: id, company_id: document.companyId, to_address: to, cc: cc.join(', ') || null, subject, body: message,
    attachment: attachment?.name || null, user_id: ctx.user?.id ?? null, created_at: iso(ctx) };
  try {
    await mailer({ to, cc, replyTo: settings.business_email, fromName: settings.legal_name, subject, text,
      html: emailHtml(text, attachment ? null : document.page('none')), attachments: attachment ? [attachment] : [] });
  } catch (error) {
    insert(ctx.db, 'emails', { ...row, status: 'failed', error: 'provider-refused' });
    throw error instanceof HttpError ? error : new HttpError(502, 'The mail service did not accept the email. Nothing was sent.');
  }
  insert(ctx.db, 'emails', { ...row, status: 'sent' });
  log(ctx, 'email', `Sent to ${to}: ${subject}${attachment ? ` (${attachment.name})` : ''}`, { company_id: document.companyId,
    deal_id: type === 'quote' ? document.record.deal_id : null, subscription_id: type === 'invoice' ? document.record.subscription_id : null });
  if (type === 'quote' && document.record.status === 'draft') store.setQuoteStatus(ctx, id, { version: document.record.version, status: 'sent' });
  return { sent: true, to, attachment: attachment?.name || null };
}
