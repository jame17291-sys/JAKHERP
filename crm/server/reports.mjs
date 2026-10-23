// Business reports: recurring revenue and how it moved, the pipeline forecast,
// win rate and time to close, where customers come from, and money in. All
// amounts are US cents; AED is added at the 3.6725 peg.
import { all } from './db.mjs';
import { today } from './common.mjs';
import { balanceOf } from './billing.mjs';
import { CURRENCIES, LOST_REASONS, OPEN_STAGES, SOURCES, STAGE_IDS, addDays, monthlyCents, toUsdCents } from './domain.mjs';
import { MRR_KINDS } from './mrr.mjs';

// The share of an open deal's value the forecast counts, by stage.
export const STAGE_PROBABILITY = { new: 0.05, qualified: 0.1, demo: 0.25, proposal: 0.5, negotiation: 0.75 };

const monthOf = day => day.slice(0, 7);
function lastMonths(day, count) {
  const [year, month] = day.split('-').map(Number);
  return Array.from({ length: count }, (_, index) => {
    const date = new Date(Date.UTC(year, month - 1 - (count - 1 - index), 1));
    return date.toISOString().slice(0, 7);
  });
}
const nextMonths = (day, count) => {
  const [year, month] = day.split('-').map(Number);
  return Array.from({ length: count }, (_, index) => new Date(Date.UTC(year, month - 1 + index, 1)).toISOString().slice(0, 7));
};
const daysBetween = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / 86400000);

export function mrrMovement(ctx, months = 12) {
  const day = today(ctx);
  const list = lastMonths(day, months);
  const events = all(ctx.db, 'SELECT * FROM mrr_events WHERE day <= ? ORDER BY day, id', day);
  const rows = list.map(month => {
    const inMonth = events.filter(event => monthOf(event.day) === month);
    const change = kind => inMonth.filter(event => kind.includes(event.kind)).reduce((total, event) => total + event.usd_after_cents - event.usd_before_cents, 0);
    const end = events.filter(event => monthOf(event.day) <= month).reduce((total, event) => total + event.usd_after_cents - event.usd_before_cents, 0);
    return { month, new_cents: change(['new', 'reactivation']), expansion_cents: change(['expansion']), contraction_cents: change(['contraction', 'pause']),
      churn_cents: change(['churn']), net_cents: change(Object.keys(MRR_KINDS)), mrr_cents: end };
  });
  rows.forEach((row, index) => { row.start_cents = index ? rows[index - 1].mrr_cents : row.mrr_cents - row.net_cents; });
  return rows;
}

