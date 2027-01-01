// The documents JAKH sends: quotation (order form), proforma, invoice / tax
// invoice, credit note, payment receipt, statement of account and the
// subscription agreement. One renderer for the screen preview, the PDF (the
// sandboxed renderer gets a self-contained page) and email. English or Arabic.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { CURRENCIES, EMIRATES, SCOPE_SECTIONS } from './domain.mjs';
import { html, raw } from './html.mjs';

const FONT_FILES = { inter: '../public/fonts/inter-latin-wght.woff2', arabic: '../public/fonts/noto-sans-arabic-400.woff2' };
let embedded = null;
function fontFaces(mode) {
  if (mode === 'none') return '';
  if (mode === 'url') {
    return "@font-face{font-family:Inter;src:url(/fonts/inter-latin-wght.woff2) format('woff2');font-weight:100 900}"
      + "@font-face{font-family:'Noto Sans Arabic';src:url(/fonts/noto-sans-arabic-400.woff2) format('woff2')}";
  }
  embedded ??= Object.fromEntries(Object.entries(FONT_FILES).map(([key, path]) => [key, readFileSync(fileURLToPath(new URL(path, import.meta.url))).toString('base64')]));
  return `@font-face{font-family:Inter;src:url(data:font/woff2;base64,${embedded.inter}) format('woff2');font-weight:100 900}`
    + `@font-face{font-family:'Noto Sans Arabic';src:url(data:font/woff2;base64,${embedded.arabic}) format('woff2')}`;
}

const CSS = `
*{box-sizing:border-box}html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0;background:#fff;color:#14242f;font:12.5px/1.55 Inter,'Noto Sans Arabic',Arial,sans-serif}
[dir=rtl] body,[dir=rtl]{font-family:'Noto Sans Arabic',Inter,Arial,sans-serif}
.page{max-width:210mm;margin:0 auto;padding:14mm 14mm 10mm}
.head{display:flex;justify-content:space-between;align-items:flex-start;gap:24px;padding-bottom:14px;margin-bottom:16px;border-bottom:3px solid #326c6a}
.brand{display:flex;gap:12px;min-width:0}.mark{display:grid;place-items:center;width:44px;height:44px;border-radius:10px;background:#326c6a;color:#fff;font-weight:750;font-size:23px;flex:none}
.from{display:flex;flex-direction:column;color:#3a4a55;font-size:11.5px}.from strong{font-size:15px;color:#14242f}
.title{text-align:end}.title h1{margin:0 0 6px;font-size:24px;font-weight:700;color:#235653}
.meta{display:grid;grid-template-columns:auto auto;gap:1px 14px;margin:0;font-size:12px}.meta dt{color:#687680;text-align:start}.meta dd{margin:0;font-weight:600;text-align:end;white-space:nowrap}
.label{margin:0 0 3px;font-size:10.5px;font-weight:650;text-transform:uppercase;letter-spacing:.07em;color:#235653}[dir=rtl] .label{text-transform:none;letter-spacing:0;font-size:12px}
.parties{display:flex;justify-content:space-between;gap:24px;margin-bottom:10px}.party{display:flex;flex-direction:column}.party strong{font-size:14px}
.pre{white-space:pre-wrap}.muted{color:#687680}.small{font-size:11px}.nowrap{white-space:nowrap}
.intro{margin:8px 0 2px}
table.lines{width:100%;border-collapse:collapse;margin:12px 0 14px}
.lines th{background:#f2f6f5;color:#3a4a55;font-size:11px;font-weight:650;text-align:start;padding:8px 9px;border-bottom:1px solid #c9dedc}
.lines td{padding:8px 9px;border-bottom:1px solid #e1e7e8;vertical-align:top}
.lines .num{text-align:end;white-space:nowrap;font-variant-numeric:tabular-nums}.suffix{display:block;color:#687680;font-size:10.5px}
.totals{width:min(340px,100%);margin-inline-start:auto;font-variant-numeric:tabular-nums}
.totals div{display:flex;justify-content:space-between;gap:16px;padding:5px 0;border-bottom:1px solid #e1e7e8}
.totals .grand{font-size:14.5px;font-weight:700;border-bottom:2px solid #326c6a;padding:8px 0}.totals .sub{color:#3a4a55;font-size:11.5px}
.box{margin-top:18px;padding:10px 12px;border:1px solid #e1e7e8;border-radius:6px;break-inside:avoid}
.terms{margin-top:20px;font-size:11.5px;color:#3a4a55;break-inside:avoid}
.signs{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:22px;break-inside:avoid}
.sign{border:1px solid #e1e7e8;border-radius:6px;padding:10px 12px;min-height:118px}
.line{display:flex;gap:8px;margin-top:12px}.line span:first-child{color:#687680;min-width:66px}.line span:last-child{flex:1;border-bottom:1px solid #b5c2c5;min-height:18px}
.signed{color:#1d6f46;font-weight:600}.sigimg{display:block;max-height:64px;max-width:100%;margin:6px 0}
.stamp{display:inline-block;margin-top:6px;padding:3px 10px;border:2px solid #1d6f46;color:#1d6f46;border-radius:6px;font-weight:700;transform:rotate(-4deg)}
.note{margin-top:14px;padding:8px 10px;background:#fdf1e3;color:#9a4a06;border-radius:6px;font-size:11.5px}
.foot{margin-top:24px;padding-top:8px;border-top:1px solid #e1e7e8;text-align:center;color:#687680;font-size:10.5px}
.legal h2{font-size:13px;margin:16px 0 4px;color:#235653}.legal p{margin:0 0 5px}
.annex{margin-top:22px;padding-top:12px;border-top:2px solid #326c6a;break-before:auto}.annex h2{font-size:15px;color:#235653;margin:0 0 6px}.annex h3{font-size:12.5px;margin:12px 0 3px;color:#14242f}
@page{size:A4;margin:10mm}@media print{.page{padding:0;max-width:none}}
@media (max-width:600px){.page{padding:16px 12px}.head,.parties{flex-direction:column;gap:12px}.title{text-align:start}.signs{grid-template-columns:1fr}}
`;

