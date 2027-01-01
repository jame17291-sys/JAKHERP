// The daily round: next-period subscription invoices (drafted, or issued and
// emailed), payment reminders before and after the due date, and the notice
// before suspension that the agreement requires (section 5.3). Each reminder
// goes once per invoice; the owner is told what happened and what needs them.
import { all, get, insert, touch, transaction } from './db.mjs';
import { businessSettings, iso, log, today } from './common.mjs';
import * as billing from './billing.mjs';
import * as docs from './documents.mjs';
import { addDays, CYCLE_MONTHS, periodEnd } from './domain.mjs';
import { renewalChanges } from './lifecycle.mjs';
import { missingNotes } from './service.mjs';
import { syncMrr } from './mrr.mjs';
import { alertOwner, isEmail } from './mailer.mjs';
import { HttpError } from './validate.mjs';
import * as outbox from './outbox.mjs';
import { orderAgreement } from './store.mjs';
import { checkUsage, reportSubscription, reportedSubscriptions } from './usage.mjs';
import { retentionCleanUp } from './privacy.mjs';
import { syncDemo } from './demo.mjs';

const days = (from, to) => Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86400000);

const TEXT = {
  en: {
    hello: name => (name ? `Dear ${name},` : 'Hello,'),
    regards: (legal) => `Kind regards,\n${legal}`,
    invoice: d => [`Invoice ${d.number} from ${d.legal}`, `Please find attached invoice ${d.number} for ${d.amount}, due on ${d.due}. ${d.bank ? 'Our bank details are on the invoice.' : 'If you need our payment details, reply to this email.'}`],
    before: d => [`Reminder: invoice ${d.number} is due on ${d.due}`, `This is a friendly reminder that invoice ${d.number} for ${d.amount} is due on ${d.due}. If you have already paid, thank you, and please ignore this message.`],
    due: d => [`Invoice ${d.number} is due`, `Invoice ${d.number} for ${d.amount} was due on ${d.due}. If you have already paid, thank you; otherwise please arrange the transfer, using the invoice number as the reference.`],
    late_7: d => [`Invoice ${d.number} is overdue`, `Invoice ${d.number} for ${d.amount} was due on ${d.due} and is now ${d.late} days overdue. Please arrange payment, or reply if something is wrong with the invoice.`],
    late_14: d => [`Second reminder: invoice ${d.number} is overdue`, `Invoice ${d.number} for ${d.amount} is ${d.late} days overdue. Please arrange payment this week, or reply to agree a date.`],
    suspension: d => [`Invoice ${d.number}: notice before suspension`, `Invoice ${d.number} for ${d.amount} is ${d.late} days overdue. ${d.agreement ? 'Under section 5.3 of the JAKH Subscription Agreement, this' : 'This'} is our written notice that the service may be suspended if the invoice is not paid within 10 days of this notice. Your data is not deleted during a suspension. If you have paid, please send us the transfer reference.`],
  },
  ar: {
    hello: name => (name ? `مرحباً ${name}،` : 'مرحباً،'),
    regards: (legal) => `مع خالص التحية،\n${legal}`,
    invoice: d => [`الفاتورة ${d.number} من ${d.legal}`, `مرفق الفاتورة رقم ${d.number} بمبلغ ${d.amount}، وتستحق في ${d.due}. ${d.bank ? 'بيانات الحساب المصرفي مذكورة في الفاتورة.' : 'إذا احتجتم إلى بيانات الدفع فردّوا على هذه الرسالة.'}`],
    before: d => [`تذكير: الفاتورة ${d.number} تستحق في ${d.due}`, `نذكّركم بأن الفاتورة رقم ${d.number} بمبلغ ${d.amount} تستحق في ${d.due}. إذا تم السداد فشكراً لكم، ويرجى تجاهل هذه الرسالة.`],
    due: d => [`الفاتورة ${d.number} مستحقة`, `الفاتورة رقم ${d.number} بمبلغ ${d.amount} كانت مستحقة في ${d.due}. إذا تم السداد فشكراً لكم، وإلا يرجى إجراء التحويل باستخدام رقم الفاتورة مرجعاً.`],
    late_7: d => [`الفاتورة ${d.number} متأخرة`, `الفاتورة رقم ${d.number} بمبلغ ${d.amount} كانت مستحقة في ${d.due} وهي متأخرة الآن ${d.late} يوماً. يرجى ترتيب السداد أو الرد علينا إن كان في الفاتورة ما يستدعي المراجعة.`],
    late_14: d => [`تذكير ثانٍ: الفاتورة ${d.number} متأخرة`, `الفاتورة رقم ${d.number} بمبلغ ${d.amount} متأخرة ${d.late} يوماً. يرجى ترتيب السداد هذا الأسبوع أو الرد لتحديد موعد.`],
    suspension: d => [`الفاتورة ${d.number}: إشعار قبل إيقاف الخدمة`, `الفاتورة رقم ${d.number} بمبلغ ${d.amount} متأخرة ${d.late} يوماً. ${d.agreement ? 'وفقاً للبند 5.3 من اتفاقية اشتراك JAKH، ' : ''}يُعد هذا إشعاراً كتابياً بإمكانية إيقاف الخدمة إذا لم تُسدَّد الفاتورة خلال 10 أيام من هذا الإشعار. لا تُحذف بياناتكم أثناء الإيقاف. إذا تم السداد يرجى إرسال مرجع التحويل.`],
  },
};

