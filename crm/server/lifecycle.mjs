// A customer's life after the sale: activation, the subscription term and its
// renewal, user changes (an increase is invoiced pro rata), user counts against
// the contract, and the onboarding and offboarding checklists. The checklists
// follow deploy/CUSTOMER-ONBOARDING.md; server steps show the exact commands,
// which the owner runs (the CRM holds no cloud or server credentials).
import { all, get, insert, run, touch, transaction, update } from './db.mjs';
import { businessSettings, iso, log, need, today } from './common.mjs';
import * as billing from './billing.mjs';
import { CYCLE_MONTHS, addDays, addMonths, periodEnd } from './domain.mjs';
import { syncMrr } from './mrr.mjs';
import { FieldError, HttpError, requireVersion, rules as r, validate } from './validate.mjs';
import { PACK_MAX_USERS, listRate, packName, packOf, packTerms } from '../public/pricing.js';

// Terms and periods keep the subscription's day of the month (see domain.addMonths).
const anchorOf = sub => (sub.start_date ? Number(sub.start_date.slice(8, 10)) : undefined);
const daysBetween = (from, to) => Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86400000);

const step = (key, group, title, extra = {}) => ({ key, group, title, ...extra });
const cmd = (...lines) => ({ commands: lines });
export const ONBOARDING = [
  step('order_signed', 'Commercial and legal', 'Order accepted (quotation accepted or signed)', { auto: 'order' }),
  step('first_payment', 'Commercial and legal', 'First invoice paid', { auto: 'payment' }),
  step('hosting_region', 'Commercial and legal', 'Hosting region agreed with the customer', { help: "Check what Google Cloud offers in the region and any data-residency rule the customer must follow." }),
  step('country_needs', 'Commercial and legal', 'Country-specific needs scoped or excluded in writing', { help: 'Tax and e-invoicing, payroll/WPS and bank transfers are not claimed by JAKH ERP; scope them with a partner or exclude them.' }),
  step('gcp_project', 'Google Cloud', "Project in JAKH's organization, linked to the customer's own billing account; customer's budget alert set", { help: "The customer opens the billing account in its company name and gives JAKH's operations account the Billing Account User role only. JAKH creates and runs the project; the customer has no role in it (hosting model, 17 December 2026)." }),
  step('server', 'Google Cloud', 'Server from the reviewed template (Ubuntu 24.04, Docker, reserved address) in the agreed region', { help: 'deploy/CUSTOMER-SERVER-RUNBOOK.md, step 2.' }),
  step('release_shipped', 'Server', 'Customer release built from main, shipped to the server and verified', cmd(
    'python3 deploy/release/customer_image.py build                        # Cloud Shell, from the release commit', 'sudo python3 deploy/release/host.py --host-of {name} ship-import       # on the customer server')),
  step('gateway', 'Server', 'PDF sandbox, gateway and Cloudflare Tunnel with {name}.jakh.net', cmd(
    'sudo python3 deploy/release/host.py --host-of {name} pdf-sandbox', 'sudo python3 deploy/release/host.py --host-of {name} gateway')),
  step('tenant_record', 'Server', 'Customer record committed as deploy/tenants/{name}.json', { record: true }),
  step('tenant_setup', 'Server', 'System created, initialised, served and routed', cmd(...['plan', 'create', 'init', 'facts', 'serve', 'route'].map(stage => `sudo python3 deploy/release/tenant.py --tenant {name} ${stage}`))),
  step('backups', 'Server', "Daily backups to a bucket in the customer's project; first backup and a restore test", cmd('sudo python3 deploy/offsite/jakh_backup.py --tenant {name} install --bucket gs://<bucket in their project>')),
  step('monitoring', 'Server', 'Uptime check and alert for https://{name}.jakh.net/web/login'),
  step('mail', 'Server', 'Outgoing mail tested with one password-reset email', cmd('sudo python3 deploy/release/tenant.py --tenant {name} mail')),
  step('usage_counts', 'Server', 'Automatic user counts answered (Users → Connect automatic counts; the key goes in on the server)', { auto: 'usage',
    ...cmd('sudo python3 deploy/release/tenant.py --tenant {name} usage-key') }),
  step('owner_access', 'Their system', 'Owner signed in with the initial password and changed it', { help: 'The initial password stays on the server; hand it over privately, never by email or chat.' }),
  step('company_setup', 'Their system', 'Legal entity details, logo, fiscal year and taxes checked with their adviser'),
  step('users', 'Their system', 'Users invited with their designations; the JAKH support user reviewed with the customer'),
  step('migration', 'Their system', 'Master data and open projects imported with the implementation workbook; opening balances agreed'),
  step('training', 'Their system', 'Training by role; role workspaces checked with real users'),
  step('parallel_run', 'Their system', 'Parallel run or dry-run month agreed'),
  step('acceptance', 'Go-live', 'Customer sign-off on acceptance, in writing'),
  step('go_live', 'Go-live', 'Restart check passed, a restore test within 7 days, rollback path written', cmd('sudo python3 deploy/release/tenant.py --tenant {name} restart-check')),
];
export const OFFBOARDING = [
  step('notice', 'Notice', 'Written notice received', { auto: 'notice' }),
  step('final_invoice', 'Money', 'Final invoice issued and paid'),
  step('exports', 'Data', 'CSV/Excel exports of key records taken with the customer while the system still runs'),
  step('retire_export', 'Data', "System stopped; final backup of database and files in the customer's bucket, restored as a test", cmd('sudo python3 deploy/release/tenant.py --tenant {name} retire-export')),
  step('handover_confirmed', 'Data', 'Customer confirmed in writing that they have the backup', { help: 'Within {export_days} days, as the agreement says; the bucket keeps it for its lifecycle.' }),
  step('access_removed', 'Access', "JAKH's roles removed from the customer's Google Cloud project", { help: "The project, its billing, the bucket and the backup remain the customer's." }),
  step('retire_remove', 'Access', 'Server and system removed (receipts kept)', cmd('sudo python3 deploy/release/tenant.py --tenant {name} retire-remove --confirm {name}')),
  step('hostname_removed', 'Access', 'Cloudflare hostname {name}.jakh.net and deploy/tenants/{name}.json removed'),
];
const PHASES = { onboarding: ONBOARDING, offboarding: OFFBOARDING };