const AR_MONTHS = months => (months === 1 ? 'الشهر الأول' : months === 2 ? 'أول شهرين' : months <= 10 ? `أول ${months} أشهر` : `أول ${months} شهراً`);
const AR_EMIRATES = { dubai: 'دبي', abu_dhabi: 'أبوظبي', sharjah: 'الشارقة', ajman: 'عجمان', umm_al_quwain: 'أم القيوين', ras_al_khaimah: 'رأس الخيمة', fujairah: 'الفجيرة' };

export const WORDS = {
  en: {
    locale: 'en-GB', quotation: 'Quotation', proforma: 'Proforma invoice', invoice: 'Invoice', taxInvoice: 'Tax invoice', creditNote: 'Credit note',
    taxCreditNote: 'Tax credit note', receipt: 'Payment receipt', statement: 'Statement of account', number: 'Number', date: 'Date', valid: 'Valid until',
    due: 'Due date', period: 'Service period', to: 'Bill to', preparedFor: 'Prepared for', receivedFrom: 'Received from', trn: 'TRN', item: 'Description',
    qty: 'Qty', unit: 'Unit price', discount: 'Discount', amount: 'Amount', net: 'Net', vatRate: 'VAT', vat: 'VAT amount', total: 'Total',
    perMonth: 'per month', monthly: 'Subscription per month', billed: { quarterly: 'Billed every quarter', annual: 'Billed every year' }, once: 'One-off charges',
    firstTermBefore: months => `First ${months === 1 ? 'month' : `${months} months`}, before tax`, firstTerm: months => `Total for the first ${months === 1 ? 'month' : `${months} months`}`,
    subtotal: 'Subtotal', totalDue: 'Total', paid: 'Paid', balance: 'Balance due', aedTotal: rate => `Total in AED (1 USD = ${rate} AED)`, aedVat: 'VAT in AED',
    terms: 'Terms', payTo: 'Payment by bank transfer', bank: 'Bank', accountName: 'Account name', iban: 'IBAN', swift: 'SWIFT/BIC', reference: 'Reference',
    notTaxInvoice: 'This is not a tax invoice. A tax invoice is issued when the invoice is raised.', zeroRated: 'Zero-rated supply.',
    creditFor: (number, date) => `Credit against invoice ${number} of ${date}`, acceptedFor: name => `Accepted for and on behalf of ${name}`,
    forSupplier: name => `For ${name}`, name: 'Name', role: 'Title', signature: 'Signature', signedDate: 'Date',
    acceptedOnline: (name, title, date) => `Accepted electronically by ${name}${title ? `, ${title}` : ''} on ${date}.`, fingerprint: 'Document fingerprint',
    amountReceived: 'Amount received', method: 'Method', allocated: 'Applied to', unallocated: 'Held on account', methods: { bank_transfer: 'Bank transfer', cheque: 'Cheque', cash: 'Cash', card: 'Card', other: 'Other' },
    thanks: 'Thank you for your payment.', opening: 'Opening balance', closing: 'Balance', debit: 'Charges', credit: 'Payments and credits', type: 'Document',
    types: { invoice: 'Invoice', credit_note: 'Credit note', payment: 'Payment' }, agreementVersion: version => `Version ${version}`, draft: 'Draft for review', draftNumber: 'Draft',
    orderUnder: version => `Subject to the JAKH Subscription Agreement, version ${version}.`,
  },
  ar: {
    locale: 'ar-AE', quotation: 'عرض سعر', proforma: 'فاتورة مبدئية', invoice: 'فاتورة', taxInvoice: 'فاتورة ضريبية', creditNote: 'إشعار دائن',
    taxCreditNote: 'إشعار دائن ضريبي', receipt: 'إيصال دفع', statement: 'كشف حساب', number: 'الرقم', date: 'التاريخ', valid: 'صالح حتى',
    due: 'تاريخ الاستحقاق', period: 'فترة الخدمة', to: 'إلى', preparedFor: 'مقدَّم إلى', receivedFrom: 'استُلم من', trn: 'رقم التسجيل الضريبي', item: 'البند',
    qty: 'الكمية', unit: 'سعر الوحدة', discount: 'الخصم', amount: 'المبلغ', net: 'الصافي', vatRate: 'الضريبة', vat: 'مبلغ الضريبة', total: 'الإجمالي',
    perMonth: 'شهرياً', monthly: 'الاشتراك الشهري', billed: { quarterly: 'الفوترة كل ثلاثة أشهر', annual: 'الفوترة سنوياً' }, once: 'رسوم لمرة واحدة',
    firstTermBefore: months => `${AR_MONTHS(months)} قبل الضريبة`, firstTerm: months => `الإجمالي عن ${AR_MONTHS(months)}`,
    subtotal: 'المجموع قبل الضريبة', totalDue: 'الإجمالي', paid: 'المدفوع', balance: 'الرصيد المستحق', aedTotal: rate => `الإجمالي بالدرهم (1 دولار = ${rate} درهم)`, aedVat: 'الضريبة بالدرهم',
    terms: 'الشروط', payTo: 'الدفع بالتحويل المصرفي', bank: 'البنك', accountName: 'اسم الحساب', iban: 'رقم الآيبان', swift: 'رمز السويفت', reference: 'المرجع',
    notTaxInvoice: 'هذه ليست فاتورة ضريبية، وتصدر الفاتورة الضريبية عند إصدار الفاتورة.', zeroRated: 'توريد خاضع لنسبة الصفر.',
    creditFor: (number, date) => `إشعار دائن عن الفاتورة ${number} بتاريخ ${date}`, acceptedFor: name => `قُبل باسم ونيابةً عن ${name}`,
    forSupplier: name => `عن ${name}`, name: 'الاسم', role: 'المسمى الوظيفي', signature: 'التوقيع', signedDate: 'التاريخ',
    acceptedOnline: (name, title, date) => `قُبل إلكترونياً من ${name}${title ? `، ${title}` : ''} بتاريخ ${date}.`, fingerprint: 'بصمة المستند',
    amountReceived: 'المبلغ المستلم', method: 'طريقة الدفع', allocated: 'سُدِّد عن', unallocated: 'رصيد دائن للعميل', methods: { bank_transfer: 'تحويل مصرفي', cheque: 'شيك', cash: 'نقداً', card: 'بطاقة', other: 'أخرى' },
    thanks: 'شكراً لكم على الدفع.', opening: 'الرصيد الافتتاحي', closing: 'الرصيد', debit: 'المستحقات', credit: 'المدفوعات والإشعارات الدائنة', type: 'المستند',
    types: { invoice: 'فاتورة', credit_note: 'إشعار دائن', payment: 'دفعة' }, agreementVersion: version => `الإصدار ${version}`, draft: 'مسودة للمراجعة', draftNumber: 'مسودة',
    orderUnder: version => `يخضع لاتفاقية اشتراك JAKH، الإصدار ${version}.`,
  },
};

