/** Page language and project-name direction (R40 browser check, 16 November 2026).
 *
 * 1. <html lang> is written as en-US / ar-001; the web client's own reader (jsToPyLocale, used by the
 *    portal and sign-in scripts when no user language is known) must turn it back into the engine code,
 *    or those pages would load the wrong translations. Needs JAKH_NATIVE_SOURCE for that half.
 * 2. Project card names resolve their direction from their first letter (dir="auto"): an English name on
 *    an Arabic screen runs left to right, so the browser shortens it at its end, not its start.
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const root = new URL('../', import.meta.url);
const text = (relative) => fs.readFileSync(new URL(relative, root), 'utf8');

// 1. The template expression, evaluated as QWeb would (Python "and" short-circuits like JS "&&").
const branding = text('addons/jakh_branding/views/branding_templates.xml');
const found = branding.match(/<xpath expr="\/\/html" position="attributes"><attribute name="t-att-lang">([^<]+)<\/attribute><\/xpath>/);
assert.ok(found, 'the layout sets <html lang>');
const expression = found[1].replace(/ and /g, ' && ');
const pageLanguage = (lang) => vm.runInNewContext(expression, { lang });
assert.equal(pageLanguage('en_US'), 'en-US');
assert.equal(pageLanguage('ar_001'), 'ar-001');
assert.equal(pageLanguage(null), null, 'no language known: the attribute is left out, never "None"');

let engineChecked = false;
if (process.env.JAKH_NATIVE_SOURCE) {
    const file = path.join(process.env.JAKH_NATIVE_SOURCE, 'odoo/addons/web/static/src/core/l10n/utils/locales.js');
    const locales = await import(`data:text/javascript;base64,${Buffer.from(fs.readFileSync(file, 'utf8')).toString('base64')}`);
    for (const code of ['en_US', 'ar_001']) {
        assert.equal(locales.jsToPyLocale(pageLanguage(code)), code, `${code} survives the round trip`);
        assert.equal(locales.pyToJsLocale(code), pageLanguage(code), `${code} is written the way the web client writes it`);
    }
    engineChecked = true;
}

// 2. The card view puts dir="auto" on the truncated name, and the first strong letter decides.
const cardView = text('addons/jakh_core/views/project_language_views.xml');
assert.match(cardView, /<field name="inherit_id" ref="project\.view_project_card"\/>/);
assert.match(cardView, /<xpath expr="\/\/span\[field\[@name='display_name'\]\]" position="attributes">\s*<attribute name="dir">auto<\/attribute>/);
// HTML dir=auto: the first character with strong direction (Latin = L, Arabic = AL) sets the direction.
const autoDirection = (name) => {
    for (const character of name) {
        if (/\p{Script=Arabic}|\p{Script=Hebrew}/u.test(character)) return 'rtl';
        if (/\p{L}/u.test(character)) return 'ltr';
    }
    return 'ltr';
};
assert.equal(autoDirection('Crescent Tower — 20-floor glazing walkthrough'), 'ltr', 'shortened at its end: "Crescent Tower — 20-floor gl…"');
assert.equal(autoDirection('برج الهلال — جولة الزجاج'), 'rtl', 'an Arabic name keeps reading right to left on English screens');
assert.equal(autoDirection('20 — Marina Gate'), 'ltr', 'digits are weak; the first letter decides');

console.log(`Page language and card direction passed${engineChecked ? ' (engine locale round trip checked)' : ' (set JAKH_NATIVE_SOURCE for the engine round trip)'}`);