/** A tenant name such as "example-projects", from the company name. */
// JAKH's own names and addresses (this CRM, the portal my.jakh.net, the email-reply domain,
// ops.jakh.net, the demo): a customer system never gets one (deploy/release/tenant_records.py).
const RESERVED = new Set(['crm', 'my', 'reply', 'www', 'api', 'mail', 'ops', 'demo', 'jakh']);

export function tenantName(companyName) {
  const words = String(companyName).toLowerCase().normalize('NFKD').replace(/[^a-z0-9\s-]/g, ' ').split(/[\s-]+/)
    .filter(word => word && !['llc', 'l.l.c', 'co', 'company', 'fze', 'fzco', 'fz', 'est', 'the', 'and', 'contracting', 'contractors', 'group', 'ltd'].includes(word));
  let name = (words.slice(0, 2).join('-') || 'customer').replace(/^[^a-z]+/, '');
  if (!name) name = 'customer';
  name = name.slice(0, 24).replace(/-+$/, '');
  return RESERVED.has(name) ? `${name}-erp` : name;
}

/** The draft deploy/tenants/<name>.json for the customer's own server (as deploy/CUSTOMER-SERVER-RUNBOOK.md). */
export function tenantRecord(company, contact, name) {
  const snake = name.replace(/-/g, '_');
  return {
    schema: 1, name, adopted: false, host: '<server name> (project <customer project>, <zone>)',
    purpose: `${company.name}: their JAKH ERP system.`, hostname: `${name}.jakh.net`, aliases: [], database: `jakh_${snake}`,
    owner_login: contact?.email || '<owner email the customer controls>', db_role: `jakh_${snake}_app`, company_name: company.name,
    country: company.emirate === 'outside' ? '<country code>' : 'AE', currency: company.emirate === 'outside' ? '<currency>' : 'AED',
    localization: company.emirate === 'outside' ? '<localisation>' : 'l10n_ae', support_login: null,
    db_container: `jakh-${name}-db`, db_network: `jakh-${name}-db-net`, db_subnet: '10.84.0.64/28', db_ip: '10.84.0.66',
    pg_volume: `jakh-${name}-pg`, data_volume: `jakh-${name}-data`, app_network: 'jakh-private', app_alias: `app-${name}`,
    gateway_container: 'jakh-gateway', website_container: null, website_enquiries: false, serving_config_folder: `jakh-${name}-serving`,
    pdf_network: `jakh-${name}-pdf-net`, pdf_subnet: '10.87.0.0/24',
    rehearsal: { subnet: '10.85.0.0/24', db_ip: '10.85.0.66', port_subnet: '10.86.0.0/24', pdf_subnet: '10.88.0.0/24' },
  };
}

