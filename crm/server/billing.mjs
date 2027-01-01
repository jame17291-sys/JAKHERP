// Billing: proforma invoices, invoices (tax invoices once JAKH has a TRN),
// credit notes, payments with their receipts, and statements of account.
// An issued document is never edited: corrections are credit notes, and the
// supplier and customer details are frozen into it when it is issued.
import { all, get, insert, run, touch, transaction, update } from './db.mjs';
import { activities, businessSettings, defaults, iso, log, need, nextNumber, today } from './common.mjs';
import { CURRENCIES, CYCLE_MONTHS, INVOICE_KINDS, LANGUAGES, PAYMENT_METHODS, addDays, dubaiDate, periodEnd } from './domain.mjs';
import { FieldError, HttpError, requireVersion, rules as r, validate } from './validate.mjs';
import { packName, packOf } from '../public/pricing.js';

const SERIES = { invoice: 'INV', proforma: 'PF', credit_note: 'CN' };
const LETTERHEAD_KEYS = ['legal_name', 'business_address', 'business_email', 'business_phone', 'business_website', 'tax_number',
  'bank_name', 'bank_account_name', 'bank_iban', 'bank_swift'];
const HEADER = {
  contact_id: ['Contact', r.id()],
  language: ['Language', r.choice(LANGUAGES, { required: true })],
  currency: ['Currency', r.choice(CURRENCIES, { required: true })],
  issue_date: ['Date', r.date({ required: true })],
  due_date: ['Due date', r.date()],
  period_start: ['Service from', r.date()],
  period_end: ['Service to', r.date()],
  notes: ['Internal notes', r.text(5000)],
};
const LINE = {
  description: ['Description', r.line(200, { required: true })],
  quantity: ['Quantity', r.integer(1, 100000, { required: true })],
  unit_cents: ['Unit price', r.cents({ required: true, max: 1_000_000_00 })],
  discount_bp: ['Discount', r.integer(0, 10000)],
  tax_bp: ['VAT rate', r.integer(0, 10000)],
};
const PAYMENT = {
  company_id: ['Customer', r.id({ required: true })],
  date: ['Date received', r.date({ required: true })],
  amount_cents: ['Amount', r.cents({ required: true })],
  currency: ['Currency', r.choice(CURRENCIES, { required: true })],
  method: ['Method', r.choice(PAYMENT_METHODS, { required: true })],
  reference: ['Bank reference', r.line(80)],
  notes: ['Internal notes', r.text(2000)],
  language: ['Receipt language', r.choice(LANGUAGES)],
};

export function letterhead(db) {
  const values = businessSettings(db);
  return Object.fromEntries(LETTERHEAD_KEYS.map(key => [key, values[key] || '']));
}

function priced(line) {
  const net = Math.round((line.quantity * line.unit_cents * (10000 - (line.discount_bp || 0))) / 10000);
  const tax = Math.round((net * (line.tax_bp || 0)) / 10000);
  return { ...line, net_cents: net, tax_cents: tax, total_cents: net + tax };
}

export function invoiceTotals(lines) {
  const items = lines.map(priced);
  const rates = new Map();
  for (const line of items) if (line.tax_bp) rates.set(line.tax_bp, (rates.get(line.tax_bp) || 0) + line.tax_cents);
  const net = items.reduce((total, line) => total + line.net_cents, 0);
  const tax = items.reduce((total, line) => total + line.tax_cents, 0);
  return { lines: items, net_cents: net, tax_cents: tax, total_cents: net + tax, rates: [...rates].map(([tax_bp, tax_cents]) => ({ tax_bp, tax_cents })) };
}

function lines(ctx, invoiceId) {
  return all(ctx.db, 'SELECT * FROM invoice_lines WHERE invoice_id = ? ORDER BY position, id', invoiceId);
}

/** The VAT rate a new line gets: the UAE rate once JAKH has a TRN, unless the customer is zero-rated. */
export function defaultTaxBp(ctx, companyId) {
  const settings = businessSettings(ctx.db);
  if (!settings.tax_number) return 0;
  const company = get(ctx.db, 'SELECT vat_treatment FROM companies WHERE id = ?', companyId);
  return company?.vat_treatment === 'zero_rated' ? 0 : Number(settings.vat_rate_bp) || 0;
}

function storeTotal(ctx, id) {
  run(ctx.db, 'UPDATE invoices SET amount_cents = ? WHERE id = ?', invoiceTotals(lines(ctx, id)).total_cents, id);
}

/** Paid by allocated payments and by issued credit notes against it. */
export function settled(ctx, invoiceId) {
  const paid = get(ctx.db, 'SELECT coalesce(sum(amount_cents), 0) AS n FROM payment_allocations WHERE invoice_id = ?', invoiceId).n;
  const credited = get(ctx.db, "SELECT coalesce(sum(amount_cents), 0) AS n FROM invoices WHERE kind = 'credit_note' AND status = 'sent' AND source_id = ?", invoiceId).n;
  return { paid_cents: paid, credited_cents: credited };
}

