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
