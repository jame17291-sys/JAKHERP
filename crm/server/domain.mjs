import { QUOTE_TERMS } from './legal.mjs';

// Business vocabulary and rules for JAKH's own sales: website enquiries become
// deals, won deals become subscriptions ($ per user per month), subscriptions
// are billed. Shared by the server and (through /api/meta) the browser.

export const STAGES = [
  { id: 'new', label: 'New lead', open: true },
  { id: 'qualified', label: 'Qualified', open: true },
  { id: 'demo', label: 'Demo', open: true },
  { id: 'proposal', label: 'Proposal', open: true },
  { id: 'negotiation', label: 'Negotiation', open: true },
  { id: 'won', label: 'Won', open: false },
  { id: 'lost', label: 'Lost', open: false },
];
export const STAGE_IDS = Object.fromEntries(STAGES.map(stage => [stage.id, stage.label]));
export const OPEN_STAGES = STAGES.filter(stage => stage.open).map(stage => stage.id);

export const SOURCES = {
  website_demo: 'Website demo request',
  website_contact: 'Website contact form',
  website_checklist: 'Website checklist',
  referral: 'Referral',
  linkedin: 'LinkedIn',
  event: 'Event',
  outbound: 'Outbound',
  partner: 'Partner',
  other: 'Other',
};
export const SOURCE_BY_KIND = { demo: 'website_demo', contact: 'website_contact', resource: 'website_checklist' };

// Website form vocabulary: the same values the website and JAKH ERP accept.
export const ENQUIRY_KINDS = { demo: 'Demo request', contact: 'Contact', resource: 'Checklist request' };
export const ROLES = { owner: 'Owner', director: 'Director', commercial: 'Commercial', finance: 'Finance', operations: 'Operations', it: 'IT', other: 'Other' };
export const COMPANY_SIZES = { '1-10': '1–10', '11-50': '11–50', '51-200': '51–200', '201-500': '201–500', '500+': '500+' };
export const CONTACT_TOPICS = { sales: 'Sales', implementation: 'Implementation', support: 'Support', privacy: 'Privacy', other: 'Other' };
export const LANGUAGES = { en: 'English', ar: 'Arabic' };

export const ENQUIRY_STATUSES = { new: 'New', replied: 'Replied', converted: 'Converted', not_fit: 'Not a fit', spam: 'Spam' };
export const OPEN_ENQUIRY_STATUSES = ['new', 'replied'];

export const SEGMENTS = {
  general: 'General contractor', mep: 'MEP', fitout: 'Fit-out and interiors', civil: 'Civil and infrastructure',
  specialist: 'Specialist trade', developer: 'Developer or owner', consultant: 'Consultant', other: 'Other',
};
export const EMIRATES = {
  dubai: 'Dubai', abu_dhabi: 'Abu Dhabi', sharjah: 'Sharjah', ajman: 'Ajman', umm_al_quwain: 'Umm Al Quwain',
  ras_al_khaimah: 'Ras Al Khaimah', fujairah: 'Fujairah', outside: 'Outside the UAE',
};

export const SUBSCRIPTION_STATUSES = { onboarding: 'Onboarding', active: 'Active', paused: 'Paused', cancelled: 'Cancelled' };
export const BILLED_SUBSCRIPTION_STATUSES = ['onboarding', 'active'];
export const IMPLEMENTATION_STAGES = {
  kickoff: 'Kick-off', configuration: 'Configuration', migration: 'Data migration',
  training: 'Training', golive: 'Go-live', complete: 'Complete',
};
export const BILLING_CYCLES = { monthly: 'Monthly', quarterly: 'Quarterly', annual: 'Annual' };
export const CYCLE_MONTHS = { monthly: 1, quarterly: 3, annual: 12 };

export const INVOICE_STATUSES = { draft: 'Draft', sent: 'Issued', paid: 'Paid', converted: 'Invoiced', void: 'Void' };
export const INVOICE_KINDS = { invoice: 'Invoice', proforma: 'Proforma invoice', credit_note: 'Credit note' };
export const PAYMENT_METHODS = { bank_transfer: 'Bank transfer', cheque: 'Cheque', cash: 'Cash', card: 'Card', other: 'Other' };
// UAE VAT: 5% standard rate; a supply can be zero-rated (for example some exports
// of services). VAT is charged only once JAKH's TRN is entered in Settings.
export const VAT_TREATMENTS = { standard: 'Standard rate (UAE)', zero_rated: 'Zero-rated' };
export const UAE_VAT_BP = 500;