export function activationEvidence(ctx, sub) {
  const quote = sub.quote_id
    ? get(ctx.db, "SELECT id FROM quotes WHERE id=? AND company_id=? AND status='accepted'", sub.quote_id, sub.company_id)
    : sub.deal_id ? get(ctx.db, "SELECT id FROM quotes WHERE deal_id=? AND company_id=? AND status='accepted' ORDER BY id DESC LIMIT 1", sub.deal_id, sub.company_id) : null;
  // An unrelated paid invoice of the same company cannot unlock this subscription.
  const invoice = get(ctx.db, `SELECT * FROM invoices WHERE company_id=? AND kind='invoice'
    AND status IN ('sent','paid') AND currency=?
    AND (subscription_id=? OR (subscription_id IS NULL AND quote_id=?))
    ORDER BY issue_date,id LIMIT 1`, sub.company_id, sub.currency, sub.id, quote?.id ?? null);
  const paid = invoice ? billing.settled(ctx, invoice.id).paid_cents : 0;
  return { order: Boolean(quote), payment: Boolean(invoice && invoice.amount_cents > 0 && paid >= invoice.amount_cents),
    order_id: quote?.id ?? null, invoice_id: invoice?.id ?? null };
}

function checks(ctx, sub) {
  const usage = Boolean((sub.usage_connected ?? sub.usage_key) && sub.usage_checked_at && !sub.usage_error);
  return { ...activationEvidence(ctx, sub), notice: Boolean(sub.non_renewal_at), usage };
}

export function lifecycle(ctx, sub) {
  const settings = businessSettings(ctx.db);
  const name = sub.tenant_name || tenantName(get(ctx.db, 'SELECT name FROM companies WHERE id = ?', sub.company_id).name);
  const done = all(ctx.db, 'SELECT * FROM subscription_tasks WHERE subscription_id = ?', sub.id);
  const auto = checks(ctx, sub);
  const fillText = text => (text ? text.replaceAll('{name}', name).replaceAll('{export_days}', settings.export_days) : text);
  const tasks = Object.fromEntries(Object.entries(PHASES).map(([phase, list]) => [phase, list.map(item => {
    const row = done.find(task => task.phase === phase && task.key === item.key);
    return { ...item, title: fillText(item.title), help: fillText(item.help), commands: item.commands?.map(fillText),
      done: item.auto ? auto[item.auto] || Boolean(row?.done_at) : Boolean(row?.done_at), done_at: row?.done_at || null, note: row?.note || null, automatic: Boolean(item.auto) };
  })]));
  const company = get(ctx.db, 'SELECT * FROM companies WHERE id = ?', sub.company_id);
  const contact = get(ctx.db, 'SELECT * FROM contacts WHERE company_id = ? AND email IS NOT NULL ORDER BY id LIMIT 1', sub.company_id);
  const usage = all(ctx.db, 'SELECT * FROM usage_records WHERE subscription_id = ? ORDER BY date DESC, id DESC LIMIT 24', sub.id);
  const notice = sub.term_end ? addDays(sub.term_end, -Number(settings.notice_days || 30)) : null;
  return {
    tenant: name, record: tenantRecord(company, contact, name), tasks, checks: auto, usage,
    activation_events: all(ctx.db, "SELECT id,body,user_id,occurred_at FROM activities WHERE subscription_id=? AND kind='system' AND body LIKE 'Activation review: %' ORDER BY id DESC", sub.id).flatMap(row => {
      try { const event=JSON.parse(row.body.slice('Activation review: '.length)); return event.schema === 1 ? [{...event,id:row.id,actor_id:event.actor_user_id ?? row.user_id,occurred_at:row.occurred_at}] : []; }
      catch { return []; }
    }),
    latest_usage: usage[0] || null, over_contract: Boolean(usage[0] && usage[0].active_users > sub.users),
    notice_deadline: notice, renewal_due: Boolean(sub.term_end && sub.term_end <= addDays(today(ctx), 60) && sub.status === 'active'),
  };
}

