// Business operations. Every change runs in one transaction and leaves a line
// in the activity timeline; edits carry the version the user saw (409 if stale).
import { all, get, insert, run, settings, setSetting, touch, transaction, update } from './db.mjs';
import {
  ACTIVITY_KINDS, BILLED_SUBSCRIPTION_STATUSES, BILLING_CYCLES, COMPANY_SIZES, CURRENCIES, CYCLE_MONTHS,
  EMIRATES, ENQUIRY_KINDS, ENQUIRY_STATUSES, IMPLEMENTATION_STAGES, LANGUAGES, LINE_FREQUENCIES, LINE_TEMPLATES,
  LOGGED_ACTIVITY_KINDS, LOST_REASONS, OPEN_ENQUIRY_STATUSES, OPEN_QUOTE_STATUSES, OPEN_STAGES, QUOTE_INTRO, QUOTE_STATUSES, ROLES,
  SEGMENTS, SOURCE_BY_KIND, SOURCES, STAGE_IDS, SUBSCRIPTION_STATUSES, VAT_TREATMENTS, AUTO_INVOICE, CONTRACT_BASES, SCOPE_SECTIONS, addDays, monthlyCents, quoteTotals, replyDueAt,
  toUsdCents,
} from './domain.mjs';
import { FieldError, HttpError, requireVersion, rules as r, validate } from './validate.mjs';
import { activities, businessSettings, defaults, iso, like, log, need, nextNumber, query, today, withPackPrice } from './common.mjs';
import { USER_PACKS, packName, packOf, packTerms } from '../public/pricing.js';
import { accountBalances, defaultTaxBp, letterhead, receivables } from './billing.mjs';
import { customerDocuments, maintenance, milestones, serviceNotes } from './service.mjs';
import { lifecycle, renewalsAndUsage } from './lifecycle.mjs';
import { syncMrr } from './mrr.mjs';
import { AGREEMENT_KEY, AGREEMENT_TITLE, AGREEMENT_V1, fill, orderTerms } from './legal.mjs';

export { businessSettings };

const OPEN_STAGE_CHOICES = Object.fromEntries(OPEN_STAGES.map(id => [id, STAGE_IDS[id]]));
const ENQUIRY_EDIT_STATUSES = Object.fromEntries(Object.entries(ENQUIRY_STATUSES).filter(([id]) => id !== 'converted'));
const LOGGED_KINDS = Object.fromEntries(LOGGED_ACTIVITY_KINDS.map(id => [id, ACTIVITY_KINDS[id]]));
const READABLE_DATE = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Dubai' });

const COMPANY = {
  name: ['Company name', r.line(160, { required: true })],
  segment: ['Type of contractor', r.choice(SEGMENTS)],
  size: ['Company size', r.choice(COMPANY_SIZES)],
  emirate: ['Emirate', r.choice(EMIRATES)],
  website: ['Website', r.host()],
  phone: ['Phone', r.phone()],
  address: ['Billing address', r.text(500)],
  trn: ['Tax registration number (TRN)', r.line(20)],
  vat_treatment: ['VAT', r.choice(VAT_TREATMENTS)],
  notes: ['Notes', r.text(20000)],
  archived: ['Archived', r.bool()],
};
const CONTACT = {
  company_id: ['Company', r.id()],
  name: ['Name', r.line(120, { required: true, min: 2 })],
  title: ['Job title', r.line(120)],
  role: ['Role', r.choice(ROLES)],
  email: ['Email', r.email()],
  phone: ['Phone', r.phone()],
  language: ['Language', r.choice(LANGUAGES)],
  notes: ['Notes', r.text(5000)],
};
const DEAL = {
  title: ['Deal name', r.line(160, { required: true })],
  contact_id: ['Main contact', r.id()],
  owner_id: ['Sales Person', r.id()],
  stage: ['Stage', r.choice(OPEN_STAGE_CHOICES, { required: true })],
  source: ['Source', r.choice(SOURCES, { required: true })],
  users: ['Users', r.integer(1, 100000)],
  price_cents: ['Price per user per month', r.cents({ required: true, max: 1_000_000_00 })],
  currency: ['Currency', r.choice(CURRENCIES, { required: true })],
  implementation_cents: ['Implementation fee', r.cents()],
  expected_close: ['Expected close', r.date()],
  demo_at: ['Demo', r.instant()],
  next_step: ['Next step', r.text(2000)],
  next_step_date: ['Next step date', r.date()],
  notes: ['Notes', r.text(20000)],
};
const SUBSCRIPTION = {
  status: ['Status', r.choice(SUBSCRIPTION_STATUSES, { required: true })],
  users: ['Users', r.integer(1, 100000, { required: true })],
  price_cents: ['Price per user per month', r.cents({ required: true, max: 1_000_000_00 })],
  currency: ['Currency', r.choice(CURRENCIES, { required: true })],
  billing_cycle: ['Billing', r.choice(BILLING_CYCLES, { required: true })],
  start_date: ['Subscription start', r.date()],
  implementation_stage: ['Implementation', r.choice(IMPLEMENTATION_STAGES, { required: true })],
  go_live_target: ['Go-live target', r.date()],
  system_address: ['System address', r.host()],
  amc_hours: ['Maintenance hours a year', r.integer(0, 2000)],
  next_step: ['Next step', r.text(2000)],
  next_step_date: ['Next step date', r.date()],
  notes: ['Notes', r.text(20000)],
};
const SETTINGS = {
  business_name: ['Business name', r.line(80, { required: true })],
  default_currency: ['Default currency', r.choice(CURRENCIES, { required: true })],
  invoice_prefix: ['Invoice number prefix', r.line(12, { required: true })],
  legal_name: ['Legal name', r.line(120, { required: true })],
  business_address: ['Address', r.text(500)],
  business_email: ['Email on quotations', r.email()],
  business_phone: ['Phone on quotations', r.phone()],
  business_website: ['Website', r.host()],
  tax_number: ['Tax registration number', r.line(40)],
  quote_validity_days: ['Quotations valid for (days)', r.integer(1, 365, { required: true })],
  quote_tax_label: ['Tax name', r.line(30)],
  vat_rate_bp: ['VAT rate', r.integer(0, 10000, { required: true })],
  payment_terms_days: ['Invoices due after (days)', r.integer(0, 120, { required: true })],
  notice_days: ['Notice before renewal (days)', r.integer(1, 180, { required: true })],
  suspension_days: ['Overdue days before suspension', r.integer(1, 180, { required: true })],
  export_days: ['Days to collect the final backup', r.integer(7, 180, { required: true })],
  jurisdiction: ['Governing law', r.line(120, { required: true })],
  courts: ['Courts', r.line(120, { required: true })],
  bank_name: ['Bank', r.line(80)],
  bank_account_name: ['Account name', r.line(120)],
  bank_iban: ['IBAN', r.line(40)],
  bank_swift: ['SWIFT/BIC', r.line(20)],
  auto_invoice: ['Subscription invoices', r.choice(AUTO_INVOICE, { required: true })],
  auto_invoice_days: ['Days before the period starts', r.integer(0, 31, { required: true })],
  reminders_enabled: ['Payment reminders', r.choice({ 1: 'On', 0: 'Off' }, { required: true })],
  quote_terms_en: ['Terms (English)', r.text(4000)],
  quote_terms_ar: ['Terms (Arabic)', r.text(4000)],
  inbound_address: ['Support address for replies', r.email()],
  meeting_link: ['Video meeting link', r.httpsUrl()],
  demo_minutes: ['Demo length (minutes)', r.integer(15, 240, { required: true })],
  booking_url: ['Booking page', r.httpsUrl()],
  spam_retention_days: ['Delete spam after (days)', r.integer(7, 3650, { required: true })],
  demo_access_days: ['Demo access for (days)', r.integer(1, 14, { required: true })],
  support_phone: ['Phone for urgent requests', r.phone()],
  support_hours_en: ['Support hours (English)', r.text(500)],
  support_hours_ar: ['Support hours (Arabic)', r.text(500)],
  support_times_en: ['Answer times (English)', r.text(1000)],
  support_times_ar: ['Answer times (Arabic)', r.text(1000)],
  named_contacts: ['Support contacts per customer', r.integer(1, 50, { required: true })],
  contract_basis: ['Contract of an order', r.choice(CONTRACT_BASES, { required: true })],
};
const QUOTE = {
  contact_id: ['Contact', r.id()],
  language: ['Language', r.choice(LANGUAGES, { required: true })],
  currency: ['Currency', r.choice(CURRENCIES, { required: true })],
  issue_date: ['Date', r.date({ required: true })],
  valid_until: ['Valid until', r.date()],
  billing_cycle: ['Billing', r.choice(BILLING_CYCLES, { required: true })],
  term_months: ['First term (months)', r.integer(1, 60, { required: true })],
  tax_bp: ['Tax rate', r.integer(0, 10000, { required: true })],
  tax_label: ['Tax name', r.line(30)],
  intro: ['Introduction', r.text(2000)],
  terms: ['Terms', r.text(4000)],
  notes: ['Internal notes', r.text(5000)],
};
const QUOTE_LINE = {
  description: ['Description', r.line(200, { required: true })],
  frequency: ['Charged', r.choice(LINE_FREQUENCIES, { required: true })],
  quantity: ['Quantity', r.integer(1, 100000, { required: true })],
  unit_cents: ['Unit price', r.cents({ required: true, max: 1_000_000_00 })],
  discount_bp: ['Discount', r.integer(0, 10000)],
};

