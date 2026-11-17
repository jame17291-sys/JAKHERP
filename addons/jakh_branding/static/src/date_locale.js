/** @odoo-module **/

/**
 * English dates in the UAE style (owner decisions, 17 November 2026).
 *
 * Numeric dates follow the language's date format: day/month/year since jakh_core 20.0.2.31.0. The
 * short readable dates on forms, in the chatter and the calendar ("Nov 13", "Nov 16, 11:29 PM") come
 * from the browser's English (US) conventions instead. UAE English writes them day first and keeps the
 * 12-hour clock ("13 Nov", "16 Nov, 11:29 PM"), so English date formatting uses en-AE.
 *
 * Both places that choose the formatting locale (the web client at start-up and the portal's public
 * root) assign luxon's Settings.defaultLocale, so the mapping sits on that setter. The language code
 * the server sees, the translations and the page's lang attribute stay en_US / en-US; Arabic and any
 * other locale pass through unchanged. Loaded in web._assets_core, which every bundle includes.
 *
 * Some screens name the locale themselves instead of using the default: the message history (chatter)
 * formats its times with `{ locale: user.lang }`, which still gave "Nov 14, 4:07 PM" after R42 (demo
 * walkthrough, 17 November 2026). The same mapping therefore also applies where a date is given a locale
 * to format with (toLocaleString, toLocaleParts, setLocale, reconfigure).
 */
export const UAE_ENGLISH = "en-AE";

/** The locale English dates are formatted in; every other locale is returned as it is. */
export function dateLocale(locale) {
    return typeof locale === "string" && /^en(-US)?$/i.test(locale) ? UAE_ENGLISH : locale;
}

const { Settings } = luxon;
const accessor = Object.getOwnPropertyDescriptor(Settings, "defaultLocale");
if (accessor?.set && accessor.configurable && !accessor.set.jakhDateLocale) {
    const set = function (locale) {
        accessor.set.call(this, dateLocale(locale));
    };
    set.jakhDateLocale = true;
    Object.defineProperty(Settings, "defaultLocale", { ...accessor, set });
    if (Settings.defaultLocale) {
        Settings.defaultLocale = Settings.defaultLocale;
    }
}

/** Format options with an English locale mapped like the default one; anything else unchanged. */
export function withDateLocale(options) {
    return options && typeof options === "object" && "locale" in options
        ? { ...options, locale: dateLocale(options.locale) }
        : options;
}

const proto = luxon.DateTime?.prototype;
if (proto && !proto.toLocaleString.jakhDateLocale) {
    const { toLocaleString, toLocaleParts, setLocale, reconfigure } = proto;
    const wrap = (method) => Object.assign(method, { jakhDateLocale: true });
    proto.toLocaleString = wrap(function (format, options) {
        return toLocaleString.call(this, format, withDateLocale(options));
    });
    proto.toLocaleParts = wrap(function (options) {
        return toLocaleParts.call(this, withDateLocale(options));
    });
    proto.setLocale = wrap(function (locale) {
        return setLocale.call(this, dateLocale(locale));
    });
    proto.reconfigure = wrap(function (options) {
        return reconfigure.call(this, withDateLocale(options));
    });
}