// ---- Actions ----------------------------------------------------------------------------------

export function activate(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate({ start_date: ['Start date', r.date({ required: true })], term_months: ['Term (months)', r.integer(1, 60, { required: true })] },
    { start_date: today(ctx), term_months: 12, ...input });
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    if (!['onboarding', 'paused'].includes(sub.status)) throw new HttpError(400, 'Only an onboarding or paused subscription can be activated.');
    const evidence = activationEvidence(ctx, sub);
    const missing = [!evidence.order && 'accepted order', !evidence.payment && 'fully paid first invoice'].filter(Boolean);
    const override = input.override === true;
    if (input.override !== undefined && typeof input.override !== 'boolean') throw new FieldError('override', 'Choose the explicit exception action.');
    if (override && ctx.user?.role !== 'admin') throw new HttpError(403, 'Only an admin may approve an activation exception.');
    const reason = override ? r.text(2000, { required: true })(input.override_reason, 'override_reason', 'Exception reason') : null;
    if (override && reason.length < 15) throw new FieldError('override_reason', 'Explain the exception in at least 15 characters.');
    if (missing.length && !override) throw new HttpError(400, 'Activation requires an accepted order and a fully paid first invoice linked to this subscription. An admin may approve a documented exception.');
    const termEnd = periodEnd(values.start_date, values.term_months);
    update(ctx.db, 'subscriptions', id, version, { status: 'active', start_date: values.start_date, term_months: values.term_months, term_end: termEnd,
      activated_at: sub.activated_at || iso(ctx) }, iso(ctx));
    log(ctx, 'system', 'Activation review: '+JSON.stringify({schema:1,actor_user_id:ctx.user.id,actor_name:ctx.user.name,actor_role:ctx.user.role,
      order_id:evidence.order_id,invoice_id:evidence.invoice_id,missing_conditions:JSON.stringify(missing),
      exception_reason:override ? reason : null,start_date:values.start_date,term_months:values.term_months}),
      {company_id:sub.company_id,subscription_id:id});
    if (override) log(ctx, 'system', `Activation exception approved by admin. Missing: ${missing.join(', ') || 'none'}. Reason: ${reason}`, { company_id: sub.company_id, subscription_id: id });
    log(ctx, 'system', `Subscription active from ${values.start_date}; the first term ends ${termEnd}.`, { company_id: sub.company_id, subscription_id: id });
    syncMrr(ctx, id, values.start_date);
    return { id };
  });
}

/** The renewed term, at the price announced for it when there is one. */
export function renewalChanges(sub, termEnd) {
  return { term_end: termEnd, ...(sub.next_price_cents !== null ? { price_cents: sub.next_price_cents, next_price_cents: null } : {}) };
}