function changes(before, after, labels) {
  return Object.keys(after).filter(key => labels[key] && (before[key] ?? null) !== (after[key] ?? null));
}

// ---- Enquiries -------------------------------------------------------------

function withDue(row) {
  return row && { ...row, reply_due_at: replyDueAt(row.received_at) };
}

export function listEnquiries(ctx, { status = 'open', kind = '', q = '' } = {}) {
  const where = [];
  const params = [];
  if (status === 'open') where.push(`status IN (${OPEN_ENQUIRY_STATUSES.map(() => '?').join(', ')})`), params.push(...OPEN_ENQUIRY_STATUSES);
  else if (Object.hasOwn(ENQUIRY_STATUSES, status)) where.push('status = ?'), params.push(status);
  if (kind === 'sales') where.push("(kind IN ('demo', 'referral') OR (kind = 'contact' AND contact_topic IN ('sales', 'implementation')))");
  if (Object.hasOwn(ENQUIRY_KINDS, kind)) where.push('kind = ?'), params.push(kind);
  const group = where.filter(clause => !clause.startsWith('status'));
  const groupParams = Object.hasOwn(ENQUIRY_KINDS, kind) ? [kind] : [];
  const search = query(q);
  if (search) where.push("(name LIKE ? ESCAPE '\\' OR email LIKE ? ESCAPE '\\' OR company LIKE ? ESCAPE '\\')"), params.push(like(search), like(search), like(search));
  const rows = all(ctx.db, `SELECT id, kind, origin, name, email, company, phone, status, received_at, replied_at, follow_up_date, deal_id, language, substr(message, 1, 160) AS preview
    FROM enquiries ${where.length ? `WHERE ${where.join(' AND ')}` : ''} ORDER BY received_at DESC, id DESC LIMIT 300`, ...params);
  const counts = Object.fromEntries(all(ctx.db, `SELECT status, count(*) AS n FROM enquiries ${group.length ? 'WHERE ' + group.join(' AND ') : ''} GROUP BY status`, ...groupParams).map(row => [row.status, row.n]));
  return { enquiries: rows.map(withDue), counts };
}

export function getEnquiry(ctx, id) {
  const enquiry = withDue(need(get(ctx.db, 'SELECT * FROM enquiries WHERE id = ?', id), 'enquiry'));
  return {
    enquiry,
    earlier: all(ctx.db, 'SELECT id, kind, status, received_at FROM enquiries WHERE email = ? AND id != ? ORDER BY received_at DESC LIMIT 20', enquiry.email, id),
    contact: enquiry.contact_id ? get(ctx.db, `SELECT contacts.id, contacts.name, contacts.company_id, companies.name AS company_name FROM contacts
      LEFT JOIN companies ON companies.id = contacts.company_id WHERE contacts.id = ?`, enquiry.contact_id) : null,
    deal: enquiry.deal_id ? get(ctx.db, 'SELECT id, title, stage FROM deals WHERE id = ?', enquiry.deal_id) : null,
    companies: enquiry.company ? all(ctx.db, "SELECT id, name FROM companies WHERE archived = 0 AND name LIKE ? ESCAPE '\\' ORDER BY name LIMIT 5", like(enquiry.company)) : [],
    activities: activities(ctx, 'enquiry_id', id),
  };
}

export function updateEnquiry(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate({
    status: ['Status', r.choice(ENQUIRY_EDIT_STATUSES, { required: true })],
    follow_up_date: ['Follow up on', r.date()],
    notes: ['Internal notes', r.text(5000)],
  }, input, { partial: true });
  return transaction(ctx.db, () => {
    const before = need(get(ctx.db, 'SELECT * FROM enquiries WHERE id = ?', id), 'enquiry');
    if (before.status === 'converted' && values.status && values.status !== 'converted') throw new HttpError(400, 'This enquiry is already a deal. Change the deal instead.');
    if (values.status === 'replied' && !before.replied_at) values.replied_at = iso(ctx);
    update(ctx.db, 'enquiries', id, version, values, iso(ctx));
    const links = { enquiry_id: id, contact_id: before.contact_id };
    if (values.status && values.status !== before.status) log(ctx, 'system', `Status: ${ENQUIRY_STATUSES[before.status]} → ${ENQUIRY_STATUSES[values.status]}.`, links);
    if (Object.hasOwn(values, 'follow_up_date') && values.follow_up_date !== before.follow_up_date) {
      log(ctx, 'system', values.follow_up_date ? `Follow up on ${values.follow_up_date}.` : 'Follow-up date cleared.', links);
    }
    return getEnquiry(ctx, id);
  });
}

/** Field errors from a nested part of a form name that part: company_name, contact_email. */
function scoped(prefix, work) {
  try {
    return work();
  } catch (error) {
    if (error instanceof FieldError) error.extra.field = `${prefix}_${error.extra.field}`;
    throw error;
  }
}