const moneyFormats = new Map();
export function money(cents, currency) {
  const key = currency;
  if (!moneyFormats.has(key)) moneyFormats.set(key, new Intl.NumberFormat('en-US', { style: 'currency', currency, currencyDisplay: 'code', minimumFractionDigits: 2 }));
  return moneyFormats.get(key).format((cents || 0) / 100);
}
const amount = (cents, currency) => html`<span dir="ltr" class="nowrap">${money(cents, currency)}</span>`;
const percent = bp => `${(bp / 100).toFixed(2).replace(/\.?0+$/, '')}%`;
export function docDate(date, words) {
  return date ? new Intl.DateTimeFormat(words.locale, { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC', numberingSystem: 'latn' })
    .format(new Date(`${String(date).slice(0, 10)}T00:00:00Z`)) : '';
}

function page({ language, title, body, fonts = 'url' }) {
  return `<!doctype html><html lang="${language}" dir="${language === 'ar' ? 'rtl' : 'ltr'}"><head><meta charset="utf-8">`
    + `<meta name="viewport" content="width=device-width, initial-scale=1"><title>${String(html`${title}`)}</title>`
    + `<style>${fontFaces(fonts)}${CSS}</style></head><body><div class="page">${body}</div></body></html>`;
}

function letterhead(head, words, title, meta) {
  const contact = [head.business_email, head.business_phone, head.business_website].filter(Boolean);
  return html`<header class="head">
    <div class="brand"><span class="mark">J</span><div class="from"><strong>${head.legal_name}</strong>
      ${head.business_address ? html`<span class="pre">${head.business_address}</span>` : ''}
      ${contact.length ? html`<span dir="ltr">${contact.join('  ·  ')}</span>` : ''}
      ${head.tax_number ? html`<span>${words.trn}: <span dir="ltr">${head.tax_number}</span></span>` : ''}</div></div>
    <div class="title"><h1>${title}</h1><dl class="meta">${meta.filter(([, value]) => value).map(([term, value]) => html`<dt>${term}</dt><dd>${value}</dd>`)}</dl></div>
  </header>`;
}

function party(labelText, company, contact, words, language) {
  const emirate = company.emirate && company.emirate !== 'outside' ? (language === 'ar' ? AR_EMIRATES[company.emirate] : EMIRATES[company.emirate]) : '';
  return html`<section class="party"><p class="label">${labelText}</p><strong><bdi>${company.name}</bdi></strong>
    ${contact ? html`<span><bdi>${contact.name}</bdi>${contact.title ? html`${language === 'ar' ? '، ' : ', '}<bdi>${contact.title}</bdi>` : ''}</span>` : ''}
    ${company.address ? html`<span class="pre"><bdi>${company.address}</bdi></span>` : emirate ? html`<span>${emirate}</span>` : ''}
    ${company.trn ? html`<span>${words.trn}: <span dir="ltr">${company.trn}</span></span>` : ''}</section>`;
}

function bankBox(head, words, reference) {
  if (!head.bank_iban) return '';   // a bank name alone is not enough to pay
  const rows = [[words.bank, head.bank_name], [words.accountName, head.bank_account_name], [words.iban, head.bank_iban], [words.swift, head.bank_swift], [words.reference, reference]];
  return html`<section class="box"><p class="label">${words.payTo}</p><dl class="meta">${rows.filter(([, value]) => value)
    .map(([term, value]) => html`<dt>${term}</dt><dd dir="ltr">${value}</dd>`)}</dl></section>`;
}

const footer = head => html`<footer class="foot">${head.legal_name}${head.business_website ? html` · <span dir="ltr">${head.business_website}</span>` : ''}</footer>`;

// ---- Quotation (order form) ------------------------------------------------------

export function quoteDocument(d, { fonts = 'url' } = {}) {
  const { quote, totals, head, company, contact } = d;
  const words = WORDS[quote.language] || WORDS.en;
  const discounts = totals.lines.some(line => line.discount_bp);
  const rows = [
    totals.monthly_cents ? [words.monthly, totals.monthly_cents] : null,
    totals.monthly_cents && words.billed[quote.billing_cycle] ? [words.billed[quote.billing_cycle], totals.per_period_cents] : null,
    totals.once_cents ? [words.once, totals.once_cents] : null,
    quote.tax_bp ? [words.firstTermBefore(quote.term_months), totals.subtotal_cents] : null,
    quote.tax_bp ? [`${quote.language === 'ar' ? 'ضريبة القيمة المضافة' : quote.tax_label || 'VAT'} ${percent(quote.tax_bp)}`, totals.tax_cents] : null,
  ].filter(Boolean);
  const accepted = quote.accepted_name && quote.status === 'accepted';
  const body = html`
    ${letterhead(head, words, words.quotation, [[words.number, html`<span dir="ltr">${quote.number}</span>`], [words.date, docDate(quote.issue_date, words)], [words.valid, docDate(quote.valid_until, words)]])}
    <div class="parties">${party(words.preparedFor, company, contact, words, quote.language)}</div>
    ${quote.intro ? html`<p class="intro pre">${quote.intro}</p>` : ''}
    <table class="lines"><thead><tr><th>${words.item}</th><th class="num">${words.qty}</th><th class="num">${words.unit}</th>${discounts ? html`<th class="num">${words.discount}</th>` : ''}<th class="num">${words.amount}</th></tr></thead>
      <tbody>${totals.lines.map(line => html`<tr><td><bdi>${line.description}</bdi></td><td class="num">${line.quantity}</td>
        <td class="num">${amount(line.unit_cents, quote.currency)}${line.frequency === 'monthly' ? html`<span class="suffix">${words.perMonth}</span>` : ''}</td>
        ${discounts ? html`<td class="num">${line.discount_bp ? percent(line.discount_bp) : '—'}</td>` : ''}
        <td class="num">${amount(line.amount_cents, quote.currency)}${line.frequency === 'monthly' ? html`<span class="suffix">${words.perMonth}</span>` : ''}</td></tr>`)}</tbody></table>
    <section class="totals">${rows.map(([text, cents]) => html`<div><span>${text}</span>${amount(cents, quote.currency)}</div>`)}
      <div class="grand"><span>${words.firstTerm(quote.term_months)}</span>${amount(totals.total_cents, quote.currency)}</div></section>
    ${quote.terms ? html`<section class="terms"><p class="label">${words.terms}</p><div class="pre">${d.terms}</div></section>` : ''}
    ${d.scope ? html`<section class="annex"><h2>${quote.language === 'ar' ? 'الملحق أ: نطاق التنفيذ' : 'Annex A: Implementation scope'}</h2>
      ${SCOPE_SECTIONS.filter(section => d.scope[section.key]).map(section => html`<h3>${section[quote.language] || section.en}</h3><div class="pre">${d.scope[section.key]}</div>`)}</section>` : ''}
    <section class="signs">
      <div class="sign"><p class="label">${words.acceptedFor(company.name)}</p>
        ${accepted ? html`${quote.accepted_signature ? html`<img class="sigimg" src="${quote.accepted_signature}" alt="">` : ''}<p class="signed">${words.acceptedOnline(quote.accepted_name, quote.accepted_title, docDate(quote.decided_at, words))}</p>
          <p class="small muted">${words.fingerprint}: <span dir="ltr">${String(quote.accepted_sha256 || '').slice(0, 16)}</span></p>`
          : html`<div class="line"><span>${words.name}</span><span></span></div><div class="line"><span>${words.role}</span><span></span></div>
            <div class="line"><span>${words.signature}</span><span></span></div><div class="line"><span>${words.signedDate}</span><span></span></div>`}</div>
      <div class="sign"><p class="label">${words.forSupplier(head.legal_name)}</p>
        ${quote.sent_by ? html`<p>${quote.sent_by}</p>` : ''}
        <div class="line"><span>${words.signature}</span><span></span></div><div class="line"><span>${words.signedDate}</span><span></span></div></div>
    </section>
    ${footer(head)}`;
  return page({ language: quote.language, title: `${words.quotation} ${quote.number}`, body, fonts });
}

// ---- Proforma, invoice, credit note ------------------------------------------------

export function invoiceTitle(invoice, words, taxRegistered) {
  if (invoice.kind === 'proforma') return words.proforma;
  if (invoice.kind === 'credit_note') return taxRegistered ? words.taxCreditNote : words.creditNote;
  return taxRegistered ? words.taxInvoice : words.invoice;
}

export function invoiceDocument(d, { fonts = 'url' } = {}) {
  const { invoice, totals, head, company, contact } = d;
  const words = WORDS[invoice.language] || WORDS.en;
  const taxRegistered = Boolean(head.tax_number);
  const vat = taxRegistered && invoice.kind !== 'proforma' ? true : totals.tax_cents > 0;
  const discounts = totals.lines.some(line => line.discount_bp);
  const title = invoiceTitle(invoice, words, taxRegistered);
  const aedRate = CURRENCIES.AED;
  const showAed = vat && invoice.currency !== 'AED' && taxRegistered;
  const period = invoice.period_start && invoice.period_end ? `${docDate(invoice.period_start, words)} – ${docDate(invoice.period_end, words)}` : '';
  const number = invoice.status === 'draft' ? words.draftNumber : invoice.number;
  const body = html`
    ${letterhead(head, words, title, [[words.number, html`<span dir="ltr">${number}</span>`], [words.date, docDate(invoice.issue_date, words)],
      [invoice.kind === 'credit_note' ? '' : words.due, invoice.kind === 'credit_note' ? '' : docDate(invoice.due_date, words)], [words.period, period]])}
    <div class="parties">${party(words.to, company, contact, words, invoice.language)}</div>
    ${invoice.kind === 'credit_note' && d.source ? html`<p class="intro">${words.creditFor(d.source.number, docDate(d.source.issue_date, words))}</p>` : ''}
    <table class="lines"><thead><tr><th>${words.item}</th><th class="num">${words.qty}</th><th class="num">${words.unit}</th>${discounts ? html`<th class="num">${words.discount}</th>` : ''}
      ${vat ? html`<th class="num">${words.net}</th><th class="num">${words.vatRate}</th><th class="num">${words.vat}</th>` : ''}<th class="num">${vat ? words.total : words.amount}</th></tr></thead>
      <tbody>${totals.lines.map(line => html`<tr><td><bdi>${line.description}</bdi></td><td class="num">${line.quantity}</td><td class="num">${amount(line.unit_cents, invoice.currency)}</td>
        ${discounts ? html`<td class="num">${line.discount_bp ? percent(line.discount_bp) : '—'}</td>` : ''}
        ${vat ? html`<td class="num">${amount(line.net_cents, invoice.currency)}</td><td class="num">${percent(line.tax_bp)}</td><td class="num">${amount(line.tax_cents, invoice.currency)}</td>` : ''}
        <td class="num">${amount(line.total_cents, invoice.currency)}</td></tr>`)}</tbody></table>
    <section class="totals">
      ${vat ? html`<div><span>${words.subtotal}</span>${amount(totals.net_cents, invoice.currency)}</div>
        ${totals.rates.map(rate => html`<div><span>${invoice.language === 'ar' ? 'ضريبة القيمة المضافة' : 'VAT'} ${percent(rate.tax_bp)}</span>${amount(rate.tax_cents, invoice.currency)}</div>`)}` : ''}
      <div class="grand"><span>${words.totalDue}</span>${amount(totals.total_cents, invoice.currency)}</div>
      ${showAed ? html`<div class="sub"><span>${words.aedTotal(aedRate)}</span>${amount(Math.round(totals.total_cents * aedRate), 'AED')}</div>
        <div class="sub"><span>${words.aedVat}</span>${amount(Math.round(totals.tax_cents * aedRate), 'AED')}</div>` : ''}
      ${invoice.kind === 'invoice' && d.paid_cents ? html`<div><span>${words.paid}</span>${amount(d.paid_cents, invoice.currency)}</div>
        <div class="grand"><span>${words.balance}</span>${amount(d.balance_cents, invoice.currency)}</div>` : ''}
    </section>
    ${taxRegistered && company.vat_treatment === 'zero_rated' && invoice.kind !== 'proforma' ? html`<p class="note">${words.zeroRated}</p>` : ''}
    ${invoice.kind === 'proforma' ? html`<p class="note">${words.notTaxInvoice}</p>` : ''}
    ${invoice.kind !== 'credit_note' ? bankBox(head, words, invoice.status === 'draft' ? '' : invoice.number) : ''}
    ${invoice.notes_public ? html`<section class="terms pre">${invoice.notes_public}</section>` : ''}
    ${footer(head)}`;
  return page({ language: invoice.language, title: `${title} ${number}`, body, fonts });
}

// ---- Payment receipt -------------------------------------------------------------------

export function receiptDocument(d, { fonts = 'url' } = {}) {
  const { payment, head, company, allocations } = d;
  const words = WORDS[payment.language] || WORDS.en;
  const applied = allocations.reduce((total, row) => total + row.amount_cents, 0);
  const body = html`
    ${letterhead(head, words, words.receipt, [[words.number, html`<span dir="ltr">${payment.number}</span>`], [words.date, docDate(payment.date, words)]])}
    <div class="parties">${party(words.receivedFrom, company, null, words, payment.language)}</div>
    <section class="totals"><div class="grand"><span>${words.amountReceived}</span>${amount(payment.amount_cents, payment.currency)}</div>
      <div><span>${words.method}</span><span>${words.methods[payment.method] || payment.method}</span></div>
      ${payment.reference ? html`<div><span>${words.reference}</span><span dir="ltr">${payment.reference}</span></div>` : ''}</section>
    ${allocations.length ? html`<table class="lines"><thead><tr><th>${words.allocated}</th><th class="num">${words.date}</th><th class="num">${words.total}</th><th class="num">${words.amount}</th><th class="num">${words.balance}</th></tr></thead>
      <tbody>${allocations.map(row => html`<tr><td dir="ltr">${row.number}</td><td class="num">${docDate(row.issue_date, words)}</td><td class="num">${amount(row.invoice_total_cents, payment.currency)}</td>
        <td class="num">${amount(row.amount_cents, payment.currency)}</td><td class="num">${amount(row.balance_cents, payment.currency)}</td></tr>`)}</tbody></table>` : ''}
    ${payment.amount_cents > applied ? html`<p class="intro">${words.unallocated}: ${amount(payment.amount_cents - applied, payment.currency)}</p>` : ''}
    <p class="intro">${words.thanks}</p>
    ${footer(head)}`;
  return page({ language: payment.language, title: `${words.receipt} ${payment.number}`, body, fonts });
}

// ---- Statement of account -------------------------------------------------------------

export function statementDocument(d, { fonts = 'url' } = {}) {
  const { head, company, language, today } = d;
  const words = WORDS[language] || WORDS.en;
  const body = html`
    ${letterhead(head, words, words.statement, [[words.date, docDate(today, words)]])}
    <div class="parties">${party(words.to, company, null, words, language)}</div>
    ${d.sections.map(({ currency, rows }) => html`${d.sections.length > 1 ? html`<p class="label">${currency}</p>` : ''}<table class="lines"><thead><tr><th>${words.date}</th><th>${words.type}</th><th>${words.number}</th><th class="num">${words.debit}</th><th class="num">${words.credit}</th><th class="num">${words.closing}</th></tr></thead>
      <tbody>${rows.map(row => html`<tr><td class="nowrap">${docDate(row.date, words)}</td><td>${words.types[row.type]}</td><td dir="ltr">${row.number}</td>
        <td class="num">${row.debit_cents ? amount(row.debit_cents, currency) : ''}</td><td class="num">${row.credit_cents ? amount(row.credit_cents, currency) : ''}</td>
        <td class="num">${amount(row.balance_cents, currency)}</td></tr>`)}</tbody></table>
    <section class="totals"><div class="grand"><span>${words.balance}</span>${amount(rows.length ? rows[rows.length - 1].balance_cents : 0, currency)}</div></section>`)}
    ${bankBox(head, words, '')}
    ${footer(head)}`;
  return page({ language, title: `${words.statement} · ${company.name}`, body, fonts });
}

// ---- Subscription agreement ------------------------------------------------------------

export function agreementDocument(d, { fonts = 'url' } = {}) {
  const words = WORDS.en;
  const sections = d.body.split(/\n\s*\n/);
  const body = html`
    ${letterhead(d.head, words, d.title, [[words.agreementVersion(d.version), d.status === 'published' ? docDate(d.published_at, words) : words.draft]])}
    <article class="legal">${sections.map(section => {
      const [first, ...rest] = section.split('\n');
      return /^\d+\.\s/.test(first) && rest.length ? html`<h2>${first}</h2>${rest.map(line => html`<p>${line}</p>`)}` : html`${section.split('\n').map(line => html`<p>${line}</p>`)}`;
    })}</article>
    ${footer(d.head)}`;
  return page({ language: 'en', title: `${d.title} ${words.agreementVersion(d.version)}`, body, fonts });
}

export { raw };
