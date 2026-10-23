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

export const INVOICE_STATUSES = { draft: 'Draft', sent: 'Sent', paid: 'Paid', void: 'Void' };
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
  default_price_cents: '700',
  default_currency: 'USD',
  invoice_prefix: 'JAKH',
};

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
  };
}
