// Field rules for everything the browser sends. Each rule turns a raw JSON value
// into the stored value or throws a FieldError naming the field.

export class HttpError extends Error {
  constructor(status, message, extra = {}) {
    super(message);
    this.status = status;
    this.extra = extra;
  }
}

export class FieldError extends HttpError {
  constructor(field, message) {
    super(400, message, { field });
  }
}

const SINGLE_LINE_CONTROL = /[\u0000-\u001f\u007f]/;
const TEXT_CONTROL = /[\u0000-\u0008\u000b-\u001f\u007f]/;
const EMAIL = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$/;
const PHONE = /^[0-9٠-٩۰-۹+(). xX#-]*$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const HOST = /^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;

function blank(value) {
  return value === undefined || value === null || (typeof value === 'string' && value.trim() === '');
}

export const rules = {
  line(max, { required = false, min = required ? 1 : 0 } = {}) {
    return (value, field, label) => {
      if (blank(value)) {
        if (required) throw new FieldError(field, `${label} is required.`);
        return null;
      }
      if (typeof value !== 'string' || SINGLE_LINE_CONTROL.test(value)) throw new FieldError(field, `${label} must be one line of text.`);
      const clean = value.trim();
      if (clean.length < min || clean.length > max) throw new FieldError(field, `${label} must be ${min}–${max} characters.`);
      return clean;
    };
  },
  text(max, { required = false } = {}) {
    return (value, field, label) => {
      if (blank(value)) {
        if (required) throw new FieldError(field, `${label} is required.`);
        return null;
      }
      if (typeof value !== 'string' || TEXT_CONTROL.test(value)) throw new FieldError(field, `${label} contains characters that cannot be saved.`);
      const clean = value.replace(/\r\n?/g, '\n').trim();
      if (clean.length > max) throw new FieldError(field, `${label} must be at most ${max} characters.`);
      return clean;
    };
  },
  email({ required = false } = {}) {
    return (value, field, label) => {
      if (blank(value)) {
        if (required) throw new FieldError(field, `${label} is required.`);
        return null;
      }
      if (typeof value !== 'string' || value.trim().length > 254 || !EMAIL.test(value.trim())) throw new FieldError(field, `${label} must be an email address.`);
      return value.trim();
    };
  },
  phone() {
    return (value, field, label) => {
      if (blank(value)) return null;
      if (typeof value !== 'string' || value.length > 40 || !PHONE.test(value) || !/[0-9٠-٩۰-۹]/.test(value)) throw new FieldError(field, `${label} must be a phone number.`);
      return value.trim();
    };
  },
  httpsUrl() {
    return (value, field, label) => {
      if (blank(value)) return null;
      const clean = typeof value === 'string' ? value.trim() : '';
      let parsed = null;
      try { parsed = new URL(clean); } catch { /* checked below */ }
      if (!parsed || parsed.protocol !== 'https:' || clean.length > 500 || /[\s<>"]/.test(clean)) throw new FieldError(field, `${label} must be a full https:// address.`);
      return clean;
    };
  },
  host() {
    return (value, field, label) => {
      if (blank(value)) return null;
      const clean = typeof value === 'string' ? value.trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/$/, '') : '';
      if (!HOST.test(clean)) throw new FieldError(field, `${label} must be a web address such as example.com.`);
      return clean;
    };
  },
  choice(options, { required = false } = {}) {
    return (value, field, label) => {
      if (blank(value)) {
        if (required) throw new FieldError(field, `${label} is required.`);
        return null;
      }
      if (typeof value !== 'string' || !Object.hasOwn(options, value)) throw new FieldError(field, `${label} is not a valid choice.`);
      return value;
    };
  },
  date({ required = false } = {}) {
    return (value, field, label) => {
      if (blank(value)) {
        if (required) throw new FieldError(field, `${label} is required.`);
        return null;
      }
      if (typeof value !== 'string' || !DATE.test(value) || Number.isNaN(Date.parse(`${value}T00:00:00Z`))
          || new Date(`${value}T00:00:00Z`).toISOString().slice(0, 10) !== value) {
        throw new FieldError(field, `${label} must be a date.`);
      }
      return value;
    };
  },
  // A moment chosen in UAE time arrives as an ISO timestamp from the browser.
  instant({ required = false } = {}) {
    return (value, field, label) => {
      if (blank(value)) {
        if (required) throw new FieldError(field, `${label} is required.`);
        return null;
      }
      const ms = typeof value === 'string' ? Date.parse(value) : NaN;
      if (!/^\d{4}-\d{2}-\d{2}T/.test(value) || Number.isNaN(ms)) throw new FieldError(field, `${label} must be a date and time.`);
      return new Date(ms).toISOString();
    };
  },
  integer(min, max, { required = false } = {}) {
    return (value, field, label) => {
      if (blank(value)) {
        if (required) throw new FieldError(field, `${label} is required.`);
        return null;
      }
      const number = typeof value === 'string' ? Number(value) : value;
      if (!Number.isInteger(number) || number < min || number > max) throw new FieldError(field, `${label} must be a whole number from ${min} to ${max}.`);
      return number;
    };
  },
  // Money travels as integer minor units (cents/fils).
  cents({ required = false, max = 100_000_000_00 } = {}) {
    return rules.integer(0, max, { required });
  },
  id({ required = false } = {}) {
    return rules.integer(1, Number.MAX_SAFE_INTEGER, { required });
  },
  bool() {
    return (value, field, label) => {
      if (value === undefined || value === null) return null;
      if (typeof value !== 'boolean') throw new FieldError(field, `${label} must be yes or no.`);
      return value ? 1 : 0;
    };
  },
};

/**
 * schema: { field: [label, rule] }. With partial, only present fields are
 * checked (an edit); otherwise every field is checked (a new record).
 */
export function validate(schema, input, { partial = false } = {}) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw new HttpError(400, 'The request is not valid.');
  const values = {};
  for (const [field, [label, rule]] of Object.entries(schema)) {
    if (partial && !Object.hasOwn(input, field)) continue;
    values[field] = rule(input[field], field, label);
  }
  return values;
}

export function requireVersion(input) {
  const version = input?.version;
  if (!Number.isInteger(version) || version < 1) throw new HttpError(400, 'Reload the page and try again.');
  return version;
}
