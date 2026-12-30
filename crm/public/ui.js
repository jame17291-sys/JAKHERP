// Small helpers: escaped HTML templates, UAE-time formatting, the API client,
// toasts and form dialogs. Every interpolated value is escaped unless raw().

class Raw {
  constructor(value) { this.value = value; }
  toString() { return this.value; }
}
export const raw = value => new Raw(value);
const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = value => String(value ?? '').replace(/[&<>"']/g, character => ESCAPES[character]);
function flatten(value) {
  if (value instanceof Raw) return value.value;
  if (Array.isArray(value)) return value.map(flatten).join('');
  if (value === null || value === undefined || value === false) return '';
  return esc(value);
}
export function html(strings, ...values) {
  let out = strings[0];
  values.forEach((value, index) => { out += flatten(value) + strings[index + 1]; });
  return new Raw(out);
}

// ---- Time: everything is shown in UAE time (UTC+4, no daylight saving) -------
const OFFSET = 4 * 60 * 60 * 1000;
const DAY = 24 * 60 * 60 * 1000;
export const todayUae = () => new Date(Date.now() + OFFSET).toISOString().slice(0, 10);
export function addDays(date, days) {
  const value = new Date(`${date}T00:00:00Z`);
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}
/** days ahead, moved off the UAE weekend (Saturday, Sunday) to Monday. */
export function workday(days) {
  let date = addDays(todayUae(), days);
  while ([0, 6].includes(new Date(`${date}T00:00:00Z`).getUTCDay())) date = addDays(date, 1);
  return date;
}
const dateFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const shortDateFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
const dateTimeFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Dubai' });
const longDateFormat = new Intl.DateTimeFormat('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Dubai' });
export function fmtDate(date, { short = false } = {}) {
  if (!date) return '';
  const value = new Date(`${date.slice(0, 10)}T00:00:00Z`);
  return (short && date.slice(0, 4) === todayUae().slice(0, 4) ? shortDateFormat : dateFormat).format(value);
}
export const fmtDateTime = iso => (iso ? dateTimeFormat.format(new Date(iso)) : '');
export const fmtLongToday = () => longDateFormat.format(new Date());
export const isoToUaeInput = iso => (iso ? new Date(Date.parse(iso) + OFFSET).toISOString().slice(0, 16) : '');
export const uaeInputToIso = value => (value ? new Date(Date.parse(`${value}:00+04:00`)).toISOString() : null);
export function ago(iso) {
  const minutes = Math.round((Date.now() - Date.parse(iso)) / 60000);
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  return days < 45 ? `${days} d ago` : fmtDate(new Date(Date.parse(iso) + OFFSET).toISOString());
}
export function duration(ms) {
  const hours = Math.round(Math.abs(ms) / 3600000);
  return hours < 1 ? 'under 1 h' : hours < 48 ? `${hours} h` : `${Math.round(hours / 24)} d`;
}
/** 'overdue' | 'today' | 'soon' (within a week) | '' */
export function dayState(date) {
  if (!date) return '';
  const today = todayUae();
  if (date < today) return 'overdue';
  if (date === today) return 'today';
  return date <= addDays(today, 7) ? 'soon' : '';
}
export function dayChip(date, { empty = '' } = {}) {
  if (!date) return empty ? html`<span class="chip chip-muted">${empty}</span>` : '';
  const state = dayState(date);
  const label = state === 'today' ? 'Today' : date === addDays(todayUae(), 1) ? 'Tomorrow' : fmtDate(date, { short: true });
  return html`<span class="chip ${state ? `chip-${state}` : ''}">${state === 'overdue' ? `Overdue · ${label}` : label}</span>`;
}
export function replyChip(enquiry) {
  if (enquiry.status !== 'new') return '';
  const left = Date.parse(enquiry.reply_due_at) - Date.now();
  return left < 0 ? html`<span class="chip chip-overdue">Reply overdue ${duration(left)}</span>`
    : html`<span class="chip ${left < 6 * 3600000 ? 'chip-today' : 'chip-soon'}">Reply within ${duration(left)}</span>`;
}

// ---- Money: integer cents in, readable amounts out ---------------------------
const moneyFormats = new Map();
export function money(cents, currency = 'USD', { exact = false, code = false } = {}) {
  if (cents === null || cents === undefined) return '';
  const fraction = exact || cents % 100 ? 2 : 0;
  const key = `${currency}:${fraction}:${code}`;
  if (!moneyFormats.has(key)) moneyFormats.set(key, new Intl.NumberFormat('en-US', { style: 'currency', currency, currencyDisplay: code ? 'code' : 'symbol', minimumFractionDigits: fraction, maximumFractionDigits: fraction }));
  return moneyFormats.get(key).format(cents / 100);
}
export const centsToInput = cents => (cents === null || cents === undefined ? '' : (cents / 100).toFixed(2).replace(/\.00$/, ''));
export function inputToCents(value) {
  const clean = String(value ?? '').replace(/[,\s]/g, '');
  if (!clean) return null;
  if (!/^\d+(\.\d{1,2})?$/.test(clean)) return NaN;
  return Math.round(Number(clean) * 100);
}
export const plural = (count, one, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

// ---- API ------------------------------------------------------------------------
export const session = { csrf: '' };
export class ApiError extends Error {
  constructor(status, message, field, data = {}) {
    super(message);
    this.status = status;
    this.field = field;
    this.data = data;
  }
}
export async function api(method, path, body) {
  const options = { method, headers: { Accept: 'application/json' }, credentials: 'same-origin' };
  if (method !== 'GET') {
    options.headers['X-CSRF-Token'] = session.csrf;
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body ?? {});
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new ApiError(0, 'JAKH CRM cannot be reached. Check your connection and try again.');
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new ApiError(response.status, data.message || 'Something went wrong.', data.field, data);
    if (response.status === 401 && path !== '/api/login') window.dispatchEvent(new CustomEvent('crm:signed-out'));
    throw error;
  }
  return data;
}

// ---- Toasts ---------------------------------------------------------------------
export function toast(message, kind = 'ok') {
  const host = document.getElementById('toasts');
  const item = document.createElement('div');
  item.className = `toast toast-${kind}`;
  item.textContent = message;
  host.append(item);
  setTimeout(() => item.classList.add('toast-out'), kind === 'error' ? 6000 : 3200);
  setTimeout(() => item.remove(), kind === 'error' ? 6600 : 3800);
}

// ---- Forms in dialogs ------------------------------------------------------------
// field: { name, label, type, options, required, help, placeholder, rows, wide, min, max, step, section }
// types: text email tel url textarea select date datetime number money checkbox file (accept)
function options(list) {
  return Array.isArray(list) ? list : Object.entries(list || {});
}
function fieldValue(field, value) {
  if (field.type === 'money') return centsToInput(value);
  if (field.type === 'datetime') return isoToUaeInput(value);
  return value ?? '';
}
function renderField(field, values) {
  const id = `f-${field.name}`;
  const value = fieldValue(field, values[field.name]);
  const common = html`id="${id}" name="${field.name}" ${field.required ? raw('required') : ''} ${field.placeholder ? html`placeholder="${field.placeholder}"` : ''}`;
  let control;
  if (field.type === 'textarea') control = html`<textarea ${common} rows="${field.rows || 4}" ${field.max ? html`maxlength="${field.max}"` : ''} dir="auto">${value}</textarea>`;
  else if (field.type === 'select') {
    control = html`<select ${common}>${field.required && !field.blank ? '' : html`<option value="">${field.blank || '—'}</option>`}${options(field.options).map(([key, label]) => html`<option value="${key}" ${String(key) === String(value) ? raw('selected') : ''}>${label}</option>`)}</select>`;
  } else if (field.type === 'checkbox') {
    return html`<label class="check ${field.wide ? 'wide' : ''}"><input type="checkbox" id="${id}" name="${field.name}" ${value ? raw('checked') : ''}> <span>${field.label}</span></label>`;
  } else if (field.type === 'file') {
    control = html`<input type="file" ${common} accept="${field.accept}">`;
  } else {
    const type = { money: 'text', datetime: 'datetime-local', number: 'number' }[field.type] || field.type || 'text';
    const extra = field.type === 'money' ? raw('inputmode="decimal" autocomplete="off"') : field.type === 'number' ? html`inputmode="numeric" min="${field.min ?? ''}" max="${field.max ?? ''}" step="${field.step || 1}"` : '';
    control = html`<input type="${type}" ${common} value="${value}" ${extra} ${field.max && !['number'].includes(field.type) ? html`maxlength="${field.max}"` : ''} ${['text', 'textarea'].includes(type) ? raw('dir="auto"') : ''} ${field.autocomplete ? html`autocomplete="${field.autocomplete}"` : ''}>`;
  }
  return html`<div class="field ${field.wide || field.type === 'textarea' ? 'wide' : ''}" data-field="${field.name}">
    <label for="${id}">${field.label}${field.required ? html`<span class="req" aria-hidden="true"> *</span>` : ''}</label>
    ${control}
    ${field.help ? html`<p class="help">${field.help}</p>` : ''}
    <p class="error" id="${id}-error" hidden></p>
  </div>`;
}
function readField(form, field) {
  const element = form.elements[field.name];
  if (!element) return undefined;
  if (field.type === 'checkbox') return element.checked;
  if (field.type === 'file') return element.files[0] || null;
  const value = element.value.trim();
  if (field.type === 'money') return value === '' ? null : inputToCents(value);
  if (field.type === 'number') return value === '' ? null : Number(value);
  if (field.type === 'datetime') return uaeInputToIso(value);
  if (field.type === 'select' && field.numeric) return value === '' ? null : Number(value);
  return value === '' ? null : value;
}

export function openForm({ title, intro, fields, values = {}, submitLabel = 'Save', danger = false, onSubmit, onChange }) {
  const dialog = document.createElement('dialog');
  dialog.className = 'modal';
  let section = null;
  const body = fields.map(field => {
    const header = field.section && field.section !== section ? html`<h3 class="form-section wide">${(section = field.section)}</h3>` : '';
    return html`${header}${renderField(field, values)}`;
  });
  dialog.innerHTML = String(html`<form method="dialog" novalidate>
    <header class="modal-head"><h2>${title}</h2><button type="button" class="icon-button" data-close aria-label="Close">${raw(icon('x'))}</button></header>
    ${intro ? html`<p class="modal-intro">${intro}</p>` : ''}
    <div class="form-grid">${body}</div>
    <p class="form-error" role="alert" hidden></p>
    <footer class="modal-foot"><button type="button" class="button" data-close>Cancel</button><button type="submit" class="button ${danger ? 'button-danger' : 'button-primary'}">${submitLabel}</button></footer>
  </form>`);
  document.body.append(dialog);
  const form = dialog.querySelector('form');
  const close = () => { dialog.close(); dialog.remove(); };
  dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });
  dialog.querySelectorAll('[data-close]').forEach(button => button.addEventListener('click', close));
  const collect = () => Object.fromEntries(fields.map(field => [field.name, readField(form, field)]).filter(([, value]) => value !== undefined));
  if (onChange) form.addEventListener('change', event => onChange(event.target.name, collect(), form));
  form.addEventListener('submit', async event => {
    event.preventDefault();
    form.querySelectorAll('.error').forEach(item => { item.hidden = true; });
    form.querySelectorAll('[aria-invalid]').forEach(item => item.removeAttribute('aria-invalid'));
    const formError = form.querySelector('.form-error');
    formError.hidden = true;
    const data = collect();
    for (const field of fields) {
      const element = form.elements[field.name];
      if (field.type === 'money' && Number.isNaN(data[field.name])) return showError(form, field.name, 'Enter an amount such as 7 or 1250.50.');
      if (field.required && field.type !== 'checkbox' && (data[field.name] === null || data[field.name] === undefined)) return showError(form, field.name, `${field.label} is required.`);
      if (element && element.validity && !element.validity.valid && element.type !== 'text') return showError(form, field.name, `Check ${field.label.toLowerCase()}.`);
    }
    const submit = form.querySelector('[type=submit]');
    submit.disabled = true;
    try {
      await onSubmit(data);
      close();
    } catch (error) {
      submit.disabled = false;
      if (error.field && form.elements[error.field]) showError(form, error.field, error.message);
      else { formError.textContent = error.message; formError.hidden = false; }
    }
  });
  dialog.showModal();
  const first = form.querySelector('input:not([type=hidden]), select, textarea');
  if (first) first.focus();
  return dialog;
}
function showError(form, name, message) {
  const holder = form.querySelector(`#f-${CSS.escape(name)}-error`);
  const element = form.elements[name];
  if (holder) { holder.textContent = message; holder.hidden = false; }
  if (element) { element.setAttribute('aria-invalid', 'true'); element.focus(); }
  if (!holder) {
    const formError = form.querySelector('.form-error');
    formError.textContent = message;
    formError.hidden = false;
  }
}

