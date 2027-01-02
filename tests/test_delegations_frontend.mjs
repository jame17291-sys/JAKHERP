// Delegations screen (R44, 18 November 2026): the explanation's dynamic parts and the link to its article.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const source = fs.readFileSync(new URL('../addons/jakh_core/static/src/delegations.js', import.meta.url), 'utf8');
const imports = source.match(/^import .*;$/gm).join('\n');
for (const name of ['@web/views/list/list_view', '@web/views/list/list_renderer', '@web/core/l10n/dates']) {
    assert.ok(imports.includes(name), `the list view and dates come from the web client (${name})`);
}
const code = source.replace(/^import .*;\n/gm, '').replace(/export /g, '');
const sprintf = (text, values) => (values && typeof values === 'object'
    ? text.replace(/%\((\w+)\)s/g, (_m, key) => values[key])
    : text.replace('%s', values));
const added = {};
const context = vm.createContext({
    Component: class {}, ListRenderer: class { static components = { Field: 'field' }; }, listView: { type: 'list' },
    proxy: (value) => value, useProps: () => ({}), t: { object: () => ({ optional: () => 'object' }), boolean: () => ({ optional: () => 'boolean' }) },
    onWillStart: () => {}, useService: () => ({}), _t: (text, values) => sprintf(text, values),
    deserializeDate: (value) => value, formatDate: (value) => `[${value}]`,
    registry: { category: (name) => ({ add: (key, value) => { added[`${name}:${key}`] = value; } }) },
});
vm.runInContext(code + '\nthis.exported = { notCovered, standingInLine, JakhDelegationGuide, JakhDelegationListRenderer };', context);
const { notCovered, standingInLine, JakhDelegationGuide, JakhDelegationListRenderer } = context.exported;

// What a delegation does not cover: the approvals outside the rules, then the documents keeping their own route.
assert.deepEqual([...notCovered(['Payment certificate'])], ['Time off', 'Expenses', 'Purchase order confirmation', 'Posting',
    'Payment certificate (keeps its own approval route)']);
assert.equal(notCovered(undefined).length, 4);

// The stand-in's own line: upcoming or active, with the dates formatted by the web client.
assert.equal(standingInLine({ away: 'Sara Haddad', date_from: '2026-11-16', date_to: '2026-11-30', status: 'active' }),
    'You approve instead of Sara Haddad until [2026-11-30] (since [2026-11-16]).');
assert.equal(standingInLine({ away: 'Sara Haddad', date_from: '2027-01-17', date_to: '2027-01-24', status: 'upcoming' }),
    'You will approve instead of Sara Haddad from [2027-01-17] to [2027-01-24].');

// The covered kinds come from the server (the engine's bindings), never from a list in the screen.
for (const kind of ['Requisition', 'Variation', 'Budget revision', 'Final account']) {
    assert.ok(!source.includes(`"${kind}"`), `${kind} is not hard-coded in the screen`);
}
const guide = new JakhDelegationGuide();
guide.state = { guide: null, failed: false };
assert.deepEqual([...guide.covered], []);
assert.equal(guide.article, null);
assert.equal(guide.openArticle(), undefined, 'Nothing opens before the article is known');
let calls = [];
guide.orm = { call: async (...args) => { calls.push(args); return { covered: ['Requisition'], own_route: [], standing_in: [], article: { key: 'approvals', title: 'Approvals' } }; } };
await guide.load();
assert.deepEqual(JSON.parse(JSON.stringify(calls)), [['jakh.approval.delegation', 'get_guide', []]]);
assert.deepEqual([...guide.covered], ['Requisition']);
let opened = [];
guide.action = { doAction: (...args) => opened.push(args) };
guide.openArticle();
assert.equal(opened[0][0], 'jakh_core.action_guides');
assert.deepEqual({ ...opened[0][1].additionalContext }, { jakh_article: 'approvals' }, 'The link opens the approvals article');
guide.orm = { call: async () => { throw new Error('denied'); } };
guide.state = { guide: null, failed: false };
await guide.load();
assert.equal(guide.state.failed, true, 'A failed load shows the static explanation and says the list could not load');

// The list view keeps every list behaviour and adds the explanation; the form shows it as a widget.
assert.equal(added['views:jakh_delegation_list'].type, 'list');
assert.equal(added['views:jakh_delegation_list'].Renderer, JakhDelegationListRenderer);
assert.equal(JakhDelegationListRenderer.components.Field, 'field');
assert.equal(JakhDelegationListRenderer.components.JakhDelegationGuide, JakhDelegationGuide);
assert.equal(added['view_widgets:jakh_delegation_guide'].component, JakhDelegationGuide);

// The Documentation page opens the article a screen asks for, and its start page otherwise.
const guides = fs.readFileSync(new URL('../addons/jakh_core/static/src/guides.js', import.meta.url), 'utf8')
    .replace(/^import .*;\n/gm, '').replace(/export /g, '');
for (const [props, expected] of [[{ action: { context: { jakh_article: 'approvals' } } }, ['article', 'approvals']], [{}, ['home', null]], [{ action: { context: {} } }, ['home', null]]]) {
    const docs = vm.createContext({ Component: class {}, proxy: (value) => value, useProps: () => props, standardActionServiceProps: {},
        registry: { category: () => ({ add: () => {} }) }, _t: (value) => value, onWillStart: () => {}, onWillDestroy: () => {},
        useService: () => ({}), getFirstActionMenu: (value) => value });
    vm.runInContext(guides + '\nthis.Doc = JakhGuides;', docs);
    const page = new docs.Doc();
    page.useIndex({ screens: [], articles: [{ key: 'approvals', title: 'Approvals', purpose: '' }] });
    assert.deepEqual([page.state.kind, page.state.key], expected);
}
const theme = fs.readFileSync(new URL('../addons/jakh_core/static/src/theme.scss', import.meta.url), 'utf8');
assert.ok(theme.includes('.o_jakh_delegation_list_view .o_list_renderer .o_view_nocontent { position: static;'),
  'An empty list shows its message below the guide, never drawn over it');
console.log('Delegations explanation, generated kinds, stand-in lines, article link, list/form registration and the empty-list message below the guide passed.');