function refresh(ctx, invoiceId) {
  const invoice = get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', invoiceId);
  if (!invoice || invoice.kind !== 'invoice' || !['sent', 'paid'].includes(invoice.status)) return;
  const { paid_cents: paid, credited_cents: credited } = settled(ctx, invoiceId);
  const status = invoice.amount_cents - paid - credited <= 0 ? 'paid' : 'sent';
  if (status !== invoice.status) {
    touch(ctx.db, 'invoices', invoiceId, { status, paid_date: status === 'paid' ? today(ctx) : null }, iso(ctx));
    if (status === 'paid') log(ctx, 'system', `Invoice ${invoice.number} paid in full.`, { company_id: invoice.company_id, subscription_id: invoice.subscription_id });
  }
}

function editable(ctx, id) {
  const invoice = need(get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', id), 'invoice');
  if (invoice.status !== 'draft') throw new HttpError(400, 'An issued document is not changed. Use a credit note to correct an invoice.');
  return invoice;
}

export function balanceOf(ctx, invoice) {
  if (invoice.kind !== 'invoice' || invoice.status === 'draft') return { paid_cents: 0, credited_cents: 0, balance_cents: invoice.kind === 'invoice' ? invoice.amount_cents : 0 };
  const done = settled(ctx, invoice.id);
  return { ...done, balance_cents: Math.max(0, invoice.amount_cents - done.paid_cents - done.credited_cents) };
}

// ---- Lists and records -------------------------------------------------------------------

export function listInvoices(ctx, { status = 'open', kind = '' } = {}) {
  const day = today(ctx);
  const where = [];
  const params = [];
  if (Object.hasOwn(INVOICE_KINDS, kind)) where.push('invoices.kind = ?'), params.push(kind);
  if (status === 'open') where.push("invoices.status = 'sent'");
  else if (status === 'overdue') where.push("invoices.status = 'sent' AND invoices.kind = 'invoice' AND invoices.due_date < ?"), params.push(day);
  else if (['draft', 'paid', 'void', 'converted'].includes(status)) where.push('invoices.status = ?'), params.push(status);
  const rows = all(ctx.db, `SELECT invoices.*, companies.name AS company_name FROM invoices JOIN companies ON companies.id = invoices.company_id
    ${where.length ? `WHERE ${where.join(' AND ')}` : ''} ORDER BY invoices.issue_date DESC, invoices.id DESC LIMIT 1000`, ...params);
  return {
    invoices: rows.map(invoice => {
      const balance = balanceOf(ctx, invoice);
      return { ...invoice, ...balance, overdue: invoice.kind === 'invoice' && invoice.status === 'sent' && Boolean(invoice.due_date) && invoice.due_date < day };
    }),
  };
}

export function getInvoice(ctx, id) {
  const invoice = need(get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', id), 'invoice');
  const snapshot = invoice.snapshot ? JSON.parse(invoice.snapshot) : null;
  const company = snapshot?.company || get(ctx.db, 'SELECT id, name, address, trn, emirate, vat_treatment FROM companies WHERE id = ?', invoice.company_id);
  const contact = snapshot?.contact !== undefined ? snapshot.contact : invoice.contact_id ? get(ctx.db, 'SELECT id, name, title, email FROM contacts WHERE id = ?', invoice.contact_id) : null;
  const totals = invoiceTotals(lines(ctx, id));
  return {
    invoice: { ...invoice, overdue: invoice.kind === 'invoice' && invoice.status === 'sent' && Boolean(invoice.due_date) && invoice.due_date < today(ctx) },
    lines: totals.lines, totals, ...balanceOf(ctx, invoice),
    company: { ...company, id: invoice.company_id }, contact, head: snapshot?.head || letterhead(ctx.db),
    contacts: all(ctx.db, 'SELECT id, name, email FROM contacts WHERE company_id = ? ORDER BY name COLLATE NOCASE', invoice.company_id),
    source: invoice.source_id ? get(ctx.db, 'SELECT id, number, kind, issue_date, status FROM invoices WHERE id = ?', invoice.source_id) : null,
    derived: all(ctx.db, 'SELECT id, number, kind, status, amount_cents, issue_date FROM invoices WHERE source_id = ? ORDER BY id', id),
    payments: all(ctx.db, `SELECT payments.id, payments.number, payments.date, payment_allocations.amount_cents FROM payment_allocations
      JOIN payments ON payments.id = payment_allocations.payment_id WHERE payment_allocations.invoice_id = ? ORDER BY payments.date`, id),
    subscription: invoice.subscription_id ? get(ctx.db, 'SELECT id, users, billing_cycle, billed_until FROM subscriptions WHERE id = ?', invoice.subscription_id) : null,
    quote: invoice.quote_id ? get(ctx.db, 'SELECT id, number FROM quotes WHERE id = ?', invoice.quote_id) : null,
    emails: all(ctx.db, "SELECT id, to_address, subject, status, created_at FROM emails WHERE kind = 'invoice' AND record_id = ? ORDER BY id DESC", id),
    taxRegistered: Boolean(businessSettings(ctx.db).tax_number),
  };
}

// ---- Creating drafts ------------------------------------------------------------------------

function createDraft(ctx, { kind, companyId, subscriptionId = null, quoteId = null, sourceId = null, header = {}, items }) {
  need(get(ctx.db, 'SELECT id FROM companies WHERE id = ?', companyId), 'company');
  const settings = businessSettings(ctx.db);
  const contact = header.contact_id ?? get(ctx.db, 'SELECT id FROM contacts WHERE company_id = ? ORDER BY id LIMIT 1', companyId)?.id ?? null;
  const language = header.language || get(ctx.db, 'SELECT language FROM contacts WHERE id = ?', contact)?.language || 'en';
  const issue = header.issue_date || today(ctx);
  const id = insert(ctx.db, 'invoices', {
    company_id: companyId, subscription_id: subscriptionId, quote_id: quoteId, source_id: sourceId, kind, number: `DRAFT-${kind}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    description: items[0]?.description || INVOICE_KINDS[kind], issue_date: issue, due_date: kind === 'credit_note' ? null : header.due_date || addDays(issue, Number(settings.payment_terms_days) || 14),
    amount_cents: 0, currency: header.currency || settings.default_currency, status: 'draft', language, contact_id: contact,
    period_start: header.period_start || null, period_end: header.period_end || null, notes: header.notes || null,
    created_at: iso(ctx), updated_at: iso(ctx), version: 1,
  });
  items.forEach((item, index) => insert(ctx.db, 'invoice_lines', {
    invoice_id: id, position: index + 1, description: item.description, quantity: item.quantity, unit_cents: item.unit_cents,
    discount_bp: item.discount_bp || 0, tax_bp: item.tax_bp ?? defaultTaxBp(ctx, companyId), created_at: iso(ctx),
  }));
  storeTotal(ctx, id);
  return id;
}

export function createInvoice(ctx, input) {
  const kind = r.choice(INVOICE_KINDS)(input.kind || 'invoice', 'kind', 'Type');
  if (kind === 'credit_note') throw new HttpError(400, 'Make a credit note from the invoice it corrects.');
  const companyId = r.id({ required: true })(input.company_id, 'company_id', 'Customer');
  const header = validate(HEADER, { language: 'en', currency: defaults(ctx, companyId).currency, issue_date: today(ctx), ...input }, { partial: false });
  const subscriptionId = r.id()(input.subscription_id, 'subscription_id', 'Subscription');
  // A single amount (the simple form) becomes one line.
  const items = Array.isArray(input.lines) ? input.lines.map(line => validate(LINE, line))
    : input.amount_cents !== undefined ? [validate(LINE, { description: input.description, quantity: 1, unit_cents: input.amount_cents, tax_bp: input.tax_bp })] : [];
  return transaction(ctx.db, () => {
    if (subscriptionId && get(ctx.db, 'SELECT company_id FROM subscriptions WHERE id = ?', subscriptionId)?.company_id !== companyId) {
      throw new FieldError('subscription_id', 'Choose a subscription of this customer.');
    }
    const id = createDraft(ctx, { kind, companyId, subscriptionId, header, items });
    log(ctx, 'system', `${INVOICE_KINDS[kind]} drafted.`, { company_id: companyId, subscription_id: subscriptionId });
    return { id };
  });
}

function periodText(start, end, language) {
  const format = date => new Intl.DateTimeFormat(language === 'ar' ? 'ar-AE' : 'en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC', numberingSystem: 'latn' })
    .format(new Date(`${date}T00:00:00Z`));
  return `${format(start)} – ${format(end)}`;
}

/** From a sent or accepted quotation: the first billing period of every monthly line, and the one-off lines. */
export function invoiceFromQuote(ctx, quoteId, input) {
  const kind = r.choice({ proforma: 1, invoice: 1 }, { required: true })(input.kind, 'kind', 'Type');
  return transaction(ctx.db, () => {
    const quote = need(get(ctx.db, 'SELECT * FROM quotes WHERE id = ?', quoteId), 'quotation');
    if (!['sent', 'accepted'].includes(quote.status)) throw new HttpError(400, 'Send the quotation first; then invoice it.');
    const months = CYCLE_MONTHS[quote.billing_cycle] || 1;
    const start = today(ctx);
    const end = periodEnd(start, months);
    const period = periodText(start, end, quote.language);
    const subscription = quote.deal_id ? get(ctx.db, 'SELECT id FROM subscriptions WHERE deal_id = ?', quote.deal_id) : null;
    const items = all(ctx.db, 'SELECT * FROM quote_lines WHERE quote_id = ? ORDER BY position, id', quoteId).map(line => ({
      description: line.frequency === 'monthly' ? `${line.description}: ${period}` : line.description,
      quantity: line.quantity, unit_cents: line.frequency === 'monthly' ? line.unit_cents * months : line.unit_cents, discount_bp: line.discount_bp, tax_bp: quote.tax_bp,
    }));
    const id = createDraft(ctx, { kind, companyId: quote.company_id, subscriptionId: subscription?.id ?? null, quoteId,
      header: { language: quote.language, currency: quote.currency, contact_id: quote.contact_id, period_start: start, period_end: end }, items });
    log(ctx, 'system', `${INVOICE_KINDS[kind]} drafted from quotation ${quote.number}.`, { company_id: quote.company_id, deal_id: quote.deal_id, subscription_id: subscription?.id });
    return { id };
  });
}

/** The next billing period of a subscription. */
export function invoiceFromSubscription(ctx, subscriptionId) {
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', subscriptionId), 'customer subscription');
    const months = CYCLE_MONTHS[sub.billing_cycle] || 1;
    const start = sub.billed_until ? addDays(sub.billed_until, 1) : sub.start_date || today(ctx);
    const end = periodEnd(start, months, Number((sub.start_date || start).slice(8, 10)));
    const language = get(ctx.db, 'SELECT language FROM contacts WHERE company_id = ? ORDER BY id LIMIT 1', sub.company_id)?.language || 'en';
    // A price announced for the renewal applies to the periods after the current term.
    const price = sub.next_price_cents !== null && sub.term_end && start > sub.term_end ? sub.next_price_cents : sub.price_cents;
    const pack = packOf(sub.users, price, sub.currency);
    const named = pack ? `${packName(pack, language)}: ` : '';
    const description = language === 'ar' ? `${named}اشتراك JAKH ERP، جميع التطبيقات: ${periodText(start, end, 'ar')}` : `${named}JAKH ERP subscription, all apps: ${periodText(start, end, 'en')}`;
    const id = createDraft(ctx, { kind: 'invoice', companyId: sub.company_id, subscriptionId, header: { language, currency: sub.currency, period_start: start, period_end: end },
      items: [{ description, quantity: sub.users, unit_cents: price * months }] });
    log(ctx, 'system', `Invoice drafted for ${periodText(start, end, 'en')}.`, { company_id: sub.company_id, subscription_id: subscriptionId });
    return { id };
  });
}

export function creditNoteFor(ctx, invoiceId) {
  return transaction(ctx.db, () => {
    const invoice = need(get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', invoiceId), 'invoice');
    if (invoice.kind !== 'invoice' || !['sent', 'paid'].includes(invoice.status)) throw new HttpError(400, 'Only an issued invoice can be credited.');
    const items = lines(ctx, invoiceId).map(({ description, quantity, unit_cents, discount_bp, tax_bp }) => ({ description, quantity, unit_cents, discount_bp, tax_bp }));
    const id = createDraft(ctx, { kind: 'credit_note', companyId: invoice.company_id, subscriptionId: invoice.subscription_id, sourceId: invoiceId,
      header: { language: invoice.language, currency: invoice.currency, contact_id: invoice.contact_id, period_start: invoice.period_start, period_end: invoice.period_end }, items });
    log(ctx, 'system', `Credit note drafted against invoice ${invoice.number}.`, { company_id: invoice.company_id, subscription_id: invoice.subscription_id });
    return { id };
  });
}

export function convertProforma(ctx, proformaId) {
  return transaction(ctx.db, () => {
    const proforma = need(get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', proformaId), 'proforma invoice');
    if (proforma.kind !== 'proforma' || proforma.status !== 'sent') throw new HttpError(400, 'Only an issued proforma invoice can become an invoice.');
    const items = lines(ctx, proformaId).map(({ description, quantity, unit_cents, discount_bp, tax_bp }) => ({ description, quantity, unit_cents, discount_bp, tax_bp }));
    const id = createDraft(ctx, { kind: 'invoice', companyId: proforma.company_id, subscriptionId: proforma.subscription_id, quoteId: proforma.quote_id, sourceId: proformaId,
      header: { language: proforma.language, currency: proforma.currency, contact_id: proforma.contact_id, period_start: proforma.period_start, period_end: proforma.period_end }, items });
    touch(ctx.db, 'invoices', proformaId, { status: 'converted' }, iso(ctx));
    log(ctx, 'system', `Invoice drafted from proforma ${proforma.number}.`, { company_id: proforma.company_id, subscription_id: proforma.subscription_id });
    return { id };
  });
}

// ---- Editing drafts and issuing -------------------------------------------------------------

export function updateInvoice(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(HEADER, input, { partial: true });
  return transaction(ctx.db, () => {
    const invoice = editable(ctx, id);
    const after = { ...invoice, ...values };
    if (after.due_date && after.due_date < after.issue_date) throw new FieldError('due_date', 'The due date is before the invoice date.');
    if (after.period_start && after.period_end && after.period_end < after.period_start) throw new FieldError('period_end', 'The period ends before it starts.');
    if (values.contact_id && get(ctx.db, 'SELECT company_id FROM contacts WHERE id = ?', values.contact_id)?.company_id !== invoice.company_id) {
      throw new FieldError('contact_id', 'Choose a contact of this customer.');
    }
    update(ctx.db, 'invoices', id, version, values, iso(ctx));
    return getInvoice(ctx, id);
  });
}

export function addInvoiceLine(ctx, id, input) {
  const version = requireVersion(input);
  return transaction(ctx.db, () => {
    const invoice = editable(ctx, id);
    const values = validate(LINE, { discount_bp: 0, tax_bp: defaultTaxBp(ctx, invoice.company_id), ...input });
    update(ctx.db, 'invoices', id, version, {}, iso(ctx));
    const position = (get(ctx.db, 'SELECT max(position) AS n FROM invoice_lines WHERE invoice_id = ?', id).n || 0) + 1;
    insert(ctx.db, 'invoice_lines', { ...values, discount_bp: values.discount_bp ?? 0, tax_bp: values.tax_bp ?? 0, invoice_id: id, position, created_at: iso(ctx) });
    storeTotal(ctx, id);
    return getInvoice(ctx, id);
  });
}

export function updateInvoiceLine(ctx, id, lineId, input) {
  const version = requireVersion(input);
  const values = validate(LINE, input, { partial: true });
  return transaction(ctx.db, () => {
    editable(ctx, id);
    need(get(ctx.db, 'SELECT id FROM invoice_lines WHERE id = ? AND invoice_id = ?', lineId, id), 'line');
    update(ctx.db, 'invoices', id, version, {}, iso(ctx));
    for (const key of ['discount_bp', 'tax_bp']) if (Object.hasOwn(values, key)) values[key] ??= 0;
    const keys = Object.keys(values);
    if (keys.length) run(ctx.db, `UPDATE invoice_lines SET ${keys.map(key => `${key} = ?`).join(', ')} WHERE id = ?`, ...keys.map(key => values[key]), lineId);
    storeTotal(ctx, id);
    return getInvoice(ctx, id);
  });
}

export function deleteInvoiceLine(ctx, id, lineId, input) {
  const version = requireVersion(input);
  return transaction(ctx.db, () => {
    editable(ctx, id);
    need(get(ctx.db, 'SELECT id FROM invoice_lines WHERE id = ? AND invoice_id = ?', lineId, id), 'line');
    update(ctx.db, 'invoices', id, version, {}, iso(ctx));
    run(ctx.db, 'DELETE FROM invoice_lines WHERE id = ?', lineId);
    storeTotal(ctx, id);
    return getInvoice(ctx, id);
  });
}

export function deleteDraftInvoice(ctx, id) {
  return transaction(ctx.db, () => {
    const invoice = editable(ctx, id);
    if (invoice.kind === 'invoice' && invoice.source_id) {
      const source = get(ctx.db, "SELECT id FROM invoices WHERE id = ? AND kind = 'proforma' AND status = 'converted'", invoice.source_id);
      if (source) touch(ctx.db, 'invoices', source.id, { status: 'sent' }, iso(ctx));
    }
    run(ctx.db, 'DELETE FROM invoices WHERE id = ?', id);
    log(ctx, 'system', `Draft ${INVOICE_KINDS[invoice.kind].toLowerCase()} deleted.`, { company_id: invoice.company_id, subscription_id: invoice.subscription_id });
    return { id };
  });
}

/** Number it, freeze who it is from and to, and make it count. */
export function issueInvoice(ctx, id, input) {
  const version = requireVersion(input);
  return transaction(ctx.db, () => {
    const invoice = editable(ctx, id);
    const items = lines(ctx, id);
    if (!items.length) throw new HttpError(400, 'Add at least one line first.');
    const company = get(ctx.db, 'SELECT id, name, address, trn, emirate, vat_treatment FROM companies WHERE id = ?', invoice.company_id);
    const head = letterhead(ctx.db);
    if (head.tax_number && invoice.kind !== 'proforma' && !company.address) throw new FieldError('company_address', "A tax invoice needs the customer's address. Add it on the company first.");
    const contact = invoice.contact_id ? get(ctx.db, 'SELECT id, name, title, email FROM contacts WHERE id = ?', invoice.contact_id) : null;
    const totals = invoiceTotals(items);
    if (invoice.kind === 'credit_note') {
      const source = get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', invoice.source_id);
      const done = settled(ctx, source.id);
      if (totals.total_cents > source.amount_cents - done.credited_cents) throw new HttpError(400, 'The credit note is more than what is left to credit on the invoice.');
    }
    // A draft nobody re-dated is dated the day it is issued (its payment term kept); a date chosen
    // on the draft, such as an invoice issued earlier elsewhere, is kept. The number's year is the date's.
    const dates = {};
    if (invoice.issue_date < today(ctx) && invoice.issue_date === dubaiDate(Date.parse(invoice.created_at))) {
      dates.issue_date = today(ctx);
      if (invoice.due_date) dates.due_date = addDays(today(ctx), Math.max(0, Math.round((Date.parse(invoice.due_date) - Date.parse(invoice.issue_date)) / 86400000)));
    }
    const number = nextNumber(ctx, 'invoices', SERIES[invoice.kind], (dates.issue_date || invoice.issue_date).slice(0, 4));
    update(ctx.db, 'invoices', id, version, { ...dates, number, status: 'sent', issued_at: iso(ctx), amount_cents: totals.total_cents, description: items[0].description,
      snapshot: JSON.stringify({ head, company, contact }) }, iso(ctx));
    if (invoice.kind === 'invoice' && invoice.subscription_id && invoice.period_end) {
      const sub = get(ctx.db, 'SELECT billed_until FROM subscriptions WHERE id = ?', invoice.subscription_id);
      if (!sub.billed_until || sub.billed_until < invoice.period_end) touch(ctx.db, 'subscriptions', invoice.subscription_id, { billed_until: invoice.period_end }, iso(ctx));
    }
    if (invoice.kind === 'credit_note') refresh(ctx, invoice.source_id);
    log(ctx, 'system', `${INVOICE_KINDS[invoice.kind]} ${number} issued: ${(totals.total_cents / 100).toFixed(2)} ${invoice.currency}.`,
      { company_id: invoice.company_id, subscription_id: invoice.subscription_id });
    return getInvoice(ctx, id);
  });
}

// ---- Payments and receipts -------------------------------------------------------------------

export function listPayments(ctx) {
  return { payments: all(ctx.db, `SELECT payments.*, companies.name AS company_name,
      (SELECT coalesce(sum(amount_cents), 0) FROM payment_allocations WHERE payment_id = payments.id) AS allocated_cents
    FROM payments JOIN companies ON companies.id = payments.company_id ORDER BY payments.date DESC, payments.id DESC LIMIT 1000`) };
}

export function recordPayment(ctx, input) {
  const values = validate(PAYMENT, { method: 'bank_transfer', date: today(ctx), ...input });
  if (!values.amount_cents) throw new FieldError('amount_cents', 'Enter the amount received.');
  const requested = Array.isArray(input.allocations) ? input.allocations : null;
  return transaction(ctx.db, () => {
    need(get(ctx.db, 'SELECT id FROM companies WHERE id = ?', values.company_id), 'customer');
    const open = all(ctx.db, "SELECT * FROM invoices WHERE company_id = ? AND kind = 'invoice' AND status = 'sent' AND currency = ? ORDER BY due_date, issue_date, id",
      values.company_id, values.currency).map(invoice => ({ ...invoice, ...balanceOf(ctx, invoice) }));
    const allocations = [];
    let left = values.amount_cents;
    if (requested) {
      for (const item of requested) {
        const invoiceId = r.id({ required: true })(item.invoice_id, 'allocations', 'Invoice');
        const cents = r.cents({ required: true })(item.amount_cents, 'allocations', 'Amount');
        const invoice = open.find(row => row.id === invoiceId);
        if (!invoice) throw new FieldError('allocations', 'Apply the payment only to open invoices of this customer in the same currency.');
        if (cents > invoice.balance_cents) throw new FieldError('allocations', `That is more than the balance of ${invoice.number}.`);
        if (cents > left) throw new FieldError('allocations', 'The amounts applied are more than the payment.');
        if (cents) allocations.push({ invoice, cents });
        invoice.balance_cents -= cents;   // the same invoice listed twice is checked against what is still open
        left -= cents;
      }
    } else {
      for (const invoice of open) {   // oldest first
        if (!left) break;
        const cents = Math.min(left, invoice.balance_cents);
        if (cents) allocations.push({ invoice, cents });
        left -= cents;
      }
    }
    const language = values.language || allocations[0]?.invoice.language || 'en';
    const number = nextNumber(ctx, 'payments', 'RC');
    const id = insert(ctx.db, 'payments', { ...values, language, number, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    for (const { invoice, cents } of allocations) {
      insert(ctx.db, 'payment_allocations', { payment_id: id, invoice_id: invoice.id, amount_cents: cents, created_at: iso(ctx) });
      refresh(ctx, invoice.id);
    }
    log(ctx, 'system', `Payment ${number} received: ${(values.amount_cents / 100).toFixed(2)} ${values.currency}${allocations.length ? ` for ${allocations.map(item => item.invoice.number).join(', ')}` : ''}.`,
      { company_id: values.company_id, subscription_id: allocations[0]?.invoice.subscription_id });
    return { id };
  });
}

export function getPayment(ctx, id) {
  const payment = need(get(ctx.db, 'SELECT * FROM payments WHERE id = ?', id), 'payment');
  const allocations = all(ctx.db, `SELECT payment_allocations.amount_cents, invoices.id AS invoice_id, invoices.number, invoices.issue_date, invoices.amount_cents AS invoice_total_cents
    FROM payment_allocations JOIN invoices ON invoices.id = payment_allocations.invoice_id WHERE payment_allocations.payment_id = ? ORDER BY invoices.issue_date`, id)
    .map(row => ({ ...row, balance_cents: balanceOf(ctx, get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', row.invoice_id)).balance_cents }));
  return {
    payment, allocations, head: letterhead(ctx.db),
    company: get(ctx.db, 'SELECT id, name, address, trn, emirate FROM companies WHERE id = ?', payment.company_id),
    contacts: all(ctx.db, 'SELECT id, name, email FROM contacts WHERE company_id = ? ORDER BY name COLLATE NOCASE', payment.company_id),
    emails: all(ctx.db, "SELECT id, to_address, subject, status, created_at FROM emails WHERE kind = 'receipt' AND record_id = ? ORDER BY id DESC", id),
  };
}

export function deletePayment(ctx, id) {
  return transaction(ctx.db, () => {
    const payment = need(get(ctx.db, 'SELECT * FROM payments WHERE id = ?', id), 'payment');
    const invoices = all(ctx.db, 'SELECT invoice_id FROM payment_allocations WHERE payment_id = ?', id).map(row => row.invoice_id);
    run(ctx.db, 'DELETE FROM payments WHERE id = ?', id);
    for (const invoiceId of invoices) {
      const invoice = get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', invoiceId);
      if (invoice?.status === 'paid') touch(ctx.db, 'invoices', invoiceId, { status: 'sent', paid_date: null }, iso(ctx));
      refresh(ctx, invoiceId);
    }
    log(ctx, 'system', `Payment ${payment.number} removed.`, { company_id: payment.company_id });
    return { id };
  });
}

/** Puts what is left of a payment on the customer's open invoices in its currency, oldest first. */
export function applyPayment(ctx, id) {
  return transaction(ctx.db, () => {
    const payment = need(get(ctx.db, 'SELECT * FROM payments WHERE id = ?', id), 'payment');
    let left = payment.amount_cents - get(ctx.db, 'SELECT coalesce(sum(amount_cents), 0) AS n FROM payment_allocations WHERE payment_id = ?', id).n;
    if (left <= 0) throw new HttpError(400, 'All of this payment is already applied to invoices.');
    const applied = [];
    for (const invoice of all(ctx.db, "SELECT * FROM invoices WHERE company_id = ? AND kind = 'invoice' AND status = 'sent' AND currency = ? ORDER BY due_date, issue_date, id", payment.company_id, payment.currency)) {
      const cents = Math.min(left, balanceOf(ctx, invoice).balance_cents);
      if (!cents) continue;
      insert(ctx.db, 'payment_allocations', { payment_id: id, invoice_id: invoice.id, amount_cents: cents, created_at: iso(ctx) });
      refresh(ctx, invoice.id);
      applied.push(invoice.number);
      left -= cents;
      if (!left) break;
    }
    if (!applied.length) throw new HttpError(400, `There is no open ${payment.currency} invoice to apply it to.`);
    log(ctx, 'system', `Payment ${payment.number} applied to ${applied.join(', ')}.`, { company_id: payment.company_id });
    return { id, applied, left_cents: left };
  });
}

/**
 * What a customer owes, per currency, as on the statement: issued invoices less credit notes and every
 * payment. held_cents is the part of the payments not applied to an invoice; a negative balance is credit.
 */
export function accountBalances(ctx, companyId) {
  const totals = new Map();
  const add = (currency, key, cents) => {
    const row = totals.get(currency) || { currency, balance_cents: 0, held_cents: 0 };
    row[key] += cents;
    totals.set(currency, row);
  };
  for (const row of all(ctx.db, "SELECT currency, kind, sum(amount_cents) AS n FROM invoices WHERE company_id = ? AND kind IN ('invoice', 'credit_note') AND status IN ('sent', 'paid') GROUP BY currency, kind", companyId)) {
    add(row.currency, 'balance_cents', row.kind === 'invoice' ? row.n : -row.n);
  }
  for (const row of all(ctx.db, `SELECT currency, sum(amount_cents) AS n, sum(amount_cents - (SELECT coalesce(sum(a.amount_cents), 0) FROM payment_allocations a WHERE a.payment_id = payments.id)) AS held
      FROM payments WHERE company_id = ? GROUP BY currency`, companyId)) {
    add(row.currency, 'balance_cents', -row.n);
    add(row.currency, 'held_cents', row.held);
  }
  return [...totals.values()].sort((a, b) => a.currency.localeCompare(b.currency));
}

// ---- Statement of account ---------------------------------------------------------------------

export function statement(ctx, companyId, { currency, language } = {}) {
  const company = need(get(ctx.db, 'SELECT id, name, address, trn, emirate FROM companies WHERE id = ?', companyId), 'company');
  const chosen = currency || get(ctx.db, "SELECT currency FROM invoices WHERE company_id = ? AND status != 'draft' GROUP BY currency ORDER BY count(*) DESC LIMIT 1", companyId)?.currency
    || businessSettings(ctx.db).default_currency;
  const currencies = currency ? [chosen] : [...new Set([chosen, ...all(ctx.db, `SELECT currency FROM invoices WHERE company_id = ? AND kind IN ('invoice', 'credit_note') AND status IN ('sent', 'paid')
    UNION SELECT currency FROM payments WHERE company_id = ?`, companyId, companyId).map(row => row.currency)])];
  const rowsOf = code => {
    const events = [
      ...all(ctx.db, "SELECT 'invoice' AS type, number, issue_date AS date, issued_at AS at, amount_cents AS debit_cents, 0 AS credit_cents FROM invoices WHERE company_id = ? AND kind = 'invoice' AND status IN ('sent', 'paid') AND currency = ?", companyId, code),
      ...all(ctx.db, "SELECT 'credit_note' AS type, number, issue_date AS date, issued_at AS at, 0 AS debit_cents, amount_cents AS credit_cents FROM invoices WHERE company_id = ? AND kind = 'credit_note' AND status = 'sent' AND currency = ?", companyId, code),
      ...all(ctx.db, "SELECT 'payment' AS type, number, date, created_at AS at, 0 AS debit_cents, amount_cents AS credit_cents FROM payments WHERE company_id = ? AND currency = ?", companyId, code),
    ].sort((a, b) => a.date.localeCompare(b.date) || String(a.at).localeCompare(String(b.at)));
    let balance = 0;
    return events.map(row => ({ ...row, balance_cents: (balance += row.debit_cents - row.credit_cents) }));
  };
  // One part per currency: amounts in different currencies are never added together.
  const sections = currencies.map(code => ({ currency: code, rows: rowsOf(code) }));
  return { company, rows: sections[0].rows, sections, currency: chosen, head: letterhead(ctx.db), today: today(ctx),
    language: language || get(ctx.db, 'SELECT language FROM contacts WHERE company_id = ? ORDER BY id LIMIT 1', companyId)?.language || 'en',
    contacts: all(ctx.db, 'SELECT id, name, email FROM contacts WHERE company_id = ? ORDER BY name COLLATE NOCASE', companyId) };
}

/** Totals for Today and Billing: issued, unpaid invoices only. */
export function receivables(ctx) {
  const day = today(ctx);
  const open = all(ctx.db, "SELECT * FROM invoices WHERE kind = 'invoice' AND status = 'sent'").map(invoice => ({ ...invoice, ...balanceOf(ctx, invoice) }));
  const usd = rows => rows.reduce((total, row) => total + Math.round(row.balance_cents / (CURRENCIES[row.currency] || 1)), 0);
  const overdue = open.filter(row => row.due_date && row.due_date < day);
  return { outstanding_usd_cents: usd(open), overdue_usd_cents: usd(overdue), overdue: overdue.length,
    drafts: get(ctx.db, "SELECT count(*) AS n FROM invoices WHERE status = 'draft'").n };
}

/** Output VAT for a period: issued invoices and credit notes (credit notes negative), in AED at the peg. */
export function vatReport(ctx, { from, to }) {
  const start = r.date({ required: true })(from, 'from', 'From');
  const end = r.date({ required: true })(to, 'to', 'To');
  if (end < start) throw new FieldError('to', 'The period ends before it starts.');
  const rows = all(ctx.db, `SELECT invoices.*, companies.name AS company_name FROM invoices JOIN companies ON companies.id = invoices.company_id
    WHERE invoices.kind IN ('invoice', 'credit_note') AND invoices.status IN ('sent', 'paid') AND invoices.issue_date BETWEEN ? AND ?
    ORDER BY invoices.issue_date, invoices.id`, start, end).map(invoice => {
    const totals = invoiceTotals(lines(ctx, invoice.id));
    const sign = invoice.kind === 'credit_note' ? -1 : 1;
    const snapshot = invoice.snapshot ? JSON.parse(invoice.snapshot) : {};
    const rate = CURRENCIES[invoice.currency] === 1 ? CURRENCIES.AED : 1;   // USD to AED at 3.6725; AED as is
    const aed = cents => Math.round(sign * cents * rate);
    // Each line counts at its own rate: one invoice can hold lines at 5% and lines without VAT.
    const netAt = test => totals.lines.filter(line => test(line.tax_bp || 0)).reduce((total, line) => total + line.net_cents, 0);
    const standard = aed(netAt(bp => bp === 500));
    const other = aed(netAt(bp => bp !== 500 && bp !== 0));
    return { id: invoice.id, number: invoice.number, kind: invoice.kind, issue_date: invoice.issue_date, company: invoice.company_name,
      customer_trn: snapshot.company?.trn || null, currency: invoice.currency, net_cents: sign * totals.net_cents, vat_cents: sign * totals.tax_cents,
      total_cents: sign * totals.total_cents, net_aed_fils: aed(totals.net_cents), vat_aed_fils: aed(totals.tax_cents),
      standard_rated_net_aed_fils: standard, other_rated_net_aed_fils: other, zero_rated_net_aed_fils: aed(totals.net_cents) - standard - other,
      rates: totals.rates.map(item => item.tax_bp) };
  });
  const sum = key => rows.reduce((total, row) => total + row[key], 0);
  return { from: start, to: end, rows, totals: { net_aed_fils: sum('net_aed_fils'), vat_aed_fils: sum('vat_aed_fils'),
    standard_rated_net_aed_fils: sum('standard_rated_net_aed_fils'), other_rated_net_aed_fils: sum('other_rated_net_aed_fils'),
    zero_rated_net_aed_fils: sum('zero_rated_net_aed_fils') } };
}

export function vatCsv(report) {
  const cell = value => {
    let text = value === null || value === undefined ? '' : String(value);
    // A customer name like "=HYPERLINK(…)" (website form, CSV import) must not run in a spreadsheet;
    // amounts such as -12.50 (credit notes) stay numbers.
    if (/^[=+\-@\t\r]/.test(text) && !/^-\d+(\.\d+)?$/.test(text)) text = `'${text}`;
    return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  const header = ['number', 'type', 'issue_date', 'customer', 'customer_trn', 'currency', 'net', 'vat', 'total', 'net_aed', 'vat_aed', 'net_aed_at_5', 'net_aed_zero_or_no_vat', 'net_aed_other_rates'];
  const rows = report.rows.map(row => [row.number, row.kind, row.issue_date, row.company, row.customer_trn, row.currency, (row.net_cents / 100).toFixed(2),
    (row.vat_cents / 100).toFixed(2), (row.total_cents / 100).toFixed(2), (row.net_aed_fils / 100).toFixed(2), (row.vat_aed_fils / 100).toFixed(2),
    ...[row.standard_rated_net_aed_fils, row.zero_rated_net_aed_fils, row.other_rated_net_aed_fils].map(fils => (fils / 100).toFixed(2))]);
  return `\ufeff${[header, ...rows].map(row => row.map(cell).join(',')).join('\r\n')}\r\n`;
}

export function invoiceHistory(ctx, invoice) {
  return activities(ctx, 'company_id', invoice.company_id).filter(item => item.body.includes(invoice.number)).slice(0, 50);
}