// Quotations for the JAKH ERP subscription. Lines are charged per month (the
// subscription) or once (implementation, migration, training). The document
// is printed in English or Arabic.
export const QUOTE_STATUSES = { draft: 'Draft', sent: 'Sent', accepted: 'Accepted', declined: 'Declined' };
export const OPEN_QUOTE_STATUSES = ['draft', 'sent'];
export const LINE_FREQUENCIES = { monthly: 'Per month', once: 'One-off' };
export const TERM_MONTHS = { 1: '1 month', 3: '3 months', 6: '6 months', 12: '12 months', 24: '24 months', 36: '36 months' };
export const LINE_TEMPLATES = {
  subscription: { label: 'JAKH ERP subscription', frequency: 'monthly', en: 'JAKH ERP subscription, all apps (per user, per month)', ar: 'اشتراك JAKH ERP، جميع التطبيقات (لكل مستخدم شهرياً)' },
  implementation: { label: 'Implementation', frequency: 'once', en: 'Implementation (one-off)', ar: 'التنفيذ (لمرة واحدة)' },
  migration: { label: 'Data migration', frequency: 'once', en: 'Data migration', ar: 'ترحيل البيانات' },
  training: { label: 'Training', frequency: 'once', en: 'Training', ar: 'التدريب' },
  custom: { label: 'Custom work', frequency: 'once', en: 'Custom work', ar: 'أعمال مخصصة' },
};
export const QUOTE_INTRO = {
  en: 'Thank you for considering JAKH ERP. Please find our quotation below.',
  ar: 'شكراً لاهتمامكم بنظام JAKH ERP. يسعدنا أن نقدم لكم عرض السعر التالي.',
};
export function lineAmount(line) {
  return Math.round((line.quantity * line.unit_cents * (10000 - (line.discount_bp || 0))) / 10000);
}

/** Per month, per billing period, one-off, and the first term with tax. */
export function quoteTotals(quote, lines) {
  const priced = lines.map(line => ({ ...line, amount_cents: lineAmount(line) }));
  const monthly = priced.filter(line => line.frequency === 'monthly').reduce((total, line) => total + line.amount_cents, 0);
  const once = priced.filter(line => line.frequency === 'once').reduce((total, line) => total + line.amount_cents, 0);
  const periodMonths = CYCLE_MONTHS[quote.billing_cycle] || 1;
  const subtotal = monthly * quote.term_months + once;
  const tax = Math.round((subtotal * (quote.tax_bp || 0)) / 10000);
  return {
    lines: priced, monthly_cents: monthly, period_months: periodMonths, per_period_cents: monthly * periodMonths, once_cents: once,
    term_months: quote.term_months, subtotal_cents: subtotal, tax_cents: tax, total_cents: subtotal + tax,
  };
}
export const LOST_REASONS = {
  price: 'Price', timing: 'Timing', no_response: 'No response', competitor: 'Chose another system',
  not_fit: 'Not a fit', internal: 'Built or kept their own', other: 'Other',
};
export const ACTIVITY_KINDS = { note: 'Note', call: 'Call', email: 'Email', meeting: 'Meeting', whatsapp: 'WhatsApp', step: 'Completed next step', system: 'Update' };
export const LOGGED_ACTIVITY_KINDS = ['note', 'call', 'email', 'meeting', 'whatsapp'];

// The UAE dirham is pegged at 3.6725 per US dollar; summaries add AED amounts
// to USD at that rate and say so.
export const CURRENCIES = { USD: 1, AED: 3.6725 };

export const DEFAULT_SETTINGS = {
  business_name: 'JAKH',
  default_price_cents: '1000',
  default_currency: 'USD',
  invoice_prefix: 'JAKH',
  // The letterhead on quotations; empty values are left off the document.
  legal_name: 'JAKH Enterprises',
  business_address: '',
  business_email: '',
  business_phone: '',
  business_website: 'jakh.net',
  tax_number: '',
  quote_validity_days: '30',
  quote_tax_label: 'VAT',
  quote_terms_en: QUOTE_TERMS.en,
  quote_terms_ar: QUOTE_TERMS.ar,
  vat_rate_bp: String(UAE_VAT_BP),
  payment_terms_days: '14',
  notice_days: '30',
  suspension_days: '30',
  export_days: '30',
  jurisdiction: 'the United Arab Emirates',
  courts: '[emirate to be confirmed]',
  bank_name: '',
  bank_account_name: '',
  bank_iban: '',
  bank_swift: '',
  auto_invoice: 'draft',
  auto_invoice_days: '7',
  reminders_enabled: '1',
  inbound_address: '',
  meeting_link: '',
  demo_minutes: '45',
  booking_url: '',
  spam_retention_days: '90',
  demo_access_days: '3',
};
export const AUTO_INVOICE = { off: 'Off', draft: 'Draft them for me to check and send', send: 'Issue and email them automatically' };