function recipient(ctx, invoice) {
  const contact = (invoice.contact_id && get(ctx.db, 'SELECT * FROM contacts WHERE id = ? AND email IS NOT NULL', invoice.contact_id))
    || get(ctx.db, 'SELECT * FROM contacts WHERE company_id = ? AND email IS NOT NULL ORDER BY id LIMIT 1', invoice.company_id);
  return contact && isEmail(contact.email) ? contact : null;
}

function message(ctx, kind, invoice, contact) {
  const words = TEXT[invoice.language] || TEXT.en;
  const settings = businessSettings(ctx.db);
  const balance = billing.getInvoice(ctx, invoice.id).balance_cents;
  const facts = { bank: Boolean(settings.bank_iban), agreement: Boolean(orderAgreement(ctx)), number: invoice.number, amount: docs.money(kind === 'invoice' ? invoice.amount_cents : balance, invoice.currency), legal: settings.legal_name,
    due: docs.docDate(invoice.due_date, docs.WORDS[invoice.language] || docs.WORDS.en), late: invoice.due_date ? days(invoice.due_date, today(ctx)) : 0 };
  const [subject, body] = words[kind](facts);
  return { subject, message: `${words.hello((contact.name || '').split(' ')[0])}\n\n${body}\n\n${words.regards(settings.legal_name)}` };
}

/** Which reminder an open invoice is due for today, or null. */
export function reminderKind(dueDate, day, suspensionDays) {
  if (!dueDate) return null;
  const late = days(dueDate, day);
  if (late < -3) return null;
  if (late < 0) return 'before';
  if (late < 7) return 'due';
  if (late < 14) return 'late_7';
  if (late < suspensionDays) return 'late_14';
  return 'suspension';
}

// One round at a time per database: "Run the daily round now" during the scheduled round (or a
// double click) must not send the same invoice or reminder twice.
const running = new WeakSet();

export async function runDaily(ctx, deps) {
  if (running.has(ctx.db)) throw new HttpError(409, 'The daily round is already running. Look again in a minute.');
  running.add(ctx.db);
  try {
    return await dailyRound(ctx, deps);
  } finally {
    running.delete(ctx.db);
  }
}

const companyName = (ctx, sub) => get(ctx.db, 'SELECT name FROM companies WHERE id = ?', sub.company_id)?.name || `Subscription ${sub.id}`;
const RENEWAL_WARNING_DAYS = 30;

/**
 * Tells a customer's admins that the term renews by itself, 30 days before the last day to say no; once per
 * term. Terms under six months are not announced: their reminders would never stop.
 */
