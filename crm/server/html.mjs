// Escaped HTML templates on the server (the same rules as public/ui.js): every
// interpolated value is escaped unless it is raw() or another html`` result.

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
