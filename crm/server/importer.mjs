// Bringing existing lists in from a spreadsheet (CSV, as Excel, Google Sheets or
// another CRM saves it): companies, contacts, or leads (a company, a contact and an
// open deal per row). Headers are matched loosely ("Company name", "company");
// vocabulary by key or label ("Dubai", "dubai"). A preview runs the whole import and
// rolls it back; the import itself keeps each good row and skips the rest.
import { get, transaction } from './db.mjs';
import { COMPANY_SIZES, CURRENCIES, EMIRATES, LANGUAGES, OPEN_STAGES, SEGMENTS, SOURCES, STAGE_IDS } from './domain.mjs';
import * as store from './store.mjs';
import { HttpError } from './validate.mjs';

export const MAX_ROWS = 2000;
const key = text => String(text || '').toLowerCase().replace(/[^a-z0-9]/g, '');

const FIELDS = {
  companies: { name: ['name', 'company', 'companyname', 'organisation', 'organization', 'account', 'accountname'], segment: ['segment', 'type', 'industry', 'typeofcontractor'],
    size: ['size', 'companysize', 'employees'], emirate: ['emirate', 'city', 'location'], website: ['website', 'web', 'url', 'domain'],
    phone: ['phone', 'telephone', 'tel', 'companyphone'], address: ['address', 'billingaddress'], trn: ['trn', 'vat', 'vatnumber', 'taxnumber', 'taxregistrationnumber'],
    notes: ['notes', 'note', 'comments', 'description'] },
  contacts: { company: ['company', 'companyname', 'organisation', 'organization', 'account', 'accountname'], name: ['name', 'fullname', 'contact', 'contactname'],
    first_name: ['firstname', 'givenname'], last_name: ['lastname', 'surname', 'familyname'], title: ['title', 'jobtitle', 'position', 'designation'],
    email: ['email', 'emailaddress', 'mail'], phone: ['phone', 'mobile', 'telephone', 'tel', 'whatsapp'], language: ['language', 'lang'], notes: ['notes', 'note', 'comments'] },
  leads: { company: ['company', 'companyname', 'organisation', 'organization', 'account', 'accountname'], title: ['title', 'deal', 'dealname', 'opportunity', 'lead', 'leadname'],
    name: ['name', 'contact', 'contactname', 'fullname'], first_name: ['firstname'], last_name: ['lastname', 'surname'], email: ['email', 'contactemail', 'emailaddress'],
    phone: ['phone', 'mobile', 'telephone'], stage: ['stage', 'status'], source: ['source', 'leadsource', 'channel'], users: ['users', 'seats', 'licenses', 'licences', 'employees'],
    price: ['price', 'priceperuser', 'rate'], currency: ['currency'], expected_close: ['expectedclose', 'closedate', 'close', 'expectedclosedate'], notes: ['notes', 'note', 'comments', 'description'] },
};

/** RFC 4180 CSV (also ; or tab separated), with or without a byte-order mark. */
export function parseCsv(text) {
  const source = String(text || '').replace(/^\ufeff/, '');
  const firstLine = source.split(/\r?\n/, 1)[0] || '';
  const delimiter = [',', ';', '\t'].sort((a, b) => firstLine.split(b).length - firstLine.split(a).length)[0];
  const rows = [];
  let row = [];
  let field = '';
  let quoted = false;
  for (let index = 0; index < source.length; index += 1) {
    const char = source[index];
    if (quoted) {
      if (char === '"' && source[index + 1] === '"') { field += '"'; index += 1; } else if (char === '"') quoted = false; else field += char;
    } else if (char === '"' && field === '') quoted = true;
    else if (char === delimiter) { row.push(field); field = ''; } else if (char === '\n' || char === '\r') {
      if (char === '\r' && source[index + 1] === '\n') index += 1;
      row.push(field); rows.push(row); row = []; field = '';
    } else field += char;
  }
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  return rows.filter(cells => cells.some(cell => cell.trim() !== ''));
}

function choice(options, value) {
  const wanted = key(value);
  if (!wanted) return null;
  const found = Object.entries(options).find(([code, label]) => key(code) === wanted || key(label) === wanted);
  return found ? found[0] : value;   // an unknown value is left for the validator to name
}
const money = value => {
  const clean = String(value || '').replace(/[^0-9.]/g, '');
  return clean ? Math.round(Number(clean) * 100) : undefined;
};
const blank = value => (value === undefined || value === null || String(value).trim() === '' ? undefined : String(value).trim());
const person = values => blank(values.name) || [values.first_name, values.last_name].map(blank).filter(Boolean).join(' ') || undefined;

function companyByName(ctx, name) {
  return name ? get(ctx.db, 'SELECT id FROM companies WHERE name = ? COLLATE NOCASE AND archived = 0', name)?.id : undefined;
}
function companyFor(ctx, name) {
  if (!name) throw new HttpError(400, 'The company is missing.');
  return companyByName(ctx, name) || store.createCompany(ctx, { name }).id;
}