export function confirmDialog({ title, message, confirmLabel = 'Confirm', danger = false }) {
  return new Promise(resolve => {
    openForm({ title, intro: message, fields: [], submitLabel: confirmLabel, danger, onSubmit: async () => resolve(true) })
      .addEventListener('close', () => resolve(false));
  });
}

// ---- Icons (24px stroke) ------------------------------------------------------------
const ICONS = {
  today: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M10 20v-6h4v6"/>',
  inbox: '<path d="M3 13h5l1.5 3h5L16 13h5"/><path d="M5.5 5h13L21 13v6H3v-6z"/>',
  pipeline: '<rect x="3" y="4" width="5" height="16" rx="1.5"/><rect x="10" y="4" width="5" height="11" rx="1.5"/><rect x="17" y="4" width="4" height="7" rx="1.5"/>',
  companies: '<path d="M4 21V5.5L12 3v18"/><path d="M12 9h8v12"/><path d="M7.5 8h1M7.5 12h1M7.5 16h1M15.5 13h1M15.5 17h1"/><path d="M2 21h20"/>',
  customers: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.6-3.6 3.2-5.5 6.5-5.5s5.9 1.9 6.5 5.5"/><path d="M15.5 4.8a3.3 3.3 0 0 1 0 6.4M18 14.8c2 .8 3.2 2.5 3.5 5.2"/>',
  billing: '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.6 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.6-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 6.5 8.5 6.5 8.5-6.5"/>',
  phone: '<path d="M5 3.5h3.5l1.8 4.5-2.3 1.4a11 11 0 0 0 6.6 6.6l1.4-2.3 4.5 1.8V19a2 2 0 0 1-2.2 2A17 17 0 0 1 3 5.7 2 2 0 0 1 5 3.5z"/>',
  chat: '<path d="M4 20l1.3-3.9A8 8 0 1 1 8 19z"/>',
  calendar: '<rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  back: '<path d="M15 5l-7 7 7 7"/>',
  more: '<circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/>',
  link: '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/>',
  download: '<path d="M12 4v11M7 10l5 5 5-5"/><path d="M5 20h14"/>',
  quote: '<path d="M7 3h7.5L19 7.5V21H7z"/><path d="M14 3v5h5"/><path d="M10 12.5h6M10 16.5h6"/><path d="M4 7v14h2"/>',
  folder: '<path d="M3 6.5A1.5 1.5 0 0 1 4.5 5H9l2.2 2.5h8.3A1.5 1.5 0 0 1 21 9v8.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z"/>',
  print: '<path d="M7 8V3h10v5"/><rect x="3" y="8" width="18" height="9" rx="2"/><path d="M7 14h10v7H7z"/>',
  chart: '<path d="M4 20V4"/><path d="M4 20h16"/><rect x="7.5" y="11" width="3" height="6" rx=".8"/><rect x="12.5" y="7" width="3" height="10" rx=".8"/><rect x="17.5" y="13" width="2.5" height="4" rx=".8"/>',
  logout: '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3"/><path d="M10 17l-5-5 5-5M5 12h11"/>',
};
export function icon(name, className = 'icon') {
  return `<svg class="${className}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICONS[name] || ''}</svg>`;
}