/** A new price from the next term, told to the customer before the notice deadline; an empty price withdraws it. */
export function announcePrice(ctx, id, input) {
  const version = requireVersion(input);
  const { price_cents: price } = validate({ price_cents: ['Price per user from the renewal', r.cents({ max: 1_000_000_00 })] }, input);
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    const links = { company_id: sub.company_id, subscription_id: id };
    if (price === null) {
      update(ctx.db, 'subscriptions', id, version, { next_price_cents: null }, iso(ctx));
      log(ctx, 'system', 'The price announced for the renewal was withdrawn.', links);
      return { id, facts: null };
    }
    if (sub.status !== 'active' || !sub.term_end || !sub.auto_renew || sub.non_renewal_at) throw new HttpError(400, 'Only an active subscription that renews can get a new price from its renewal.');
    if (price === sub.price_cents) throw new FieldError('price_cents', 'That is the price now.');
    const by = addDays(sub.term_end, -Number(businessSettings(ctx.db).notice_days || 30));
    if (today(ctx) >= by) throw new HttpError(400, `The customer must hear of a new price before ${by}, the last day to give notice for this term. Announce it in the next term.`);
    update(ctx.db, 'subscriptions', id, version, { next_price_cents: price }, iso(ctx));
    const from = addDays(sub.term_end, 1);
    log(ctx, 'system', `New price from ${from}: ${(price / 100).toFixed(2)} ${sub.currency} per user per month (now ${(sub.price_cents / 100).toFixed(2)}). Told to the customer's admins by email.`, links);
    return { id, facts: { company_id: sub.company_id, from, by, price_cents: price, now_cents: sub.price_cents, currency: sub.currency } };
  });
}

export function renew(ctx, id, input) {
  const version = requireVersion(input);
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    if (!sub.term_end) throw new HttpError(400, 'Activate the subscription first; then it has a term to renew.');
    if (sub.non_renewal_at) throw new HttpError(400, 'Notice of non-renewal was given. Withdraw it first if the customer changed their mind.');
    const next = periodEnd(addDays(sub.term_end, 1), sub.term_months || 12, anchorOf(sub));
    update(ctx.db, 'subscriptions', id, version, renewalChanges(sub, next), iso(ctx));
    log(ctx, 'system', `Renewed: the term now ends ${next}.`, { company_id: sub.company_id, subscription_id: id });
    syncMrr(ctx, id, addDays(sub.term_end, 1));
    return { id, term_end: next };
  });
}

export function setRenewal(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate({ auto_renew: ['Renews automatically', r.bool()], withdraw_notice: ['Withdraw the notice', r.bool()], give_notice: ['Give notice', r.bool()] }, input, { partial: true });
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    const changes = {};
    if (values.give_notice) Object.assign(changes, { non_renewal_at: iso(ctx), auto_renew: 0, notice_by: null });
    if (values.withdraw_notice) Object.assign(changes, { non_renewal_at: null, auto_renew: 1, notice_by: null });
    if (values.auto_renew !== undefined && values.auto_renew !== null) changes.auto_renew = values.auto_renew;
    update(ctx.db, 'subscriptions', id, version, changes, iso(ctx));
    log(ctx, 'system', values.give_notice ? 'Notice of non-renewal recorded.' : values.withdraw_notice ? 'Notice of non-renewal withdrawn.' : changes.auto_renew ? 'Renews automatically.' : 'Does not renew automatically.',
      { company_id: sub.company_id, subscription_id: id });
    return { id };
  });
}

export function end(ctx, id, input) {
  const version = requireVersion(input);
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    update(ctx.db, 'subscriptions', id, version, { status: 'cancelled', ended_at: iso(ctx), auto_renew: 0, next_step: null, next_step_date: null }, iso(ctx));
    log(ctx, 'system', 'Subscription ended.', { company_id: sub.company_id, subscription_id: id });
    syncMrr(ctx, id);
    return { id };
  });
}

/** More users now (invoiced pro rata to the end of what is already invoiced), or a new total from a date. */
/**
 * What a new number of users costs: a customer on the website's packs moves with them, up and down, because the
 * website promises the cheaper pack total at every size. So 10 users at $12 who become 25 pay $10 each, $250 a
 * month, and 22 users are billed as the Team pack of 25. A price agreed with the customer stays unless a new one
 * is given.
 */