export function businessReport(ctx) {
  const day = today(ctx);
  const yearAgo = addDays(day, -365);
  const movement = mrrMovement(ctx, 12);
  const live = all(ctx.db, "SELECT status, users, price_cents, currency, company_id FROM subscriptions WHERE status IN ('onboarding', 'active')");
  const mrr = live.reduce((total, row) => total + toUsdCents(monthlyCents(row.users, row.price_cents), row.currency), 0);
  const customers = new Set(live.map(row => row.company_id)).size;
  const startOfYear = movement[0].start_cents;
  // Net revenue retention: what the customers of twelve months ago pay now, against what they paid then.
  const windowStart = `${movement[0].month}-01`;
  const perSub = all(ctx.db, `SELECT subscription_id, sum(CASE WHEN day < ? THEN usd_after_cents - usd_before_cents ELSE 0 END) AS then_cents,
    sum(usd_after_cents - usd_before_cents) AS now_cents FROM mrr_events WHERE day <= ? GROUP BY subscription_id`, windowStart, day);
  const cohort = perSub.filter(row => row.then_cents > 0);
  const cohortThen = cohort.reduce((total, row) => total + row.then_cents, 0);
  const cohortNow = cohort.reduce((total, row) => total + row.now_cents, 0);

  // Pipeline forecast by expected close month (deals without a date are counted, not forecast).
  const open = all(ctx.db, `SELECT id, title, stage, users, price_cents, currency, expected_close, source, created_at FROM deals WHERE stage IN (${OPEN_STAGES.map(() => '?').join(', ')})`, ...OPEN_STAGES)
    .map(deal => ({ ...deal, usd_cents: toUsdCents(monthlyCents(deal.users, deal.price_cents), deal.currency) }));
  const forecastMonths = nextMonths(day, 6);
  const forecast = forecastMonths.map(month => {
    const deals = open.filter(deal => deal.expected_close && (monthOf(deal.expected_close) === month || (month === forecastMonths[0] && monthOf(deal.expected_close) < month)));
    return { month, deals: deals.length, mrr_cents: deals.reduce((total, deal) => total + deal.usd_cents, 0),
      weighted_cents: Math.round(deals.reduce((total, deal) => total + deal.usd_cents * (STAGE_PROBABILITY[deal.stage] || 0), 0)) };
  });
  const byStage = OPEN_STAGES.map(stage => {
    const deals = open.filter(deal => deal.stage === stage);
    return { stage, label: STAGE_IDS[stage], probability: STAGE_PROBABILITY[stage], deals: deals.length, mrr_cents: deals.reduce((total, deal) => total + deal.usd_cents, 0) };
  });

  // Closed in the last 12 months.
  const closed = all(ctx.db, "SELECT id, stage, users, price_cents, currency, source, lost_reason, created_at, closed_at FROM deals WHERE stage IN ('won', 'lost') AND closed_at >= ?", yearAgo);
  const won = closed.filter(deal => deal.stage === 'won');
  const lost = closed.filter(deal => deal.stage === 'lost');
  const cycle = won.map(deal => daysBetween(deal.created_at.slice(0, 10), deal.closed_at.slice(0, 10))).sort((a, b) => a - b);
  const wonUsd = won.reduce((total, deal) => total + toUsdCents(monthlyCents(deal.users, deal.price_cents), deal.currency), 0);
  const sales = {
    won: won.length, lost: lost.length, win_rate: closed.length ? won.length / closed.length : null,
    median_days_to_close: cycle.length ? cycle[Math.floor((cycle.length - 1) / 2)] : null,
    average_won_mrr_cents: won.length ? Math.round(wonUsd / won.length) : null,
    lost_reasons: Object.entries(LOST_REASONS).map(([key, text]) => ({ key, label: text, count: lost.filter(deal => deal.lost_reason === key).length })).filter(row => row.count),
  };

  // Where deals and customers come from (deals created in the last 12 months).
  const recent = all(ctx.db, 'SELECT stage, source, users, price_cents, currency FROM deals WHERE created_at >= ?', yearAgo);
  const sources = Object.entries(SOURCES).map(([key, text]) => {
    const deals = recent.filter(deal => deal.source === key);
    const wonHere = deals.filter(deal => deal.stage === 'won');
    const closedHere = deals.filter(deal => ['won', 'lost'].includes(deal.stage));
    return { key, label: text, deals: deals.length, won: wonHere.length, open: deals.filter(deal => OPEN_STAGES.includes(deal.stage)).length,
      win_rate: closedHere.length ? wonHere.length / closedHere.length : null,
      won_mrr_cents: wonHere.reduce((total, deal) => total + toUsdCents(monthlyCents(deal.users, deal.price_cents), deal.currency), 0) };
  }).filter(row => row.deals);
  const enquiryRows = all(ctx.db, "SELECT kind, origin, status FROM enquiries WHERE received_at >= ? AND status != 'spam'", yearAgo);
  const enquiries = { total: enquiryRows.length, converted: enquiryRows.filter(row => row.status === 'converted').length,
    by_kind: ['demo', 'contact', 'resource'].map(kind => ({ kind, total: enquiryRows.filter(row => row.kind === kind && row.origin !== 'email').length,
      converted: enquiryRows.filter(row => row.kind === kind && row.origin !== 'email' && row.status === 'converted').length }))
      .concat([{ kind: 'email', total: enquiryRows.filter(row => row.origin === 'email').length, converted: enquiryRows.filter(row => row.origin === 'email' && row.status === 'converted').length }])
      .filter(row => row.total) };

  // Money in: invoiced (invoices less credit notes) and received, by month; what is owed, by age.
  const issued = all(ctx.db, "SELECT kind, issue_date, amount_cents, currency FROM invoices WHERE kind IN ('invoice', 'credit_note') AND status IN ('sent', 'paid') AND issue_date >= ?", addDays(day, -400));
  const payments = all(ctx.db, 'SELECT date, amount_cents, currency FROM payments WHERE date >= ?', addDays(day, -400));
  const cash = lastMonths(day, 12).map(month => ({ month,
    invoiced_cents: issued.filter(row => monthOf(row.issue_date) === month).reduce((total, row) => total + (row.kind === 'credit_note' ? -1 : 1) * toUsdCents(row.amount_cents, row.currency), 0),
    received_cents: payments.filter(row => monthOf(row.date) === month).reduce((total, row) => total + toUsdCents(row.amount_cents, row.currency), 0) }));
  const buckets = [['current', 'Not due yet', -Infinity, 0], ['1_30', '1–30 days late', 1, 30], ['31_60', '31–60 days', 31, 60], ['61_90', '61–90 days', 61, 90], ['90', 'Over 90 days', 91, Infinity]];
  const owed = all(ctx.db, "SELECT * FROM invoices WHERE kind = 'invoice' AND status = 'sent'").map(invoice => ({ ...invoice, ...balanceOf(ctx, invoice) })).filter(row => row.balance_cents > 0);
  const aging = buckets.map(([key, text, from, to]) => {
    const rows = owed.filter(row => { const late = row.due_date ? daysBetween(row.due_date, day) : 0; return late >= from && late <= to; });
    return { key, label: text, invoices: rows.length, cents: rows.reduce((total, row) => total + Math.round(row.balance_cents / (CURRENCIES[row.currency] || 1)), 0) };
  });

  return {
    today: day,
    recurring: { mrr_cents: mrr, arr_cents: mrr * 12, customers, average_per_customer_cents: customers ? Math.round(mrr / customers) : null,
      users: live.reduce((total, row) => total + row.users, 0), twelve_months_ago_cents: startOfYear,
      growth: startOfYear ? (mrr - startOfYear) / startOfYear : null,
      net_revenue_retention: cohortThen ? cohortNow / cohortThen : null },
    movement, forecast, by_stage: byStage, probabilities: STAGE_PROBABILITY, undated_open: open.filter(deal => !deal.expected_close).length,
    sales, sources, enquiries, cash, aging,
  };
}

export function movementCsv(ctx) {
  const header = ['month', 'start_usd', 'new_usd', 'expansion_usd', 'contraction_usd', 'churn_usd', 'net_usd', 'end_usd'];
  const usd = cents => (cents / 100).toFixed(2);
  const rows = mrrMovement(ctx, 24).map(row => [row.month, usd(row.start_cents), usd(row.new_cents), usd(row.expansion_cents), usd(row.contraction_cents),
    usd(row.churn_cents), usd(row.net_cents), usd(row.mrr_cents)].join(','));
  return `\ufeff${[header.join(','), ...rows].join('\r\n')}\r\n`;
}