// Annex A of a quotation: the implementation scope, accepted with the order. Headings in
// both languages; bodies are written per customer (standard wording only where it is generic).
export const SCOPE_SECTIONS = [
  { key: 'modules', en: 'Modules and processes in scope', ar: 'التطبيقات والعمليات المشمولة' },
  { key: 'migration', en: 'Data migration', ar: 'ترحيل البيانات' },
  { key: 'training', en: 'Training', ar: 'التدريب' },
  { key: 'timeline', en: 'Timeline and milestones', ar: 'الجدول الزمني والمراحل' },
  { key: 'acceptance', en: 'Acceptance', ar: 'القبول',
    default_en: "Each milestone is accepted in writing by the Customer once its acceptance criteria are met. Go-live follows the Customer's written acceptance.",
    default_ar: 'يقبل العميل كل مرحلة كتابياً عند استيفاء معايير قبولها، ويبدأ التشغيل بعد القبول الكتابي من العميل.' },
  { key: 'customer', en: 'Customer responsibilities', ar: 'مسؤوليات العميل',
    default_en: 'The Customer names a project lead, makes its data and staff available for workshops and training on time, and provides the Google Cloud project as agreed.',
    default_ar: 'يعيّن العميل مسؤولاً للمشروع، ويتيح بياناته وموظفيه لورش العمل والتدريب في الوقت المحدد، ويوفر مشروع Google Cloud كما اتُّفق.' },
  { key: 'out_of_scope', en: 'Out of scope', ar: 'خارج النطاق' },
  { key: 'change', en: 'Changes to the scope', ar: 'تعديل النطاق',
    default_en: 'Work outside this scope is agreed in writing before it starts and quoted separately.',
    default_ar: 'يُتفق كتابياً على أي عمل خارج هذا النطاق قبل البدء به، ويُسعَّر بشكل منفصل.' },
];

// Asia/Dubai is UTC+4 all year (no daylight saving). The UAE weekend is
// Saturday and Sunday. Public holidays are not counted here.
export const UAE_OFFSET_MS = 4 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

export function dubaiDate(ms) {
  return new Date(ms + UAE_OFFSET_MS).toISOString().slice(0, 10);
}

export function addDays(date, days) {
  const value = new Date(`${date}T00:00:00Z`);
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

/** The website promises a reply within one working day. */
export function replyDueAt(receivedIso) {
  let due = Date.parse(receivedIso) + DAY_MS;
  for (;;) {
    const weekday = new Date(due + UAE_OFFSET_MS).getUTCDay();
    if (weekday !== 0 && weekday !== 6) return new Date(due).toISOString();
    due += DAY_MS;
  }
}

export function monthlyCents(users, priceCents) {
  return Number.isInteger(users) && users > 0 && Number.isInteger(priceCents) ? users * priceCents : 0;
}

export function toUsdCents(cents, currency) {
  return Math.round((cents || 0) / (CURRENCIES[currency] || 1));
}

export function meta() {
  return {
    stages: STAGES, sources: SOURCES, enquiryKinds: ENQUIRY_KINDS, enquiryStatuses: ENQUIRY_STATUSES,
    roles: ROLES, companySizes: COMPANY_SIZES, contactTopics: CONTACT_TOPICS, languages: LANGUAGES,
    segments: SEGMENTS, emirates: EMIRATES, subscriptionStatuses: SUBSCRIPTION_STATUSES,
    implementationStages: IMPLEMENTATION_STAGES, billingCycles: BILLING_CYCLES, cycleMonths: CYCLE_MONTHS,
    invoiceStatuses: INVOICE_STATUSES, lostReasons: LOST_REASONS, activityKinds: ACTIVITY_KINDS,
    loggedActivityKinds: LOGGED_ACTIVITY_KINDS, currencies: CURRENCIES,
    quoteStatuses: QUOTE_STATUSES, lineFrequencies: LINE_FREQUENCIES, termMonths: TERM_MONTHS, lineTemplates: LINE_TEMPLATES,
    quoteIntro: QUOTE_INTRO, invoiceKinds: INVOICE_KINDS, paymentMethods: PAYMENT_METHODS, vatTreatments: VAT_TREATMENTS,
    autoInvoice: AUTO_INVOICE, scopeSections: SCOPE_SECTIONS,
  };
}
