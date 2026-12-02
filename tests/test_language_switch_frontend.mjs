/** Behavior checks for the actual switch; native guard/RTL also need live UI QA. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../addons/jakh_branding/static/src/language_switch.js', import.meta.url), 'utf8');
async function fixture({ lang = 'en_US', installed = [['en_US', 'English'], ['ar_001', 'Arabic']], allowed = true, failure = false,
    url = 'https://demo.jakh.net/jakh/projects/42?view_type=form#details' } = {}) {
    const events = [];
    const user = { userId: 17, context: { lang } };
    const orm = { async write(...args) { events.push(['write', ...args]); if (failure) throw new Error('Cannot save'); } };
    const context = vm.createContext({
        Component: class { env = { bus: {} }; }, proxy: (value) => value,
        usePlugin: () => orm, ORM: {},
        user, session: { jakh_language_codes: installed.map(([code]) => code) },
        clearUncommittedChanges: async () => { events.push(['guard']); return allowed; },
        URL, browser: {
            location: { href: url, reload() { events.push(['reload']); } },
            history: { state: { action: 42 }, replaceState(state, title, href) { events.push(['replace', state, href]); } },
        },
        registry: { category: () => ({ add() {} }) },
    });
    vm.runInContext(source.replace(/^import .*;\n/gm, '').replace('export class', 'class') + '\nglobalThis.Switch = JakhLanguageSwitch;', context);
    const button = new context.Switch();
    button.setup();
    return { button, events, user };
}
const snapshot = (value) => JSON.parse(JSON.stringify(value));
let test = await fixture();
await test.button.switchLanguage();
assert.deepEqual(snapshot(test.events), [
    ['guard'], ['write', 'res.users', [17], { lang: 'ar_001' }],
    ['reload'],
]);
test = await fixture({ lang: 'ar_001' });
assert.equal(test.button.state.targetCode, 'en_US');
await test.button.switchLanguage();
assert.deepEqual(snapshot(test.events).slice(-2), [
    ['write', 'res.users', [17], { lang: 'en_US' }],
    ['reload'],
]);
test = await fixture({ url: 'https://demo.jakh.net/jakh/projects/42?lang=ar_001&jakh_lang=ar_001#details' });
await test.button.switchLanguage();
assert.deepEqual(snapshot(test.events).slice(-2), [
    ['replace', { action: 42 }, 'https://demo.jakh.net/jakh/projects/42#details'], ['reload'],
]);
test = await fixture({ allowed: false });
await test.button.switchLanguage();
assert.deepEqual(snapshot(test.events), [['guard']]);
assert.equal(test.user.context.lang, 'en_US');
assert.equal(test.button.state.busy, false);
test = await fixture({ failure: true });
await assert.rejects(test.button.switchLanguage(), /Cannot save/);
assert.deepEqual(snapshot(test.events).map((event) => event[0]), ['guard', 'write']);
assert.equal(test.user.context.lang, 'en_US');
assert.equal(test.button.state.busy, false);
test = await fixture();
await Promise.all([test.button.switchLanguage(), test.button.switchLanguage()]);
assert.equal(test.events.filter(([type]) => type === 'write').length, 1);
test = await fixture({ installed: [['en_US', 'English']] });
await test.button.switchLanguage();
assert.equal(test.button.state.targetCode, null);
assert.deepEqual(snapshot(test.events), []);

console.log('Language switch passed (guard, own preference, deep link, round trip, failure, double click, installed languages).');