export function userTerms(sub, users, given = null) {
  if (given !== null) return { users, price_cents: given };
  const published = packOf(sub.users, sub.price_cents, sub.currency) || sub.price_cents === listRate(sub.currency);
  const terms = packTerms(users, sub.currency);
  if (!published || !terms) return { users, price_cents: sub.price_cents };
  if (terms.contact) throw new FieldError('price_cents', `More than ${PACK_MAX_USERS} users is priced on request. Enter the agreed price per user.`);
  return { users: terms.users, price_cents: terms.price_cents, pack: terms.pack };
}

export function changeUsers(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate({ users: ['Users in total', r.integer(1, 100000, { required: true })], effective_date: ['From', r.date({ required: true })], price_cents: ['Price per user', r.cents({ max: 1_000_000_00 })] },
    { effective_date: today(ctx), ...input });
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    const next = userTerms(sub, values.users, values.price_cents ?? null);
    const repriced = next.price_cents !== sub.price_cents;
    if (next.users === sub.users && !repriced) {
      throw new FieldError('users', values.users === sub.users ? 'That is the current number of users.' : `${values.users} users cost less as the ${packName(next.pack)} of ${next.users}, which they have already.`);
    }
    const before = sub.users * sub.price_cents;
    const after = next.users * next.price_cents;
    const inPeriod = Boolean(sub.billed_until && values.effective_date <= sub.billed_until);
    // What the running invoiced period is paid for: after a reduction inside it, still the total before.
    const paid = inPeriod && sub.period_high_until === sub.billed_until ? Math.max(sub.period_high_cents, before) : before;
    const links = { company_id: sub.company_id, subscription_id: id };
    const withdrawn = repriced && sub.next_price_cents !== null;
    update(ctx.db, 'subscriptions', id, version, { users: next.users, price_cents: next.price_cents, ...(withdrawn ? { next_price_cents: null } : {}),
      ...(inPeriod && after < paid ? { period_high_cents: paid, period_high_until: sub.billed_until } : {}) }, iso(ctx));
    const amount = cents => `${(cents / 100).toFixed(2)} ${sub.currency}`;
    log(ctx, 'system', `Users: ${sub.users} → ${next.users} from ${values.effective_date}${next.users !== values.users ? ` (${values.users} asked for; the ${packName(next.pack)} costs less)` : ''}${repriced
      ? `. Price per user: ${amount(sub.price_cents)} → ${amount(next.price_cents)}${next.pack ? `, ${packName(next.pack)}` : ''}; ${amount(after)} a month` : ''}.`, links);
    if (withdrawn) log(ctx, 'system', 'The price announced for the renewal was for the earlier number of users, so it is withdrawn. Announce it again if it still applies.', links);
    syncMrr(ctx, id, values.effective_date);
    let invoiceId = null;
    if (inPeriod && after > paid) {
      const months = CYCLE_MONTHS[sub.billing_cycle] || 1;
      // The invoiced period that is running: its own invoice says where it started.
      const billed = get(ctx.db, "SELECT period_start FROM invoices WHERE subscription_id = ? AND kind = 'invoice' AND status != 'void' AND period_end = ? AND period_start IS NOT NULL ORDER BY period_start LIMIT 1",
        id, sub.billed_until);
      const periodStart = billed?.period_start || addMonths(addDays(sub.billed_until, 1), -months, anchorOf(sub));
      const periodDays = daysBetween(periodStart, sub.billed_until) + 1;
      const remaining = daysBetween(values.effective_date, sub.billed_until) + 1;
      const span = `${values.effective_date} to ${sub.billed_until} (pro rata, ${remaining} of ${periodDays} days)`;
      const part = cents => Math.round((cents * months * remaining) / periodDays);
      // At the same price: the added users. At another price: the new monthly total less the one already invoiced.
      const line = !repriced && paid === before ? { description: `Additional users, JAKH ERP subscription: ${span}`, quantity: next.users - sub.users, unit_cents: part(next.price_cents) }
        : { description: `JAKH ERP subscription, from ${sub.users} to ${next.users} users${next.pack ? ` (${packName(next.pack)})` : ''}, the difference to what is invoiced: ${span}`, quantity: 1, unit_cents: part(after - paid) };
      invoiceId = billing.createInvoice(ctx, { kind: 'invoice', company_id: sub.company_id, subscription_id: id, currency: sub.currency,
        period_start: values.effective_date, period_end: sub.billed_until, lines: [{ ...line, tax_bp: billing.defaultTaxBp(ctx, sub.company_id) }] }).id;
    }
    // A period invoice drafted before the change still has the earlier number of users.
    const stale = all(ctx.db, "SELECT id FROM invoices WHERE subscription_id = ? AND kind = 'invoice' AND status = 'draft' AND period_end >= ? AND id != ?", id, values.effective_date, invoiceId ?? 0).map(row => row.id);
    return { id, invoiceId, users: next.users, price_cents: next.price_cents, stale_drafts: stale, price_withdrawn: withdrawn };
  });
}

