// Card payments through Stripe Checkout: off until both keys are set. The
// customer pays an invoice's balance on Stripe's own page; Stripe's signed
// webhook records the payment against that invoice (once per payment).
import { createHmac, timingSafeEqual } from 'node:crypto';
import { get, insert, run } from './db.mjs';
import { iso, today } from './common.mjs';
import * as billing from './billing.mjs';
import { HttpError } from './validate.mjs';

const TOLERANCE_SECONDS = 300;

export function createStripe(env, { fetchImpl = fetch } = {}) {
  const key = env.STRIPE_SECRET_KEY || '';
  const secret = env.STRIPE_WEBHOOK_SECRET || '';
  if (!/^(sk|rk)_(live|test)_[A-Za-z0-9]{16,}$/.test(key) || !/^whsec_[A-Za-z0-9+/=]{16,}$/.test(secret)) return null;
  return {
    mode: key.includes('_test_') ? 'test' : 'live',

    /** A Checkout page for what is still owed on the invoice; returns its URL. */
    async checkout({ invoice, balanceCents, email, successUrl, cancelUrl }) {
      const form = new URLSearchParams({
        mode: 'payment', success_url: successUrl, cancel_url: cancelUrl, client_reference_id: String(invoice.id),
        'line_items[0][quantity]': '1', 'line_items[0][price_data][currency]': invoice.currency.toLowerCase(),
        'line_items[0][price_data][unit_amount]': String(balanceCents), 'line_items[0][price_data][product_data][name]': `Invoice ${invoice.number}`,
        'metadata[invoice_id]': String(invoice.id), 'payment_intent_data[metadata][invoice_id]': String(invoice.id),
        'payment_intent_data[description]': `Invoice ${invoice.number}`, ...(email ? { customer_email: email } : {}),
      });
      let response;
      try {
        response = await fetchImpl('https://api.stripe.com/v1/checkout/sessions', { method: 'POST', body: form, signal: AbortSignal.timeout(20_000),
          headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/x-www-form-urlencoded' } });
      } catch {
        throw new HttpError(502, 'Card payment is not available right now. Please try again later or pay by bank transfer.');
      }
      const data = await response.json().catch(() => ({}));
      if (!response.ok || typeof data.url !== 'string' || !data.url.startsWith('https://')) {
        console.warn(JSON.stringify({ event: 'crm_stripe_checkout_failure', status: response.status }));
        throw new HttpError(502, 'Card payment is not available right now. Please try again later or pay by bank transfer.');
      }
      return data.url;
    },

    /** The event, if the Stripe-Signature header is valid for this exact body and recent; otherwise null. */
    verify(rawBody, header, nowMs) {
      const parts = String(header || '').split(',').map(part => part.trim().split('='));
      const stamp = Number(parts.find(([name]) => name === 't')?.[1]);
      const signatures = parts.filter(([name]) => name === 'v1').map(([, value]) => value);
      if (!Number.isInteger(stamp) || !signatures.length || Math.abs(nowMs / 1000 - stamp) > TOLERANCE_SECONDS) return null;
      const expected = createHmac('sha256', secret).update(`${stamp}.`).update(rawBody).digest();
      const ok = signatures.some(value => /^[0-9a-f]{64}$/.test(value) && timingSafeEqual(Buffer.from(value, 'hex'), expected));
      if (!ok) return null;
      try { return JSON.parse(rawBody.toString('utf8')); } catch { return null; }
    },
  };
}

/** Records a paid Checkout session as a card payment on its invoice. Returns what happened. */
export function handleEvent(ctx, event) {
  if (!event?.id || typeof event.type !== 'string') return 'ignored';
  if (get(ctx.db, 'SELECT id FROM stripe_events WHERE id = ?', event.id)) return 'already_here';
  const done = outcome => { insert(ctx.db, 'stripe_events', { id: String(event.id).slice(0, 100), type: event.type.slice(0, 100), outcome, received_at: iso(ctx) }); return outcome; };
  if (!['checkout.session.completed', 'checkout.session.async_payment_succeeded'].includes(event.type)) return done('ignored');
  const session = event.data?.object || {};
  if (session.payment_status !== 'paid') return done('not_paid_yet');
  const invoice = get(ctx.db, "SELECT * FROM invoices WHERE id = ? AND kind = 'invoice'", Number(session.metadata?.invoice_id));
  const currency = String(session.currency || '').toUpperCase();
  const amount = Number(session.amount_total);
  if (!invoice || currency !== invoice.currency || !Number.isInteger(amount) || amount <= 0) return done('unmatched');
  const external = String(session.payment_intent || session.id).slice(0, 100);
  if (get(ctx.db, 'SELECT id FROM payments WHERE external_id = ?', external)) return done('already_recorded');
  const balance = billing.getInvoice(ctx, invoice.id).balance_cents;
  const { id } = billing.recordPayment(ctx, { company_id: invoice.company_id, date: today(ctx), amount_cents: amount, currency, method: 'card',
    reference: `Stripe ${external}`.slice(0, 120), language: invoice.language, allocations: balance > 0 ? [{ invoice_id: invoice.id, amount_cents: Math.min(amount, balance) }] : [] });
  run(ctx.db, 'UPDATE payments SET external_id = ? WHERE id = ?', external, id);
  done('recorded');
  return { recorded: id, invoice: invoice.number, amount, currency };
}