function findOrCreateCompany(ctx, input, fallback = {}) {
  if (input.company_id !== undefined && input.company_id !== null && input.company_id !== '') {
    const id = r.id({ required: true })(input.company_id, 'company_id', 'Company');
    return need(get(ctx.db, 'SELECT id, name FROM companies WHERE id = ?', id), 'company').id;
  }
  const values = scoped('company', () => validate(COMPANY, { ...fallback, ...input.company }));
  const same = get(ctx.db, 'SELECT id FROM companies WHERE name = ? COLLATE NOCASE AND archived = 0', values.name);
  if (same) return same.id;
  const id = insert(ctx.db, 'companies', { ...values, vat_treatment: values.vat_treatment ?? 'standard', archived: values.archived ?? 0, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
  log(ctx, 'system', 'Company added.', { company_id: id });
  return id;
}

export function convertEnquiry(ctx, id, input) {
  const version = requireVersion(input);
  return transaction(ctx.db, () => {
    const enquiry = need(get(ctx.db, 'SELECT * FROM enquiries WHERE id = ?', id), 'enquiry');
    if (enquiry.version !== version) throw new HttpError(409, 'This enquiry was changed somewhere else. It has been reloaded; please try again.');
    if (enquiry.status === 'converted' && enquiry.deal_id) throw new HttpError(400, 'This enquiry is already a deal.');
    const companyId = findOrCreateCompany(ctx, input, { name: enquiry.company, size: enquiry.company_size });
    const contactValues = scoped('contact', () => validate(CONTACT, { name: enquiry.name, email: enquiry.email, phone: enquiry.phone, role: enquiry.role, language: enquiry.language, ...input.contact, company_id: companyId }));
    let contactId = null;
    const known = enquiry.contact_id ? get(ctx.db, 'SELECT id, company_id FROM contacts WHERE id = ?', enquiry.contact_id) : null;
    if (known && known.company_id === companyId) contactId = known.id;
    if (!contactId && contactValues.email) contactId = get(ctx.db, 'SELECT id FROM contacts WHERE company_id = ? AND email = ?', companyId, contactValues.email)?.id ?? null;
    if (!contactId) {
      contactId = insert(ctx.db, 'contacts', { ...contactValues, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
      log(ctx, 'system', `Contact ${contactValues.name} added.`, { company_id: companyId, contact_id: contactId });
    }
    const base = defaults(ctx);
    const dealValues = scoped('deal', () => {
      const values = validate(DEAL, {
        title: enquiry.company ? `${enquiry.company} — JAKH ERP` : `${enquiry.name} — JAKH ERP`, stage: enquiry.kind === 'demo' ? 'demo' : 'qualified',
        source: SOURCE_BY_KIND[enquiry.kind], currency: base.currency, ...withPackPrice(ctx, input.deal || {}), contact_id: contactId,
      });
      checkOwner(ctx, values.owner_id);
      return values;
    });
    const dealId = insert(ctx.db, 'deals', { ...dealValues, company_id: companyId, stage_changed_at: iso(ctx), created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    log(ctx, 'system', `Deal created from the ${ENQUIRY_KINDS[enquiry.kind].toLowerCase()} received ${READABLE_DATE.format(new Date(enquiry.received_at))}:\n\n${enquiry.message}`,
      { company_id: companyId, contact_id: contactId, deal_id: dealId, enquiry_id: id });
    run(ctx.db, 'UPDATE activities SET company_id = ?, contact_id = COALESCE(contact_id, ?) WHERE enquiry_id = ?', companyId, contactId, id);
    touch(ctx.db, 'enquiries', id, { status: 'converted', deal_id: dealId, contact_id: contactId, replied_at: enquiry.replied_at }, iso(ctx));
    return { dealId };
  });
}

// ---- Companies and contacts --------------------------------------------------

export function listCompanies(ctx, { q = '', archived = false } = {}) {
  const search = query(q);
  return all(ctx.db, `SELECT companies.id, companies.name, companies.segment, companies.size, companies.emirate, companies.archived, companies.updated_at,
      (SELECT count(*) FROM contacts WHERE contacts.company_id = companies.id) AS contacts,
      (SELECT count(*) FROM deals WHERE deals.company_id = companies.id AND deals.stage IN (${OPEN_STAGES.map(() => '?').join(', ')})) AS open_deals,
      (SELECT status FROM subscriptions WHERE subscriptions.company_id = companies.id ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'onboarding' THEN 1 WHEN 'paused' THEN 2 ELSE 3 END LIMIT 1) AS customer_status,
      (SELECT max(occurred_at) FROM activities WHERE activities.company_id = companies.id AND activities.kind != 'system') AS last_contact
    FROM companies WHERE archived = ? ${search ? "AND (companies.name LIKE ? ESCAPE '\\' OR EXISTS (SELECT 1 FROM contacts WHERE contacts.company_id = companies.id AND (contacts.name LIKE ? ESCAPE '\\' OR contacts.email LIKE ? ESCAPE '\\')))" : ''}
    ORDER BY companies.name COLLATE NOCASE LIMIT 1000`, ...OPEN_STAGES, archived ? 1 : 0, ...(search ? [like(search), like(search), like(search)] : []));
}

export function getCompany(ctx, id) {
  const company = need(get(ctx.db, 'SELECT * FROM companies WHERE id = ?', id), 'company');
  return {
    company,
    contacts: all(ctx.db, `SELECT contacts.*, portal_users.active AS portal_active, portal_users.role AS portal_role, portal_users.main_contact AS portal_main, portal_users.named_contact AS portal_named, portal_users.totp_enabled AS portal_two_step, portal_users.last_login_at AS portal_last_login, portal_users.invited_at AS portal_invited_at
      FROM contacts LEFT JOIN portal_users ON portal_users.contact_id = contacts.id WHERE contacts.company_id = ? ORDER BY contacts.name COLLATE NOCASE`, id),
    deals: all(ctx.db, 'SELECT id, title, stage, users, price_cents, currency, next_step, next_step_date, expected_close, closed_at, updated_at FROM deals WHERE company_id = ? ORDER BY updated_at DESC', id)
      .map(deal => ({ ...deal, monthly_cents: monthlyCents(deal.users, deal.price_cents) })),
    subscriptions: all(ctx.db, 'SELECT * FROM subscriptions WHERE company_id = ? ORDER BY created_at DESC', id).map(withMonthly),
    invoices: all(ctx.db, 'SELECT * FROM invoices WHERE company_id = ? ORDER BY issue_date DESC, id DESC', id),
    quotes: quoteSummaries(ctx, 'WHERE quotes.company_id = ?', [id]),
    payments: all(ctx.db, 'SELECT id, number, date, amount_cents, currency, method FROM payments WHERE company_id = ? ORDER BY date DESC, id DESC', id),
    enquiries: all(ctx.db, `SELECT id, kind, status, received_at, name FROM enquiries WHERE contact_id IN (SELECT id FROM contacts WHERE company_id = ?)
      OR deal_id IN (SELECT id FROM deals WHERE company_id = ?) ORDER BY received_at DESC`, id, id),
    shared: customerDocuments(ctx, id),
    balances: accountBalances(ctx, id),
    activities: activities(ctx, 'company_id', id),
  };
}

export function createCompany(ctx, input) {
  const values = validate(COMPANY, input);
  return transaction(ctx.db, () => {
    if (get(ctx.db, 'SELECT id FROM companies WHERE name = ? COLLATE NOCASE AND archived = 0', values.name)) {
      throw new FieldError('name', 'A company with this name already exists.');
    }
    const id = insert(ctx.db, 'companies', { ...values, vat_treatment: values.vat_treatment ?? 'standard', archived: values.archived ?? 0, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    log(ctx, 'system', 'Company added.', { company_id: id });
    return { id };
  });
}

export function updateCompany(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(COMPANY, input, { partial: true });
  if (Object.hasOwn(values, 'vat_treatment')) values.vat_treatment ??= 'standard';
  return transaction(ctx.db, () => {
    const before = need(get(ctx.db, 'SELECT * FROM companies WHERE id = ?', id), 'company');
    if (values.name && values.name.toLowerCase() !== before.name.toLowerCase()
        && get(ctx.db, 'SELECT id FROM companies WHERE name = ? COLLATE NOCASE AND archived = 0 AND id != ?', values.name, id)) {
      throw new FieldError('name', 'A company with this name already exists.');
    }
    update(ctx.db, 'companies', id, version, values, iso(ctx));
    if (Object.hasOwn(values, 'archived') && values.archived !== before.archived) log(ctx, 'system', values.archived ? 'Company archived.' : 'Company restored.', { company_id: id });
    if (values.name && values.name !== before.name) log(ctx, 'system', `Renamed from ${before.name}.`, { company_id: id });
    return { id };
  });
}

export function createContact(ctx, input) {
  const values = validate(CONTACT, input);
  return transaction(ctx.db, () => {
    if (values.company_id) need(get(ctx.db, 'SELECT id FROM companies WHERE id = ?', values.company_id), 'company');
    const id = insert(ctx.db, 'contacts', { ...values, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    log(ctx, 'system', `Contact ${values.name} added.`, { company_id: values.company_id, contact_id: id });
    return { id };
  });
}

export function updateContact(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(CONTACT, input, { partial: true });
  return transaction(ctx.db, () => {
    if (values.company_id) need(get(ctx.db, 'SELECT id FROM companies WHERE id = ?', values.company_id), 'company');
    const before = need(get(ctx.db, 'SELECT * FROM contacts WHERE id = ?', id), 'contact');
    update(ctx.db, 'contacts', id, version, values, iso(ctx));
    // Portal access belongs to one company and one address: moving the person or changing the
    // address ends it (sessions and sign-in links too). Inviting them again gives it back.
    const moved = values.company_id !== undefined && (values.company_id ?? null) !== (before.company_id ?? null);
    const readdressed = values.email !== undefined && String(values.email || '').toLowerCase() !== String(before.email || '').toLowerCase();
    const account = (moved || readdressed) && get(ctx.db, 'SELECT id, active FROM portal_users WHERE contact_id = ?', id);
    if (account) {
      run(ctx.db, 'UPDATE portal_users SET active = 0, company_id = COALESCE(?, company_id) WHERE id = ?', moved ? values.company_id ?? null : null, account.id);
      run(ctx.db, 'DELETE FROM portal_sessions WHERE portal_user_id = ?', account.id);
      run(ctx.db, 'DELETE FROM portal_tokens WHERE portal_user_id = ?', account.id);
      if (account.active) log(ctx, 'system', `Portal access for ${before.name} ended: ${moved ? 'moved to another company' : 'email address changed'}. Invite them again if they still need it.`, { company_id: before.company_id, contact_id: id });
    }
    return { id };
  });
}

export function deleteContact(ctx, id) {
  return transaction(ctx.db, () => {
    const contact = need(get(ctx.db, 'SELECT * FROM contacts WHERE id = ?', id), 'contact');
    run(ctx.db, 'DELETE FROM contacts WHERE id = ?', id);
    log(ctx, 'system', `Contact ${contact.name} removed.`, { company_id: contact.company_id });
    return { id };
  });
}

// ---- Deals -------------------------------------------------------------------

function withMonthly(row) {
  // A subscription's usage key is a secret for its customer's system: never sent to the browser.
  const { usage_key: key, ...rest } = row;
  return { ...rest, monthly_cents: monthlyCents(row.users, row.price_cents), ...(key !== undefined ? { usage_connected: Boolean(key) } : {}) };
}

function checkOwner(ctx, ownerId) {
  if (ownerId && !get(ctx.db, 'SELECT id FROM users WHERE id = ? AND active = 1', ownerId)) throw new FieldError('owner_id', 'Choose someone on the team.');
}

export function listDeals(ctx, { stage = 'open', source = '', q = '', owner = '' } = {}) {
  const where = [];
  const params = [];
  if (owner === 'me') where.push('deals.owner_id = ?'), params.push(ctx.user?.id ?? 0);
  else if (/^\d+$/.test(owner)) where.push('deals.owner_id = ?'), params.push(Number(owner));
  if (stage === 'open') where.push(`deals.stage IN (${OPEN_STAGES.map(() => '?').join(', ')})`), params.push(...OPEN_STAGES);
  else if (Object.hasOwn(STAGE_IDS, stage)) where.push('deals.stage = ?'), params.push(stage);
  if (Object.hasOwn(SOURCES, source)) where.push('deals.source = ?'), params.push(source);
  const search = query(q);
  if (search) where.push("(deals.title LIKE ? ESCAPE '\\' OR companies.name LIKE ? ESCAPE '\\' OR contacts.name LIKE ? ESCAPE '\\')"), params.push(like(search), like(search), like(search));
  const deals = all(ctx.db, `SELECT deals.id, deals.title, deals.stage, deals.source, deals.users, deals.price_cents, deals.currency, deals.expected_close, deals.demo_at,
      deals.next_step, deals.next_step_date, deals.stage_changed_at, deals.closed_at, deals.lost_reason, deals.updated_at, deals.version,
      deals.company_id, deals.owner_id, companies.name AS company_name, contacts.name AS contact_name, owners.name AS owner_name
    FROM deals JOIN companies ON companies.id = deals.company_id LEFT JOIN contacts ON contacts.id = deals.contact_id LEFT JOIN users owners ON owners.id = deals.owner_id
    ${where.length ? `WHERE ${where.join(' AND ')}` : ''}
    ORDER BY CASE WHEN deals.next_step_date IS NULL THEN 1 ELSE 0 END, deals.next_step_date, deals.updated_at DESC LIMIT 1000`, ...params);
  const closed = Object.fromEntries(all(ctx.db, "SELECT stage, count(*) AS n FROM deals WHERE stage IN ('won', 'lost') GROUP BY stage").map(row => [row.stage, row.n]));
  return { deals: deals.map(withMonthly), closed };
}

export function getDeal(ctx, id) {
  const deal = withMonthly(need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', id), 'deal'));
  return {
    deal,
    company: get(ctx.db, 'SELECT id, name, segment, size, emirate, website, phone FROM companies WHERE id = ?', deal.company_id),
    contact: deal.contact_id ? get(ctx.db, 'SELECT * FROM contacts WHERE id = ?', deal.contact_id) : null,
    owner: deal.owner_id ? get(ctx.db, 'SELECT id, name FROM users WHERE id = ?', deal.owner_id) : null,
    demo_access: all(ctx.db, 'SELECT id, email, name, language, status, granted_at, expires_at, last_login_at, checked_at, ended_at FROM demo_access WHERE deal_id = ? ORDER BY granted_at DESC', id),
    contacts: all(ctx.db, 'SELECT id, name, title, email, phone, language FROM contacts WHERE company_id = ? ORDER BY name COLLATE NOCASE', deal.company_id),
    enquiries: all(ctx.db, 'SELECT id, kind, received_at, message FROM enquiries WHERE deal_id = ? ORDER BY received_at', id),
    subscription: get(ctx.db, 'SELECT id, status, implementation_stage FROM subscriptions WHERE deal_id = ?', id) || null,
    quotes: quoteSummaries(ctx, 'WHERE quotes.deal_id = ?', [id]),
    activities: activities(ctx, 'deal_id', id),
  };
}

export function createDeal(ctx, input) {
  const base = defaults(ctx);
  const values = validate(DEAL, { currency: base.currency, stage: 'new', owner_id: ctx.user?.id ?? null, ...withPackPrice(ctx, input) });
  return transaction(ctx.db, () => {
    checkOwner(ctx, values.owner_id);
    const companyId = findOrCreateCompany(ctx, input);
    if (values.contact_id && get(ctx.db, 'SELECT company_id FROM contacts WHERE id = ?', values.contact_id)?.company_id !== companyId) {
      throw new FieldError('contact_id', 'Choose a contact from this company.');
    }
    const id = insert(ctx.db, 'deals', { ...values, company_id: companyId, stage_changed_at: iso(ctx), created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    log(ctx, 'system', `Deal created in ${STAGE_IDS[values.stage]}.`, { company_id: companyId, deal_id: id, contact_id: values.contact_id });
    return { id };
  });
}

export function updateDeal(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(DEAL, input, { partial: true });
  return transaction(ctx.db, () => {
    const before = need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', id), 'deal');
    if (!OPEN_STAGES.includes(before.stage) && Object.keys(values).some(key => ['stage', 'users', 'price_cents', 'currency'].includes(key))) {
      throw new HttpError(400, before.stage === 'won' ? 'This deal is won. Change the customer subscription instead.' : 'Reopen this deal before changing it.');
    }
    if (values.contact_id && get(ctx.db, 'SELECT company_id FROM contacts WHERE id = ?', values.contact_id)?.company_id !== before.company_id) {
      throw new FieldError('contact_id', 'Choose a contact from this company.');
    }
    if (values.stage && values.stage !== before.stage) values.stage_changed_at = iso(ctx);
    const ownerChanged = Object.hasOwn(values, 'owner_id') && values.owner_id !== before.owner_id;
    if (ownerChanged) checkOwner(ctx, values.owner_id);
    update(ctx.db, 'deals', id, version, values, iso(ctx));
    const links = { company_id: before.company_id, deal_id: id };
    if (ownerChanged) {
      const name = userId => get(ctx.db, 'SELECT name FROM users WHERE id = ?', userId)?.name || 'nobody';
      log(ctx, 'system', `Sales Person: ${name(before.owner_id)} → ${name(values.owner_id)}.`, links);
    }
    if (values.stage && values.stage !== before.stage) log(ctx, 'system', `Stage: ${STAGE_IDS[before.stage]} → ${STAGE_IDS[values.stage]}.`, links);
    if (Object.hasOwn(values, 'demo_at') && values.demo_at !== before.demo_at && values.demo_at) log(ctx, 'system', 'Demo scheduled.', { ...links, occurred_at: iso(ctx) });
    const money = changes(before, values, { users: 1, price_cents: 1, currency: 1 });
    if (money.length) log(ctx, 'system', 'Users or price changed.', links);
    return { id };
  });
}

function completeStep(ctx, table, id, input, linksFor) {
  const version = requireVersion(input);
  const next = validate({ next_step: ['Next step', r.text(2000)], next_step_date: ['Next step date', r.date()] }, input);
  return transaction(ctx.db, () => {
    const row = need(get(ctx.db, `SELECT * FROM ${table} WHERE id = ?`, id));
    if (!row.next_step) throw new HttpError(400, 'There is no next step to complete.');
    update(ctx.db, table, id, version, next, iso(ctx));
    log(ctx, 'step', `${row.next_step}\n\nPlanned: ${row.next_step_date || 'Not set'}`, linksFor(row));
    return { id };
  });
}

export function completeDealStep(ctx, id, input) {
  return completeStep(ctx, 'deals', id, input, row => ({ company_id: row.company_id, deal_id: id, contact_id: row.contact_id }));
}

export function winDeal(ctx, id, input) {
  const version = requireVersion(input);
  return transaction(ctx.db, () => {
    const deal = need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', id), 'deal');
    if (!OPEN_STAGES.includes(deal.stage)) throw new HttpError(400, 'Only an open deal can be won.');
    const values = validate(SUBSCRIPTION, {
      status: 'onboarding', implementation_stage: 'kickoff', billing_cycle: 'monthly', users: deal.users, price_cents: deal.price_cents,
      currency: deal.currency, start_date: today(ctx), ...input,
    });
    if (values.status !== 'onboarding') throw new HttpError(400, 'Won deals start in onboarding. Use Activate to start service.');
    const quoteId = r.id()(input.quote_id, 'quote_id', 'Quotation');
    const quote = quoteId ? need(get(ctx.db, 'SELECT id, company_id, term_months FROM quotes WHERE id = ?', quoteId), 'quotation') : null;
    if (quote && quote.company_id !== deal.company_id) throw new FieldError('quote_id', 'That quotation is for another company.');
    update(ctx.db, 'deals', id, version, { stage: 'won', stage_changed_at: iso(ctx), closed_at: iso(ctx), users: values.users, price_cents: values.price_cents,
      currency: values.currency, next_step: null, next_step_date: null }, iso(ctx));
    const subscriptionId = insert(ctx.db, 'subscriptions', { ...values, company_id: deal.company_id, deal_id: id, quote_id: quote?.id ?? null, term_months: quote?.term_months ?? 12,
      created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    const pack = packOf(values.users, values.price_cents, values.currency);
    log(ctx, 'system', `Won: ${values.users} users at ${(values.price_cents / 100).toFixed(2)} ${values.currency} per user per month${pack ? ` (${packName(pack)})` : ''}.`, { company_id: deal.company_id, deal_id: id, subscription_id: subscriptionId });
    syncMrr(ctx, subscriptionId);
    return { id, subscriptionId };
  });
}

export function loseDeal(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate({ lost_reason: ['Reason', r.choice(LOST_REASONS, { required: true })], note: ['Note', r.text(2000)] }, input);
  return transaction(ctx.db, () => {
    const deal = need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', id), 'deal');
    if (!OPEN_STAGES.includes(deal.stage)) throw new HttpError(400, 'Only an open deal can be marked lost.');
    update(ctx.db, 'deals', id, version, { stage: 'lost', stage_changed_at: iso(ctx), closed_at: iso(ctx), lost_reason: values.lost_reason, next_step: null, next_step_date: null }, iso(ctx));
    log(ctx, 'system', `Lost: ${LOST_REASONS[values.lost_reason]}.${values.note ? `\n\n${values.note}` : ''}`, { company_id: deal.company_id, deal_id: id });
    return { id };
  });
}

export function reopenDeal(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate({ stage: ['Stage', r.choice(OPEN_STAGE_CHOICES, { required: true })] }, input);
  return transaction(ctx.db, () => {
    const deal = need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', id), 'deal');
    if (deal.stage !== 'lost') throw new HttpError(400, 'Only a lost deal can be reopened.');
    update(ctx.db, 'deals', id, version, { stage: values.stage, stage_changed_at: iso(ctx), closed_at: null, lost_reason: null }, iso(ctx));
    log(ctx, 'system', `Reopened in ${STAGE_IDS[values.stage]}.`, { company_id: deal.company_id, deal_id: id });
    return { id };
  });
}

// ---- Customers (subscriptions) -------------------------------------------------

export function listSubscriptions(ctx, { status = 'current' } = {}) {
  const where = status === 'current' ? `WHERE subscriptions.status IN ('onboarding', 'active', 'paused')`
    : Object.hasOwn(SUBSCRIPTION_STATUSES, status) ? 'WHERE subscriptions.status = ?' : '';
  return all(ctx.db, `SELECT subscriptions.*, companies.name AS company_name,
      (SELECT coalesce(sum(amount_cents), 0) FROM invoices WHERE invoices.subscription_id = subscriptions.id AND invoices.status = 'sent') AS outstanding_cents
    FROM subscriptions JOIN companies ON companies.id = subscriptions.company_id ${where}
    ORDER BY CASE subscriptions.status WHEN 'onboarding' THEN 0 WHEN 'active' THEN 1 WHEN 'paused' THEN 2 ELSE 3 END, companies.name COLLATE NOCASE`,
  ...(where.includes('?') ? [status] : [])).map(withMonthly);
}

export function getSubscription(ctx, id) {
  const subscription = withMonthly(need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription'));
  return {
    subscription,
    company: get(ctx.db, 'SELECT id, name, segment, size, emirate, website, phone FROM companies WHERE id = ?', subscription.company_id),
    contacts: all(ctx.db, 'SELECT id, name, title, email, phone FROM contacts WHERE company_id = ? ORDER BY name COLLATE NOCASE', subscription.company_id),
    deal: subscription.deal_id ? get(ctx.db, 'SELECT id, title, closed_at FROM deals WHERE id = ?', subscription.deal_id) : null,
    invoices: all(ctx.db, 'SELECT * FROM invoices WHERE subscription_id = ? ORDER BY issue_date DESC, id DESC', id),
    lifecycle: lifecycle(ctx, subscription),
    milestones: milestones(ctx, id),
    maintenance: maintenance(ctx, subscription),
    notes: serviceNotes(ctx, id),
    activities: activities(ctx, 'subscription_id', id),
  };
}

export function createSubscription(ctx, input) {
  const base = defaults(ctx);
  const values = validate(SUBSCRIPTION, { status: 'onboarding', implementation_stage: 'kickoff', billing_cycle: 'monthly', currency: base.currency, ...withPackPrice(ctx, input) });
  if (values.status === 'active') throw new HttpError(400, 'Create the subscription in onboarding, then use Activate.');
  const companyId = r.id({ required: true })(input.company_id, 'company_id', 'Company');
  return transaction(ctx.db, () => {
    need(get(ctx.db, 'SELECT id FROM companies WHERE id = ?', companyId), 'company');
    const id = insert(ctx.db, 'subscriptions', { ...values, company_id: companyId, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    log(ctx, 'system', `Customer subscription added: ${values.users} users.`, { company_id: companyId, subscription_id: id });
    syncMrr(ctx, id);
    return { id };
  });
}

export function updateSubscription(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(SUBSCRIPTION, input, { partial: true });
  return transaction(ctx.db, () => {
    const before = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    if (values.status === 'active' && before.status !== 'active') throw new HttpError(400, 'Use Activate so order, payment and any exception are verified and logged.');
    update(ctx.db, 'subscriptions', id, version, values, iso(ctx));
    const links = { company_id: before.company_id, subscription_id: id };
    // The usage key is that one system's secret: a new address never receives it. Connect again.
    if (values.system_address !== undefined && (values.system_address ?? null) !== (before.system_address ?? null) && before.usage_key) {
      run(ctx.db, `UPDATE subscriptions SET usage_key = NULL, usage_error = NULL, mcp_status = NULL, mcp_valid_until = NULL, mcp_state = NULL,
        mcp_checked_at = NULL, mcp_error = NULL WHERE id = ?`, id);
      log(ctx, 'system', 'System address changed: automatic user counts disconnected. Connect them again for the new address.', links);
    }
    if (values.status && values.status !== before.status) log(ctx, 'system', `Status: ${SUBSCRIPTION_STATUSES[before.status]} → ${SUBSCRIPTION_STATUSES[values.status]}.`, links);
    if (values.implementation_stage && values.implementation_stage !== before.implementation_stage) {
      log(ctx, 'system', `Implementation: ${IMPLEMENTATION_STAGES[before.implementation_stage]} → ${IMPLEMENTATION_STAGES[values.implementation_stage]}.`, links);
    }
    if (values.users && values.users !== before.users) log(ctx, 'system', `Users: ${before.users} → ${values.users}.`, links);
    if (values.price_cents !== undefined && values.price_cents !== before.price_cents) log(ctx, 'system', 'Price per user changed.', links);
    syncMrr(ctx, id);
    return { id };
  });
}

export function completeSubscriptionStep(ctx, id, input) {
  return completeStep(ctx, 'subscriptions', id, input, row => ({ company_id: row.company_id, subscription_id: id }));
}

// ---- Quotations ------------------------------------------------------------------

function quoteLines(ctx, quoteId) {
  return all(ctx.db, 'SELECT * FROM quote_lines WHERE quote_id = ? ORDER BY position, id', quoteId);
}

function quoteSummaries(ctx, where, params) {
  const day = today(ctx);
  return all(ctx.db, `SELECT quotes.*, companies.name AS company_name, deals.title AS deal_title FROM quotes
    JOIN companies ON companies.id = quotes.company_id LEFT JOIN deals ON deals.id = quotes.deal_id
    ${where} ORDER BY quotes.issue_date DESC, quotes.id DESC LIMIT 1000`, ...params).map(quote => {
    const totals = quoteTotals(quote, quoteLines(ctx, quote.id));
    return { ...quote, monthly_cents: totals.monthly_cents, once_cents: totals.once_cents, total_cents: totals.total_cents,
      expired: quote.status === 'sent' && Boolean(quote.valid_until) && quote.valid_until < day };
  });
}

function nextQuoteNumber(ctx) {
  return nextNumber(ctx, 'quotes', 'Q');
}

function quoteLinks(quote) {
  return { company_id: quote.company_id, deal_id: quote.deal_id, contact_id: quote.contact_id };
}

function editableQuote(ctx, id) {
  const quote = need(get(ctx.db, 'SELECT * FROM quotes WHERE id = ?', id), 'quotation');
  if (quote.status !== 'draft') throw new HttpError(400, 'Only a draft can be changed. Duplicate it to make a new version.');
  return quote;
}

export function listQuotes(ctx, { status = 'open' } = {}) {
  if (status === 'open') return { quotes: quoteSummaries(ctx, `WHERE quotes.status IN (${OPEN_QUOTE_STATUSES.map(() => '?').join(', ')})`, OPEN_QUOTE_STATUSES) };
  if (Object.hasOwn(QUOTE_STATUSES, status)) return { quotes: quoteSummaries(ctx, 'WHERE quotes.status = ?', [status]) };
  return { quotes: quoteSummaries(ctx, '', []) };
}

export function getQuote(ctx, id) {
  const quote = need(get(ctx.db, 'SELECT * FROM quotes WHERE id = ?', id), 'quotation');
  const totals = quoteTotals(quote, quoteLines(ctx, id));
  return {
    quote: { ...quote, expired: quote.status === 'sent' && Boolean(quote.valid_until) && quote.valid_until < today(ctx) },
    lines: totals.lines, totals,
    company: get(ctx.db, 'SELECT id, name, emirate, website, phone, address, trn, vat_treatment FROM companies WHERE id = ?', quote.company_id),
    contact: quote.contact_id ? get(ctx.db, 'SELECT id, name, title, email, phone FROM contacts WHERE id = ?', quote.contact_id) : null,
    contacts: all(ctx.db, 'SELECT id, name, email FROM contacts WHERE company_id = ? ORDER BY name COLLATE NOCASE', quote.company_id),
    deal: quote.deal_id ? get(ctx.db, 'SELECT id, title, stage, version FROM deals WHERE id = ?', quote.deal_id) : null,
    letterhead: publicSettings(ctx),
    head: letterhead(ctx.db),
    scope: quote.scope ? JSON.parse(quote.scope) : null,
    // Once sent, the terms are the text the customer was sent: a later setting never changes them.
    terms: quote.sent_terms ?? (quote.agreement_version ? fill(quote.terms, termValues(ctx, quote.agreement_version)) : quoteTerms(ctx, quote)),
    order_agreement: quote.status === 'draft' ? orderAgreement(ctx)?.version ?? null : quote.agreement_version,
    invoices: all(ctx.db, 'SELECT id, number, kind, status, amount_cents, currency FROM invoices WHERE quote_id = ? ORDER BY id', id),
    emails: all(ctx.db, "SELECT id, to_address, subject, status, created_at FROM emails WHERE kind = 'quote' AND record_id = ? ORDER BY id DESC", id),
    agreement: currentAgreement(ctx),
  };
}

/** A subscription line priced as a user pack names the pack: "Team pack: JAKH ERP subscription, …". */
function lineText(line, currency, language) {
  const text = LINE_TEMPLATES[line.template][language];
  const pack = line.template === 'subscription' ? packOf(line.quantity, line.unit_cents, currency) : null;
  return pack ? `${packName(pack, language)}: ${text}` : text;
}

export function createQuote(ctx, input) {
  const values = validate({ deal_id: ['Deal', r.id()], company_id: ['Company', r.id()], language: ['Language', r.choice(LANGUAGES)] }, input);
  return transaction(ctx.db, () => {
    const deal = values.deal_id ? need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', values.deal_id), 'deal') : null;
    const companyId = deal ? deal.company_id : values.company_id;
    if (!companyId) throw new FieldError('company_id', 'Choose a deal or a company.');
    need(get(ctx.db, 'SELECT id FROM companies WHERE id = ?', companyId), 'company');
    const contact = deal?.contact_id ? get(ctx.db, 'SELECT id, language FROM contacts WHERE id = ?', deal.contact_id) : null;
    const language = values.language || contact?.language || 'en';
    const settings = businessSettings(ctx.db);
    const base = defaults(ctx);
    const currency = deal?.currency || base.currency;
    const id = insert(ctx.db, 'quotes', {
      number: nextQuoteNumber(ctx), company_id: companyId, deal_id: deal?.id ?? null, contact_id: contact?.id ?? null, status: 'draft', language,
      currency, issue_date: today(ctx), valid_until: addDays(today(ctx), Number(settings.quote_validity_days) || 30),
      billing_cycle: 'monthly', term_months: 12, tax_bp: defaultTaxBp(ctx, companyId), tax_label: settings.quote_tax_label || null,
      intro: QUOTE_INTRO[language], terms: settings[`quote_terms_${language}`] || null, created_at: iso(ctx), updated_at: iso(ctx), version: 1,
    });
    // The deal's users and price as they are; without a deal, one user at the website's pack price.
    const single = packTerms(1, currency);
    const lines = [{ template: 'subscription', quantity: deal ? deal.users || 1 : 1, unit_cents: deal ? deal.price_cents : single?.price_cents ?? 0 }];
    if (deal?.implementation_cents) lines.push({ template: 'implementation', quantity: 1, unit_cents: deal.implementation_cents });
    lines.forEach((line, index) => insert(ctx.db, 'quote_lines', {
      quote_id: id, position: index + 1, description: lineText(line, currency, language), frequency: LINE_TEMPLATES[line.template].frequency,
      quantity: line.quantity, unit_cents: line.unit_cents, discount_bp: 0, created_at: iso(ctx),
    }));
    const quote = get(ctx.db, 'SELECT * FROM quotes WHERE id = ?', id);
    log(ctx, 'system', `Quotation ${quote.number} drafted.`, quoteLinks(quote));
    return { id };
  });
}

export function updateQuote(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(QUOTE, input, { partial: true });
  if (Object.hasOwn(input, 'scope')) values.scope = scopeValue(input.scope);
  return transaction(ctx.db, () => {
    const before = need(get(ctx.db, 'SELECT * FROM quotes WHERE id = ?', id), 'quotation');
    if (before.status !== 'draft' && Object.keys(values).some(key => key !== 'notes')) {
      throw new HttpError(400, 'Only a draft can be changed. Duplicate it to make a new version.');
    }
    const after = { ...before, ...values };
    if (after.valid_until && after.valid_until < after.issue_date) throw new FieldError('valid_until', 'This is before the quotation date.');
    if (values.contact_id && get(ctx.db, 'SELECT company_id FROM contacts WHERE id = ?', values.contact_id)?.company_id !== before.company_id) {
      throw new FieldError('contact_id', 'Choose a contact from this company.');
    }
    update(ctx.db, 'quotes', id, version, values, iso(ctx));
    if (values.language && values.language !== before.language) {
      // Standard line wording follows the language (with a user pack's name too); lines you wrote yourself stay as they are.
      const subscription = LINE_TEMPLATES.subscription;
      const wording = [...Object.values(LINE_TEMPLATES).map(template => [template[before.language], template[values.language]]),
        ...USER_PACKS.map(pack => [`${packName(pack, before.language)}: ${subscription[before.language]}`, `${packName(pack, values.language)}: ${subscription[values.language]}`])];
      for (const [from, to] of wording) run(ctx.db, 'UPDATE quote_lines SET description = ? WHERE quote_id = ? AND description = ?', to, id, from);
    }
    return getQuote(ctx, id);
  });
}

/** Annex A as stored: only the known sections, plain text, or nothing at all. */
function scopeValue(input) {
  if (input === null) return null;
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw new FieldError('scope', 'The implementation scope is not valid.');
  const clean = {};
  for (const section of SCOPE_SECTIONS) {
    const text = r.text(4000)(input[section.key], `scope_${section.key}`, section.en);
    if (text) clean[section.key] = text;
  }
  return Object.keys(clean).length ? JSON.stringify(clean) : null;
}

function lineValues(input, partial) {
  const values = validate(QUOTE_LINE, input, { partial });
  if (Object.hasOwn(values, 'discount_bp')) values.discount_bp ??= 0;
  return values;
}

export function addQuoteLine(ctx, id, input) {
  const version = requireVersion(input);
  const values = lineValues({ discount_bp: 0, ...input }, false);
  return transaction(ctx.db, () => {
    editableQuote(ctx, id);
    update(ctx.db, 'quotes', id, version, {}, iso(ctx));
    const position = (get(ctx.db, 'SELECT max(position) AS n FROM quote_lines WHERE quote_id = ?', id).n || 0) + 1;
    insert(ctx.db, 'quote_lines', { ...values, quote_id: id, position, created_at: iso(ctx) });
    return getQuote(ctx, id);
  });
}

export function updateQuoteLine(ctx, id, lineId, input) {
  const version = requireVersion(input);
  const values = lineValues(input, true);
  return transaction(ctx.db, () => {
    editableQuote(ctx, id);
    need(get(ctx.db, 'SELECT id FROM quote_lines WHERE id = ? AND quote_id = ?', lineId, id), 'quotation line');
    update(ctx.db, 'quotes', id, version, {}, iso(ctx));
    const keys = Object.keys(values);
    if (keys.length) run(ctx.db, `UPDATE quote_lines SET ${keys.map(key => `${key} = ?`).join(', ')} WHERE id = ?`, ...keys.map(key => values[key]), lineId);
    return getQuote(ctx, id);
  });
}

export function deleteQuoteLine(ctx, id, lineId, input) {
  const version = requireVersion(input);
  return transaction(ctx.db, () => {
    editableQuote(ctx, id);
    need(get(ctx.db, 'SELECT id FROM quote_lines WHERE id = ? AND quote_id = ?', lineId, id), 'quotation line');
    update(ctx.db, 'quotes', id, version, {}, iso(ctx));
    run(ctx.db, 'DELETE FROM quote_lines WHERE id = ?', lineId);
    return getQuote(ctx, id);
  });
}

const QUOTE_MOVES = { draft: ['sent'], sent: ['accepted', 'declined', 'draft'], accepted: ['sent'], declined: ['sent'] };

export function setQuoteStatus(ctx, id, input) {
  const version = requireVersion(input);
  const { status } = validate({ status: ['Status', r.choice(QUOTE_STATUSES, { required: true })] }, input);
  return transaction(ctx.db, () => {
    const quote = need(get(ctx.db, 'SELECT * FROM quotes WHERE id = ?', id), 'quotation');
    if (!QUOTE_MOVES[quote.status].includes(status)) throw new HttpError(400, `A ${QUOTE_STATUSES[quote.status].toLowerCase()} quotation cannot become ${QUOTE_STATUSES[status].toLowerCase()}.`);
    // The customer's online acceptance (name, signature, fingerprint) belongs to this exact document.
    if (quote.status === 'accepted' && quote.accepted_sha256) throw new HttpError(400, 'The customer accepted this quotation online, so it stays as signed. Duplicate it to make a new version.');
    const lines = quoteLines(ctx, id);
    if (status === 'sent' && !lines.length) throw new HttpError(400, 'Add at least one line before sending.');
    const changes = { status };
    if (status === 'sent' && quote.status === 'draft') Object.assign(changes, { sent_at: iso(ctx), agreement_version: orderAgreement(ctx)?.version ?? null, sent_terms: quoteTerms(ctx, quote) });
    if (status === 'draft') Object.assign(changes, { agreement_version: null, sent_terms: null });
    if (['accepted', 'declined'].includes(status)) changes.decided_at = iso(ctx);
    if (status === 'sent' && quote.status !== 'draft') changes.decided_at = null;
    update(ctx.db, 'quotes', id, version, changes, iso(ctx));
    const totals = quoteTotals(quote, lines);
    log(ctx, 'system', `Quotation ${quote.number}: ${QUOTE_STATUSES[quote.status]} → ${QUOTE_STATUSES[status]} (${(totals.total_cents / 100).toFixed(2)} ${quote.currency} for the first ${quote.term_months} months).`, quoteLinks(quote));
    // A quotation sent is the proposal stage of its deal.
    const deal = quote.deal_id ? get(ctx.db, 'SELECT * FROM deals WHERE id = ?', quote.deal_id) : null;
    if (status === 'sent' && deal && ['new', 'qualified', 'demo'].includes(deal.stage)) {
      touch(ctx.db, 'deals', deal.id, { stage: 'proposal', stage_changed_at: iso(ctx) }, iso(ctx));
      log(ctx, 'system', `Stage: ${STAGE_IDS[deal.stage]} → ${STAGE_IDS.proposal} (quotation ${quote.number} sent).`, { company_id: deal.company_id, deal_id: deal.id });
    }
    return getQuote(ctx, id);
  });
}

export function duplicateQuote(ctx, id) {
  return transaction(ctx.db, () => {
    const quote = need(get(ctx.db, 'SELECT * FROM quotes WHERE id = ?', id), 'quotation');
    const settings = businessSettings(ctx.db);
    const { id: _id, number: _number, status: _status, sent_at: _sent, decided_at: _decided, created_at: _created, updated_at: _updated, version: _version,
      agreement_version: _agreement, accepted_name: _name, accepted_title: _title, accepted_ip: _ip, accepted_sha256: _sha, accepted_signature: _signature,
      accepted_user_agent: _agent, decline_reason: _reason, sent_terms: _terms, ...copy } = quote;
    const newId = insert(ctx.db, 'quotes', { ...copy, number: nextQuoteNumber(ctx), status: 'draft', issue_date: today(ctx),
      valid_until: addDays(today(ctx), Number(settings.quote_validity_days) || 30), created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    for (const line of quoteLines(ctx, id)) {
      const { id: _line, quote_id: _quote, created_at: _at, ...rest } = line;
      insert(ctx.db, 'quote_lines', { ...rest, quote_id: newId, created_at: iso(ctx) });
    }
    const created = get(ctx.db, 'SELECT * FROM quotes WHERE id = ?', newId);
    log(ctx, 'system', `Quotation ${created.number} drafted from ${quote.number}.`, quoteLinks(created));
    return { id: newId };
  });
}

export function deleteQuote(ctx, id) {
  return transaction(ctx.db, () => {
    const quote = editableQuote(ctx, id);
    run(ctx.db, 'DELETE FROM quotes WHERE id = ?', id);
    log(ctx, 'system', `Draft quotation ${quote.number} deleted.`, quoteLinks(quote));
    return { id };
  });
}

// ---- Activities ------------------------------------------------------------------

export function addActivity(ctx, input) {
  const values = validate({
    kind: ['Type', r.choice(LOGGED_KINDS, { required: true })],
    body: ['Details', r.text(7000, { required: true })],
    occurred_at: ['When', r.instant()],
    deal_id: ['Deal', r.id()], company_id: ['Company', r.id()], contact_id: ['Contact', r.id()],
    enquiry_id: ['Enquiry', r.id()], subscription_id: ['Subscription', r.id()],
  }, input);
  return transaction(ctx.db, () => {
    const links = { ...values };
    if (values.deal_id) {
      const deal = need(get(ctx.db, 'SELECT company_id, contact_id FROM deals WHERE id = ?', values.deal_id), 'deal');
      links.company_id = deal.company_id;
      links.contact_id ??= deal.contact_id;
    } else if (values.subscription_id) {
      links.company_id = need(get(ctx.db, 'SELECT company_id FROM subscriptions WHERE id = ?', values.subscription_id), 'customer subscription').company_id;
    } else if (values.enquiry_id) {
      const enquiry = need(get(ctx.db, 'SELECT contact_id, deal_id FROM enquiries WHERE id = ?', values.enquiry_id), 'enquiry');
      const contact = enquiry.contact_id ? get(ctx.db, 'SELECT company_id FROM contacts WHERE id = ?', enquiry.contact_id) : null;
      links.company_id = contact?.company_id ?? null;
      links.contact_id ??= enquiry.contact_id;
    } else if (values.contact_id) {
      links.company_id ??= need(get(ctx.db, 'SELECT company_id FROM contacts WHERE id = ?', values.contact_id), 'contact').company_id;
    } else if (values.company_id) {
      need(get(ctx.db, 'SELECT id FROM companies WHERE id = ?', values.company_id), 'company');
    } else {
      throw new HttpError(400, 'Choose what this activity is about.');
    }
    log(ctx, values.kind, values.body, { ...links, occurred_at: values.occurred_at || iso(ctx) });
    return { ok: true };
  });
}

export function deleteActivity(ctx, id) {
  const activity = need(get(ctx.db, 'SELECT kind, user_id FROM activities WHERE id = ?', id), 'activity');
  if (!LOGGED_ACTIVITY_KINDS.includes(activity.kind)) throw new HttpError(400, 'Automatic history lines cannot be removed.');
  if (ctx.user?.role !== 'admin' && activity.user_id !== ctx.user?.id) throw new HttpError(403, 'Only the person who wrote it, or an admin, can remove it.');
  run(ctx.db, 'DELETE FROM activities WHERE id = ?', id);
  return { id };
}

// ---- Today, search, settings -------------------------------------------------------

function sumUsd(rows, centsOf) {
  return rows.reduce((total, row) => total + toUsdCents(centsOf(row), row.currency), 0);
}

export function summary(ctx) {
  const day = today(ctx);
  const week = addDays(day, 7);
  const newEnquiries = all(ctx.db, "SELECT id, kind, origin, name, company, email, received_at FROM enquiries WHERE status = 'new' ORDER BY received_at LIMIT 50").map(withDue);
  const followUps = [
    ...all(ctx.db, `SELECT 'deal' AS type, deals.id, deals.title AS title, companies.name AS company, deals.next_step AS step, deals.next_step_date AS date
      FROM deals JOIN companies ON companies.id = deals.company_id WHERE deals.stage IN (${OPEN_STAGES.map(() => '?').join(', ')}) AND deals.next_step_date <= ?`, ...OPEN_STAGES, week),
    ...all(ctx.db, `SELECT 'customer' AS type, subscriptions.id, companies.name AS title, companies.name AS company, subscriptions.next_step AS step, subscriptions.next_step_date AS date
      FROM subscriptions JOIN companies ON companies.id = subscriptions.company_id WHERE subscriptions.status IN ('onboarding', 'active', 'paused') AND subscriptions.next_step_date <= ?`, week),
    ...all(ctx.db, `SELECT 'enquiry' AS type, id, name AS title, company, 'Follow up' AS step, follow_up_date AS date
      FROM enquiries WHERE status IN ('new', 'replied') AND follow_up_date <= ?`, week),
  ].sort((a, b) => a.date.localeCompare(b.date) || a.title.localeCompare(b.title));
  const open = all(ctx.db, `SELECT deals.id, deals.title, deals.stage, deals.users, deals.price_cents, deals.currency, deals.next_step, deals.next_step_date, deals.demo_at, companies.name AS company
    FROM deals JOIN companies ON companies.id = deals.company_id WHERE deals.stage IN (${OPEN_STAGES.map(() => '?').join(', ')})`, ...OPEN_STAGES);
  const pipeline = OPEN_STAGES.map(stage => {
    const deals = open.filter(deal => deal.stage === stage);
    return { stage, count: deals.length, monthly_usd_cents: sumUsd(deals, deal => monthlyCents(deal.users, deal.price_cents)) };
  });
  const soon = ctx.now + 8 * 24 * 60 * 60 * 1000;
  const demos = open.filter(deal => deal.demo_at && Date.parse(deal.demo_at) >= ctx.now - 12 * 60 * 60 * 1000 && Date.parse(deal.demo_at) <= soon)
    .sort((a, b) => a.demo_at.localeCompare(b.demo_at));
  const customers = all(ctx.db, `SELECT status, users, price_cents, currency FROM subscriptions WHERE status IN (${BILLED_SUBSCRIPTION_STATUSES.map(() => '?').join(', ')})`, ...BILLED_SUBSCRIPTION_STATUSES);
  const since = new Date(ctx.now - 90 * 24 * 60 * 60 * 1000).toISOString();
  const monthly = sumUsd(customers, row => monthlyCents(row.users, row.price_cents));
  return {
    today: day,
    enquiries: { new: newEnquiries, overdue: newEnquiries.filter(row => Date.parse(row.reply_due_at) < ctx.now).length },
    followUps: followUps.slice(0, 50),
    demos,
    pipeline,
    withoutNextStep: open.filter(deal => !deal.next_step || !deal.next_step_date).slice(0, 10),
    support: all(ctx.db, `SELECT tickets.id, tickets.number, tickets.subject, tickets.priority, tickets.status, companies.name AS company FROM tickets
      JOIN companies ON companies.id = tickets.company_id WHERE tickets.status IN ('new', 'open') ORDER BY CASE tickets.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 ELSE 2 END, tickets.updated_at LIMIT 20`),
    quotes: quoteSummaries(ctx, "WHERE quotes.status = 'sent'", []).sort((a, b) => (a.valid_until || '9').localeCompare(b.valid_until || '9')).slice(0, 20),
    customers: {
      count: customers.length, onboarding: customers.filter(row => row.status === 'onboarding').length,
      users: customers.reduce((total, row) => total + row.users, 0), monthly_usd_cents: monthly, annual_usd_cents: monthly * 12,
    },
    billing: receivables(ctx),
    ...renewalsAndUsage(ctx),
    last90: {
      enquiries: get(ctx.db, "SELECT count(*) AS n FROM enquiries WHERE received_at >= ? AND status != 'spam'", since).n,
      converted: get(ctx.db, "SELECT count(*) AS n FROM enquiries WHERE received_at >= ? AND status = 'converted'", since).n,
      won: get(ctx.db, "SELECT count(*) AS n FROM deals WHERE stage = 'won' AND closed_at >= ?", since).n,
      lost: get(ctx.db, "SELECT count(*) AS n FROM deals WHERE stage = 'lost' AND closed_at >= ?", since).n,
    },
  };
}

export function search(ctx, q) {
  const term = query(q);
  if (term.length < 2) return { results: [] };
  const pattern = like(term);
  const results = [
    ...all(ctx.db, "SELECT 'company' AS type, id, name AS title, NULL AS detail FROM companies WHERE name LIKE ? ESCAPE '\\' LIMIT 8", pattern),
    ...all(ctx.db, `SELECT 'contact' AS type, contacts.id, contacts.name AS title, coalesce(companies.name, contacts.email) AS detail, contacts.company_id
      FROM contacts LEFT JOIN companies ON companies.id = contacts.company_id WHERE contacts.name LIKE ? ESCAPE '\\' OR contacts.email LIKE ? ESCAPE '\\' OR contacts.phone LIKE ? ESCAPE '\\' LIMIT 8`, pattern, pattern, pattern),
    ...all(ctx.db, `SELECT 'deal' AS type, deals.id, deals.title, companies.name AS detail FROM deals JOIN companies ON companies.id = deals.company_id
      WHERE deals.title LIKE ? ESCAPE '\\' LIMIT 8`, pattern),
    ...all(ctx.db, "SELECT 'enquiry' AS type, id, name AS title, coalesce(company, email) AS detail FROM enquiries WHERE name LIKE ? ESCAPE '\\' OR email LIKE ? ESCAPE '\\' OR company LIKE ? ESCAPE '\\' LIMIT 8", pattern, pattern, pattern),
    ...all(ctx.db, "SELECT 'quote' AS type, quotes.id, quotes.number AS title, companies.name AS detail FROM quotes JOIN companies ON companies.id = quotes.company_id WHERE quotes.number LIKE ? ESCAPE '\\' LIMIT 5", pattern),
    ...all(ctx.db, "SELECT 'invoice' AS type, invoices.id, invoices.number AS title, companies.name AS detail FROM invoices JOIN companies ON companies.id = invoices.company_id WHERE invoices.number LIKE ? ESCAPE '\\' LIMIT 5", pattern),
  ];
  return { results };
}

export function companyOptions(ctx) {
  return {
    companies: all(ctx.db, 'SELECT id, name FROM companies WHERE archived = 0 ORDER BY name COLLATE NOCASE'),
    subscriptions: all(ctx.db, "SELECT subscriptions.id, subscriptions.company_id, subscriptions.users, subscriptions.price_cents, subscriptions.currency, subscriptions.billing_cycle FROM subscriptions WHERE status != 'cancelled'"),
  };
}

export function updateSettings(ctx, input) {
  const values = validate(SETTINGS, input, { partial: true });
  transaction(ctx.db, () => {
    for (const [key, value] of Object.entries(values)) setSetting(ctx.db, key, value ?? '');
  });
  return publicSettings(ctx);
}

export function publicSettings(ctx) {
  const values = businessSettings(ctx.db);
  return {
    business_name: values.business_name, default_currency: values.default_currency,
    invoice_prefix: values.invoice_prefix, legal_name: values.legal_name, business_address: values.business_address,
    business_email: values.business_email, business_phone: values.business_phone, business_website: values.business_website,
    tax_number: values.tax_number, quote_validity_days: Number(values.quote_validity_days),
    quote_tax_label: values.quote_tax_label, quote_terms_en: values.quote_terms_en, quote_terms_ar: values.quote_terms_ar,
    vat_rate_bp: Number(values.vat_rate_bp), vat_charged: Boolean(values.tax_number), payment_terms_days: Number(values.payment_terms_days),
    notice_days: Number(values.notice_days), suspension_days: Number(values.suspension_days), export_days: Number(values.export_days),
    jurisdiction: values.jurisdiction, courts: values.courts, bank_name: values.bank_name, bank_account_name: values.bank_account_name,
    bank_iban: values.bank_iban, bank_swift: values.bank_swift, auto_invoice: values.auto_invoice, auto_invoice_days: Number(values.auto_invoice_days),
    reminders_enabled: values.reminders_enabled !== '0',
    inbound_address: values.inbound_address, meeting_link: values.meeting_link, demo_minutes: Number(values.demo_minutes) || 45, booking_url: values.booking_url,
    inbound_configured: /^[0-9a-f]{64}$/.test(values.inbound_key_sha256 || ''), spam_retention_days: Number(values.spam_retention_days) || 90,
    support_phone: values.support_phone, support_hours_en: values.support_hours_en, support_hours_ar: values.support_hours_ar,
    support_times_en: values.support_times_en, support_times_ar: values.support_times_ar, named_contacts: Number(values.named_contacts) || 3, contract_basis: values.contract_basis,
    agreement_published: Boolean(get(ctx.db, "SELECT id FROM legal_documents WHERE key = ? AND status = 'published'", AGREEMENT_KEY)),
    demo_access_days: Number(values.demo_access_days) || 3, demo_access_configured: Boolean(values.demo_access_key),
    last_inbound_at: get(ctx.db, 'SELECT max(received_at) AS at FROM inbound_emails').at,
    intake_configured: /^[0-9a-f]{64}$/.test(values.intake_key_sha256 || ''),
    last_enquiry_at: get(ctx.db, "SELECT max(received_at) AS at FROM enquiries WHERE origin = 'website'").at,
  };
}

// ---- Legal documents (versioned; a published version is never changed) ------------------------

export function currentAgreement(ctx) {
  return get(ctx.db, "SELECT * FROM legal_documents WHERE key = ? ORDER BY CASE status WHEN 'published' THEN 0 ELSE 1 END, version DESC LIMIT 1", AGREEMENT_KEY)
    || ensureAgreement(ctx);
}

function ensureAgreement(ctx) {
  if (get(ctx.db, 'SELECT id FROM legal_documents WHERE key = ?', AGREEMENT_KEY)) return null;
  insert(ctx.db, 'legal_documents', { key: AGREEMENT_KEY, version: 1, title: AGREEMENT_TITLE, body: AGREEMENT_V1, status: 'draft', created_at: iso(ctx), updated_at: iso(ctx) });
  return get(ctx.db, 'SELECT * FROM legal_documents WHERE key = ? AND version = 1', AGREEMENT_KEY);
}

/** The agreement an order refers to: only a published one, and only while orders belong to it (Settings → Agreement). */
export function orderAgreement(ctx) {
  if (businessSettings(ctx.db).contract_basis !== 'agreement') return null;
  return get(ctx.db, "SELECT * FROM legal_documents WHERE key = ? AND status = 'published' ORDER BY version DESC LIMIT 1", AGREEMENT_KEY) || null;
}

/** A quotation's terms as the customer reads them: without an agreement nobody published, or under the signed proposal. */
function quoteTerms(ctx, quote) {
  const agreement = orderAgreement(ctx);
  const text = orderTerms(quote.terms, { agreement, proposal: businessSettings(ctx.db).contract_basis === 'proposal', language: quote.language });
  return fill(text, termValues(ctx, agreement?.version));
}

export function termValues(ctx, agreementVersion) {
  const values = businessSettings(ctx.db);
  return { legal_name: values.legal_name, payment_terms_days: values.payment_terms_days, notice_days: values.notice_days, suspension_days: values.suspension_days,
    export_days: values.export_days, jurisdiction: values.jurisdiction, courts: values.courts, agreement_version: agreementVersion };
}

export function listLegal(ctx) {
  currentAgreement(ctx);
  return { documents: all(ctx.db, 'SELECT id, key, version, title, status, published_at, updated_at FROM legal_documents ORDER BY key, version DESC') };
}

export function getLegal(ctx, id) {
  const document = need(get(ctx.db, 'SELECT * FROM legal_documents WHERE id = ?', id), 'document');
  return { document, filled: fill(document.body, termValues(ctx, document.version)), head: letterhead(ctx.db) };
}

export function updateLegal(ctx, id, input) {
  const values = validate({ title: ['Title', r.line(120, { required: true })], body: ['Text', r.text(60000, { required: true })] }, input, { partial: true });
  return transaction(ctx.db, () => {
    const document = need(get(ctx.db, 'SELECT * FROM legal_documents WHERE id = ?', id), 'document');
    if (document.status !== 'draft') throw new HttpError(400, 'A published version is not changed. Make a new version.');
    const keys = Object.keys(values);
    if (keys.length) run(ctx.db, `UPDATE legal_documents SET ${keys.map(key => `${key} = ?`).join(', ')}, updated_at = ? WHERE id = ?`, ...keys.map(key => values[key]), iso(ctx), id);
    return getLegal(ctx, id);
  });
}

export function publishLegal(ctx, id) {
  return transaction(ctx.db, () => {
    const document = need(get(ctx.db, 'SELECT * FROM legal_documents WHERE id = ?', id), 'document');
    if (document.status !== 'draft') throw new HttpError(400, 'This version is already published.');
    run(ctx.db, "UPDATE legal_documents SET status = 'published', published_at = ?, updated_at = ? WHERE id = ?", iso(ctx), iso(ctx), id);
    return getLegal(ctx, id);
  });
}

export function newLegalVersion(ctx, id) {
  return transaction(ctx.db, () => {
    const document = need(get(ctx.db, 'SELECT * FROM legal_documents WHERE id = ?', id), 'document');
    if (get(ctx.db, "SELECT id FROM legal_documents WHERE key = ? AND status = 'draft'", document.key)) throw new HttpError(400, 'A draft version exists already; change that one.');
    const version = get(ctx.db, 'SELECT max(version) AS n FROM legal_documents WHERE key = ?', document.key).n + 1;
    const newId = insert(ctx.db, 'legal_documents', { key: document.key, version, title: document.title, body: document.body, status: 'draft', created_at: iso(ctx), updated_at: iso(ctx) });
    return { id: newId };
  });
}

export { CYCLE_MONTHS };