const CREATE = {
  companies(ctx, values) {
    if (companyByName(ctx, blank(values.name))) return 'duplicate';
    store.createCompany(ctx, { name: blank(values.name), segment: choice(SEGMENTS, values.segment) ?? undefined, size: choice(COMPANY_SIZES, values.size) ?? undefined,
      emirate: choice(EMIRATES, values.emirate) ?? undefined, website: blank(values.website), phone: blank(values.phone), address: blank(values.address),
      trn: blank(values.trn), notes: blank(values.notes) });
    return 'created';
  },
  contacts(ctx, values) {
    const email = blank(values.email);
    if (email && get(ctx.db, 'SELECT id FROM contacts WHERE email = ? COLLATE NOCASE', email)) return 'duplicate';
    const companyId = blank(values.company) ? companyFor(ctx, blank(values.company)) : undefined;
    store.createContact(ctx, { company_id: companyId, name: person(values), title: blank(values.title), email, phone: blank(values.phone),
      language: choice(LANGUAGES, values.language) ?? undefined, notes: blank(values.notes) });
    return 'created';
  },
  leads(ctx, values) {
    const companyName = blank(values.company);
    const title = blank(values.title) || (companyName ? `${companyName}: JAKH ERP` : undefined);
    const existing = companyByName(ctx, companyName);
    if (existing && title && get(ctx.db, `SELECT id FROM deals WHERE company_id = ? AND title = ? COLLATE NOCASE AND stage IN (${OPEN_STAGES.map(() => '?').join(', ')})`, existing, title, ...OPEN_STAGES)) return 'duplicate';
    const companyId = companyFor(ctx, companyName);
    const email = blank(values.email);
    let contactId = email ? get(ctx.db, 'SELECT id FROM contacts WHERE email = ? COLLATE NOCASE AND company_id = ?', email, companyId)?.id : undefined;
    if (!contactId && person(values)) contactId = store.createContact(ctx, { company_id: companyId, name: person(values), email, phone: blank(values.phone) }).id;
    const stage = choice(Object.fromEntries(OPEN_STAGES.map(id => [id, STAGE_IDS[id]])), values.stage);
    store.createDeal(ctx, { company_id: companyId, title, contact_id: contactId, stage: stage ?? 'new', source: choice(SOURCES, values.source) ?? 'other',
      users: blank(values.users) ? Number(String(values.users).replace(/[^0-9]/g, '')) : undefined, price_cents: money(values.price),
      currency: blank(values.currency) ? choice(CURRENCIES, values.currency) : undefined, expected_close: blank(values.expected_close), notes: blank(values.notes) });
    return 'created';
  },
};

class DryRun extends Error {}

export function runImport(ctx, { kind, csv, dryRun = true }) {
  if (!Object.hasOwn(FIELDS, kind)) throw new HttpError(400, 'Choose what the file contains.');
  if (typeof csv !== 'string' || !csv.trim()) throw new HttpError(400, 'The file is empty.');
  const [header, ...rows] = parseCsv(csv);
  if (!rows.length) throw new HttpError(400, 'The file has a header row but no rows under it.');
  if (rows.length > MAX_ROWS) throw new HttpError(400, `Import at most ${MAX_ROWS} rows at a time.`);
  const columns = header.map(name => Object.entries(FIELDS[kind]).find(([, aliases]) => aliases.includes(key(name)))?.[0] || null);
  const used = header.filter((_, index) => columns[index]);
  if (!used.length) throw new HttpError(400, 'None of the column names were recognised. Download the template to see them.');
  const results = [];
  const work = () => {
    rows.forEach((cells, index) => {
      const values = Object.fromEntries(columns.map((field, column) => [field, cells[column]]).filter(([field]) => field));
      ctx.db.exec('SAVEPOINT import_row');
      try {
        results.push({ line: index + 2, outcome: CREATE[kind](ctx, values) });
        ctx.db.exec('RELEASE import_row');
      } catch (error) {
        ctx.db.exec('ROLLBACK TO import_row');
        ctx.db.exec('RELEASE import_row');
        results.push({ line: index + 2, outcome: 'error', message: error.message || 'This row could not be imported.' });
      }
    });
    if (dryRun) throw new DryRun();
  };
  try {
    transaction(ctx.db, work);
  } catch (error) {
    if (!(error instanceof DryRun)) throw error;
  }
  const count = outcome => results.filter(row => row.outcome === outcome).length;
  return { kind, preview: dryRun, rows: rows.length, created: count('created'), duplicates: count('duplicate'), errors: count('error'),
    problems: results.filter(row => row.outcome === 'error').slice(0, 50), columns_used: used, columns_ignored: header.filter((_, index) => !columns[index] && header[index].trim()) };
}

export function template(kind) {
  const rows = {
    companies: ['Company name,Emirate,Website,Phone,Address,TRN,Notes', 'Example Contracting LLC,Dubai,example.com,+971 4 000 0000,"Office 1, Example Street, Dubai",,From the 2026 trade show'],
    contacts: ['Company,Name,Job title,Email,Phone,Language,Notes', 'Example Contracting LLC,Example Person,Commercial manager,person@example.com,+971 50 000 0000,English,'],
    leads: ['Company,Deal name,Contact name,Email,Phone,Stage,Source,Users,Price per user,Currency,Expected close,Notes',
      'Example Contracting LLC,JAKH ERP for Example,Example Person,person@example.com,+971 50 000 0000,Qualified,Referral,25,7,USD,2026-12-15,'],
  }[kind];
  if (!rows) throw new HttpError(404, 'There is no such template.');
  return `\ufeff${rows.join('\r\n')}\r\n`;
}