async function announceRenewals(ctx, day, result, portal) {
  const notice = Number(businessSettings(ctx.db).notice_days) || 30;
  for (const sub of all(ctx.db, "SELECT * FROM subscriptions WHERE status = 'active' AND auto_renew = 1 AND non_renewal_at IS NULL AND term_end IS NOT NULL AND term_months >= 6")) {
    const by = addDays(sub.term_end, -notice);
    if (sub.renewal_mailed_for === sub.term_end || day < addDays(by, -RENEWAL_WARNING_DAYS) || day > by) continue;
    const sent = await portal.mail.toAdmins(sub.company_id, 'renewal', renewalFacts(sub, by), { path: '/portal/subscription' });
    if (sent) {
      ctx.db.prepare('UPDATE subscriptions SET renewal_mailed_for = ? WHERE id = ?').run(sub.term_end, sub.id);
      log(ctx, 'system', `The renewal after ${sub.term_end} was announced to the customer, who can say no until ${by}.`, { company_id: sub.company_id, subscription_id: sub.id });
      result.renewals_announced += 1;
    } else result.needs_you.push(`${companyName(ctx, sub)}: the term renews after ${sub.term_end}, and nobody there could be told by email. Tell them before ${by}.`);
  }
}
const renewalFacts = (sub, by = '') => language => ({ end: docs.docDate(sub.term_end, docs.WORDS[language]), by: docs.docDate(by, docs.WORDS[language]), months: sub.term_months || 12, users: sub.users,
  price: docs.money(sub.next_price_cents ?? sub.price_cents, sub.currency) });

/** Auto-renewing terms that have ended move on by one term (the agreement renews them unless notice is given). */
function renewEndedTerms(ctx, day, result, renewed) {
  for (const sub of all(ctx.db, "SELECT * FROM subscriptions WHERE status = 'active' AND term_end IS NOT NULL AND term_end < ?", day)) {
    if (sub.auto_renew && !sub.non_renewal_at) {
      let termEnd = sub.term_end;
      while (termEnd < day) termEnd = periodEnd(addDays(termEnd, 1), sub.term_months || 12, sub.start_date ? Number(sub.start_date.slice(8, 10)) : undefined);
      transaction(ctx.db, () => {
        touch(ctx.db, 'subscriptions', sub.id, renewalChanges(sub, termEnd), iso(ctx));
        log(ctx, 'system', `Renewed automatically: the term now ends ${termEnd}${sub.next_price_cents !== null ? `, at ${(sub.next_price_cents / 100).toFixed(2)} ${sub.currency} per user` : ''}.`, { company_id: sub.company_id, subscription_id: sub.id });
        syncMrr(ctx, sub.id, addDays(sub.term_end, 1));
      });
      result.renewed += 1;
      renewed.push(sub.id);
      if (sub.amc_hours) result.needs_you.push(`${companyName(ctx, sub)}: a new year started. Check the maintenance hours for it (now ${sub.amc_hours}).`);
    } else {
      result.needs_you.push(`${companyName(ctx, sub)}: the term ended on ${sub.term_end} and it does not renew automatically, so no further invoices are made. Renew it or end the subscription.`);
    }
  }
}