export function recordUsage(ctx, id, input) {
  const values = validate({ date: ['Date', r.date({ required: true })], active_users: ['Active users', r.integer(0, 100000, { required: true })], note: ['Note', r.line(200)] },
    { date: today(ctx), ...input });
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    insert(ctx.db, 'usage_records', { subscription_id: id, ...values, source: 'manual', created_at: iso(ctx) });
    if (values.active_users > sub.users) {
      log(ctx, 'system', `${values.active_users} active users on ${values.date}: ${values.active_users - sub.users} more than the ${sub.users} contracted.`, { company_id: sub.company_id, subscription_id: id });
    }
    return { id };
  });
}

export function setTask(ctx, id, input) {
  const phase = r.choice(PHASES, { required: true })(input.phase, 'phase', 'Checklist');
  const key = r.choice(Object.fromEntries(PHASES[phase].map(item => [item.key, 1])), { required: true })(input.key, 'key', 'Step');
  const note = r.line(300)(input.note, 'note', 'Note');
  const done = input.done === true;
  return transaction(ctx.db, () => {
    const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
    run(ctx.db, `INSERT INTO subscription_tasks (subscription_id, phase, key, done_at, note, user_id) VALUES (?, ?, ?, ?, ?, ?)
      ON CONFLICT(subscription_id, phase, key) DO UPDATE SET done_at = excluded.done_at, note = COALESCE(excluded.note, subscription_tasks.note), user_id = excluded.user_id`,
    id, phase, key, done ? iso(ctx) : null, note, ctx.user?.id ?? null);
    const item = PHASES[phase].find(entry => entry.key === key);
    if (done) log(ctx, 'system', `${phase === 'onboarding' ? 'Onboarding' : 'Offboarding'} step done: ${item.title.replaceAll('{name}', sub.tenant_name || 'the system')}${note ? ` (${note})` : ''}.`, { company_id: sub.company_id, subscription_id: id });
    if (!sub.tenant_name && key === 'tenant_record' && done) touch(ctx.db, 'subscriptions', id, { tenant_name: lifecycle(ctx, sub).tenant }, iso(ctx));
    return { id };
  });
}

export function renewalsAndUsage(ctx) {
  const horizon = addDays(today(ctx), 60);
  const settings = businessSettings(ctx.db);
  const renewals = all(ctx.db, `SELECT subscriptions.id, subscriptions.term_end, subscriptions.auto_renew, subscriptions.non_renewal_at, subscriptions.users, companies.name AS company
    FROM subscriptions JOIN companies ON companies.id = subscriptions.company_id WHERE subscriptions.status = 'active' AND subscriptions.term_end <= ? ORDER BY subscriptions.term_end`, horizon)
    .map(row => ({ ...row, notice_deadline: addDays(row.term_end, -Number(settings.notice_days || 30)) }));
  const over = all(ctx.db, `SELECT subscriptions.id, subscriptions.users, companies.name AS company,
      (SELECT active_users FROM usage_records WHERE subscription_id = subscriptions.id ORDER BY date DESC, id DESC LIMIT 1) AS active_users
    FROM subscriptions JOIN companies ON companies.id = subscriptions.company_id WHERE subscriptions.status IN ('onboarding', 'active')`)
    .filter(row => row.active_users !== null && row.active_users > row.users);
  return { renewals, over_contract: over };
}
