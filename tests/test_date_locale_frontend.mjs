/** English readable dates in the UAE style (owner decision, 17 November 2026).
 *
 * Loads the engine's own luxon (JAKH_NATIVE_SOURCE) with jakh_branding/static/src/date_locale.js and sets
 * the locale the way the web client and the portal do. Without JAKH_NATIVE_SOURCE only the mapping is checked.
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../addons/jakh_branding/static/src/date_locale.js', import.meta.url), 'utf8');
const moduleCode = source.replace(/^export /gm, '');

// The mapping alone.
const plain = vm.createContext({ luxon: { Settings: class {} } });
vm.runInContext(moduleCode + '\nglobalThis.dateLocale = dateLocale;', plain);
for (const [given, expected] of [['en-US', 'en-AE'], ['en', 'en-AE'], ['EN-us', 'en-AE'], ['ar-001', 'ar-001'], ['en-GB', 'en-GB'], [null, null], [undefined, undefined]]) {
    assert.equal(plain.dateLocale(given), expected, String(given));
}

let engineChecked = false;
if (process.env.JAKH_NATIVE_SOURCE) {
    const lib = fs.readFileSync(path.join(process.env.JAKH_NATIVE_SOURCE, 'odoo/addons/web/static/lib/luxon/luxon.js'), 'utf8');
    const context = vm.createContext({ Intl, Date, Math, Number, String, Object, Array, Symbol, Error, RegExp, JSON, isNaN, parseInt, parseFloat });
    vm.runInContext(lib + '\nglobalThis.luxon = luxon;', context);
    vm.runInContext(`{ ${moduleCode} }`, context);
    vm.runInContext(`{ ${moduleCode} }`, context); // loaded twice (two bundles): wraps the setter once
    const run = (locale, expression) => vm.runInContext(`luxon.Settings.defaultLocale = ${JSON.stringify(locale)}; ${expression}`, context);
    const day = "luxon.DateTime.fromISO('2026-11-13T19:29:00', { zone: 'UTC' })";
    // What the web client and the portal assign for an English person.
    assert.equal(run('en-US', 'luxon.Settings.defaultLocale'), 'en-AE');
    assert.equal(run('en-US', `${day}.toLocaleString({ month: 'short', day: 'numeric' })`), '13 Nov');
    assert.equal(run('en-US', `${day}.toLocaleString({ month: 'short', day: 'numeric', year: 'numeric' })`), '13 Nov 2026');
    assert.match(run('en-US', `${day}.toLocaleString({ month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })`),
        /^13 Nov, 7:29\s?(PM|pm)$/, 'day first, 12-hour clock kept');
    // The numeric format comes from the language's date format and is unchanged by the locale.
    assert.equal(run('en-US', `${day}.toFormat('dd/MM/yyyy')`), '13/11/2026');
    // Arabic is untouched.
    assert.equal(run('ar-001', 'luxon.Settings.defaultLocale'), 'ar-001');
    assert.equal(run('ar-001', `${day}.toLocaleString({ month: 'short', day: 'numeric' })`),
        new Intl.DateTimeFormat('ar-001', { month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(Date.UTC(2026, 10, 13, 19, 29))));
    const wrapped = vm.runInContext("Object.getOwnPropertyDescriptor(luxon.Settings, 'defaultLocale').set.jakhDateLocale", context);
    assert.equal(wrapped, true);
    engineChecked = true;
}

console.log(`English UAE date locale passed${engineChecked ? ' (engine luxon checked)' : ' (set JAKH_NATIVE_SOURCE for the engine luxon check)'}`);