async function dailyRound(ctx, { mailer, renderPdf, portal, env = {}, fetchImpl = fetch }) {
  const settings = businessSettings(ctx.db);
  const day = today(ctx);
  const result = { day, renewed: 0, renewals_announced: 0, invoices_drafted: 0, invoices_sent: 0, reminders: 0, suspension_notices: 0, usage_checked: 0, subscriptions_reported: 0, cleaned: {}, needs_you: [] };
  const canEmail = Boolean(mailer && isEmail(settings.business_email));

  // 0. Terms that ended: auto-renewing ones renew; the others stop being invoiced (below).
  const renewed = [];
  renewEndedTerms(ctx, day, result, renewed);
  if (portal && canEmail) {
    for (const id of renewed) {
      const sub = get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id);
      await portal.mail.toAdmins(sub.company_id, 'renewed', renewalFacts(sub), { path: '/portal/subscription' });
    }
    await announceRenewals(ctx, day, result, portal);
  }
  // The monthly service note is due within the first five working days of the month.
  for (const row of missingNotes(ctx)) result.needs_you.push(`${row.name}: the service note for ${row.month} is not written yet. It is due within the first 5 working days of the month.`);

  // 1. Next-period invoices for active subscriptions, a few days before the period starts.
  if (settings.auto_invoice !== 'off') {
    const ahead = addDays(day, Number(settings.auto_invoice_days) || 7);
    for (const sub of all(ctx.db, "SELECT * FROM subscriptions WHERE status = 'active'")) {
      const start = sub.billed_until ? addDays(sub.billed_until, 1) : sub.start_date;
      // After the term only a subscription that renews automatically is invoiced.
      if (!start || start > ahead || (sub.term_end && start > sub.term_end && (sub.non_renewal_at || !sub.auto_renew))) continue;
      if (get(ctx.db, "SELECT id FROM invoices WHERE subscription_id = ? AND kind = 'invoice' AND period_start = ? AND status != 'void'", sub.id, start)) continue;
      const { id } = billing.invoiceFromSubscription(ctx, sub.id);
      result.invoices_drafted += 1;
      if (settings.auto_invoice === 'send' && canEmail) {
        const draft = get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', id);
        const contact = recipient(ctx, draft);
        if (!contact) { result.needs_you.push(`No email contact for subscription ${sub.id}: invoice left as a draft.`); continue; }
        if (!settings.bank_iban && !env.STRIPE_SECRET_KEY) { result.needs_you.push(`${companyName(ctx, sub)}: the invoice was left as a draft, because Settings has no bank details and the customer could not pay it.`); continue; }
        billing.issueInvoice(ctx, id, { version: draft.version });
        const issued = get(ctx.db, 'SELECT * FROM invoices WHERE id = ?', id);
        try {
          await outbox.sendDocument(ctx, { type: 'invoice', id, to: contact.email, ...message(ctx, 'invoice', issued, contact) }, { mailer, renderPdf, portal });
          result.invoices_sent += 1;
        } catch {
          result.needs_you.push(`Invoice ${issued.number} was issued but the email failed; send it from Billing.`);
        }
      }
    }
  }

  // 2. Reminders and the notice before suspension.
  if (settings.reminders_enabled !== '0' && canEmail) {
    const suspensionDays = Number(settings.suspension_days) || 30;
    for (const invoice of all(ctx.db, "SELECT * FROM invoices WHERE kind = 'invoice' AND status = 'sent' AND due_date IS NOT NULL")) {
      const kind = reminderKind(invoice.due_date, day, suspensionDays);
      if (!kind || get(ctx.db, 'SELECT id FROM reminders WHERE invoice_id = ? AND kind = ?', invoice.id, kind)) continue;
      if (billing.getInvoice(ctx, invoice.id).balance_cents <= 0) continue;
      const contact = recipient(ctx, invoice);
      if (!contact) { result.needs_you.push(`Invoice ${invoice.number}: no email contact for a reminder.`); continue; }
      try {
        await outbox.sendDocument(ctx, { type: 'invoice', id: invoice.id, to: contact.email, ...message(ctx, kind, invoice, contact) }, { mailer, renderPdf, portal });
      } catch {
        result.needs_you.push(`Invoice ${invoice.number}: the ${kind.replace('_', ' ')} reminder could not be sent.`);
        continue;
      }
      insert(ctx.db, 'reminders', { invoice_id: invoice.id, kind, sent_at: iso(ctx) });
      if (kind === 'suspension') {
        result.suspension_notices += 1;
        if (invoice.subscription_id) ctx.db.prepare('UPDATE subscriptions SET suspension_notice_at = ? WHERE id = ?').run(iso(ctx), invoice.subscription_id);
        log(ctx, 'system', `Notice before suspension sent for invoice ${invoice.number}.`, { company_id: invoice.company_id, subscription_id: invoice.subscription_id });
      } else {
        result.reminders += 1;
      }
    }
    // Ten days after the notice the owner decides whether to suspend (stopping their system is a server step).
    for (const row of all(ctx.db, `SELECT reminders.invoice_id, reminders.sent_at, invoices.number, invoices.company_id FROM reminders JOIN invoices ON invoices.id = reminders.invoice_id
      WHERE reminders.kind = 'suspension' AND invoices.status = 'sent' AND NOT EXISTS (SELECT 1 FROM reminders r2 WHERE r2.invoice_id = reminders.invoice_id AND r2.kind = 'suspension_due')`)) {
      if (days(row.sent_at.slice(0, 10), day) < 10) continue;
      insert(ctx.db, 'reminders', { invoice_id: row.invoice_id, kind: 'suspension_due', sent_at: iso(ctx) });
      result.needs_you.push(`Invoice ${row.number}: 10 days since the notice before suspension. Decide whether to suspend the service.`);
    }
  } else if (settings.reminders_enabled !== '0') {
    result.needs_you.push('Reminders are on, but email is not set up (Brevo and the public email in Settings), so none were sent.');
  }

  // 3. User counts from connected customer systems.
  for (const sub of all(ctx.db, `SELECT subscriptions.id, companies.name FROM subscriptions JOIN companies ON companies.id = subscriptions.company_id
    WHERE subscriptions.status IN ('onboarding', 'active', 'paused') AND subscriptions.usage_key IS NOT NULL AND subscriptions.system_address IS NOT NULL`)) {
    const counted = await checkUsage(ctx, sub.id, fetchImpl).catch(error => ({ ok: false, problem: error.message }));
    if (!counted.ok) result.needs_you.push(`${sub.name}: user count failed. ${counted.problem}`);
    else {
      result.usage_checked += 1;
      if (counted.over) result.needs_you.push(`${sub.name}: ${counted.users} users can sign in; the contract is for ${counted.contracted}. Offer the extra users.`);
    }
  }

  // 3b. The subscription state each connected system's AI connections follow (404: not in that system yet).
  for (const sub of reportedSubscriptions(ctx)) {
    const reported = await reportSubscription(ctx, sub.id, fetchImpl).catch(error => ({ ok: false, problem: error.message }));
    if (!reported.ok) result.needs_you.push(`${sub.name}: the subscription report for AI connections failed. ${reported.problem}`);
    else {
      if (reported.mcp !== 'unavailable') result.subscriptions_reported += 1;
      if (reported.status === 'active' && reported.mcp === 'closed') {
        result.needs_you.push(`${sub.name}: AI connections are closed in their system (the report's last day, ${reported.valid_until}, has passed). Check for an unpaid or missing invoice.`);
      }
    }
  }

  // 4. Leads' demo accounts: who signed in, which ended.
  try {
    const demo = await syncDemo(ctx, fetchImpl);
    result.demo_checked = demo.checked;
    for (const lead of demo.signed_in) result.needs_you.push(`${lead.name} signed in to the demo: a good moment to follow up.`);
  } catch (error) {
    result.needs_you.push(`Demo accounts could not be checked: ${error.message}`);
  }

  // 5. Data kept only as long as needed.
  result.cleaned = retentionCleanUp(ctx);

  insert(ctx.db, 'automation_runs', { ran_at: iso(ctx), day, result: JSON.stringify(result) });
  const happened = result.renewed + result.renewals_announced + result.invoices_drafted + result.invoices_sent + result.reminders + result.suspension_notices;
  if (happened || result.needs_you.length) {
    const lines = [`Terms renewed automatically: ${result.renewed}`, `Renewals announced to customers: ${result.renewals_announced}`, `Invoices drafted: ${result.invoices_drafted}`, `Invoices issued and emailed: ${result.invoices_sent}`, `Payment reminders: ${result.reminders}`,
      `Notices before suspension: ${result.suspension_notices}`, `Customer systems counted: ${result.usage_checked}`, `Subscription reports for AI connections: ${result.subscriptions_reported}`, ...(result.needs_you.length ? ['', 'Needs you:', ...result.needs_you.map(item => `- ${item}`)] : [])];
    await alertOwner(mailer, env, { subject: `JAKH CRM daily round, ${day}`, text: lines.join('\n') });
  }
  return result;
}

export function lastRuns(ctx) {
  return all(ctx.db, 'SELECT * FROM automation_runs ORDER BY id DESC LIMIT 10').map(row => ({ ...row, result: JSON.parse(row.result) }));
}

export { CYCLE_MONTHS };
