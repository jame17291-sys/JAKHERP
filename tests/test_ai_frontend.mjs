/** AI review button, panel and screen context: behaviour with stubs, plus static checks of the
 * templates (RTL, aria-live, mobile drawer) and of the view patches. Live UI QA is still needed. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const root = new URL('../addons/jakh_ai/static/src/', import.meta.url);
const read = (name) => fs.readFileSync(new URL(name, root), 'utf8');
const strip = (source) => source.replace(/^import [\s\S]*?;\n/gm, '').replace(/^export (?=(class|function|const|async function|let))/gm, '');
let assertions = 0;
const plain = (value) => JSON.parse(JSON.stringify(value));
const check = (fn) => { fn(); assertions += 1; };

// ---------------------------------------------------------------- ai_context.js
function loadContext({ companies = [1] } = {}) {
    const hooks = { mounted: [], unmounted: [] };
    const context = vm.createContext({
        onMounted: (fn) => hooks.mounted.push(fn), onWillUnmount: (fn) => hooks.unmounted.push(fn),
        user: { context: { allowed_company_ids: companies } }, EventTarget, CustomEvent: class extends Event {},
        JSON, Number, Array, String, Boolean,
    });
    vm.runInContext(strip(read('ai_context.js')) + '\nglobalThis.api = { publishScreen, withdrawScreen, latestScreen, useJakhAiScreen, windowScreen, clientScreen, currentScreen, facetInfo, aiEvents, loadUiState };', context);
    return { api: context.api, hooks };
}

const formController = (dirty = true) => ({
    env: { config: { actionId: 42, actionXmlId: 'jakh_operations.action_claims', viewType: 'form', getDisplayName: () => 'Claims', breadcrumbs: [{ name: 'Claims' }, { name: 'CLM-0001' }] },
        searchModel: { resModel: 'jakh.claim', domain: [['state', '!=', 'withdrawn']], groupBy: [], orderBy: [{ name: 'id', asc: false }],
            facets: [{ type: 'filter', values: ['Draft', 'Notice given'], separator: 'or' },
                { type: 'field', title: 'Responsible', values: ['Huda Saleh'] }, { type: 'favorite', values: ["Huda's claims"] }] } },
    model: { root: { resId: 7, data: { display_name: 'CLM-0001' }, isDirty: async () => dirty } },
    props: { context: { active_id: 3, active_model: 'project.project', secret: 'x' } },
});

{
    const { api, hooks } = loadContext({ companies: [1, 2] });
    const form = formController();
    api.useJakhAiScreen(form, () => api.windowScreen(form));
    hooks.mounted.forEach((fn) => fn());
    const screen = await (await api.currentScreen({}));
    check(() => assert.equal(screen.kind, 'window'));
    check(() => assert.equal(screen.view_type, 'form'));
    check(() => assert.equal(screen.res_id, 7));
    check(() => assert.equal(screen.dirty, true, 'Unsaved changes are reported, never sent'));
    check(() => assert.equal(screen.model, 'jakh.claim'));
    check(() => assert.deepEqual(JSON.parse(JSON.stringify(screen.context)), { allowed_company_ids: [1, 2], active_id: 3, active_model: 'project.project' }));
    check(() => assert.ok(!('values' in screen) && !JSON.stringify(screen).includes('secret'), 'Only references are sent, never record values or other context keys'));
    check(() => assert.deepEqual(plain(screen.facets[0]), { type: 'filter', values: ['Draft', 'Notice given'] }));
    check(() => assert.deepEqual(plain(screen.facets.slice(1)), [{ type: 'field', title: 'Responsible' }, { type: 'favorite' }]));
    check(() => assert.ok(!JSON.stringify(screen.facets).includes('Huda'), 'A searched name or a saved filter name is never sent'));
    hooks.unmounted.forEach((fn) => fn());
    check(() => assert.equal(api.latestScreen(), null, 'An unmounted screen withdraws itself'));
    // A controller inside a dialog never publishes.
    const dialogHooks = loadContext();
    dialogHooks.api.useJakhAiScreen({ env: { inDialog: true } }, () => ({}));
    check(() => assert.equal(dialogHooks.hooks.mounted.length, 0));
    // A list sends its selection (at most 200 ids), no res_id.
    const list = { env: { config: { viewType: 'list' }, searchModel: { resModel: 'jakh.claim', domain: [], groupBy: ['state'], orderBy: [], facets: [] } },
        model: { root: { selection: Array.from({ length: 250 }, (_v, index) => ({ resId: index + 1 })) } }, props: {} };
    const listScreen = await api.windowScreen(list);
    check(() => assert.equal(listScreen.selected_ids.length, 200));
    check(() => assert.equal(listScreen.res_id, undefined));
    // With nothing published, a client action is reviewed by its tag.
    const fresh = loadContext().api;
    const clientScreen = await fresh.currentScreen({ currentController: { action: { type: 'ir.actions.client', tag: 'jakh_guides', name: 'Guides' } } });
    check(() => assert.deepEqual(plain([clientScreen.kind, clientScreen.client_tag]), ['client', 'jakh_guides']));
    const none = await fresh.currentScreen({});
    check(() => assert.equal(none, null, 'No screen and no client action: nothing to review'));
}

// ---------------------------------------------------------------- ai_button.js
{
    const events = [];
    const hotkeys = [];
    const mounts = [];
    const aiEvents = { dispatchEvent: (event) => events.push(event.type) };
    for (const mode of ['off', 'checks_only', 'full']) {
        const orm = { silent: {} };
        let reads = 0;
        let releaseUiState;
        const context = vm.createContext({
            Component: class { env = {}; }, proxy: (value) => value, onMounted: (fn) => mounts.push(fn), isMacOS: () => false,
            useHotkey: (key, fn) => hotkeys.push([key, fn]), useService: () => orm,
            _t: (text, values) => (values ? text.replace(/%\((\w+)\)s/g, (_m, key) => values[key]) : text),
            registry: { category: () => ({ add() {} }) }, aiEvents,
            loadUiState: (service) => {
                assert.equal(service, orm.silent);
                reads++;
                return new Promise((resolve) => { releaseUiState = () => resolve({ mode }); });
            },
            CustomEvent: class { constructor(type) { this.type = type; } },
        });
        vm.runInContext(strip(read('ai_button.js')) + '\nglobalThis.Button = JakhAiButton; globalThis.labels = hotkeyLabels;', context);
        if (mode === 'off') {
            // The engine maps "alt" to the Control key on a Mac: the hint says what to press there.
            check(() => assert.deepEqual(plain(context.labels(true)), { text: 'Ctrl+Shift+A', aria: 'Control+Shift+A' }));
            check(() => assert.deepEqual(plain(context.labels(false)), { text: 'Alt+Shift+A', aria: 'Alt+Shift+A' }));
        }
        const button = new context.Button();
        button.setup();
        check(() => assert.equal(reads, 0, 'Startup never waits for the optional AI request'));
        const loading = mounts.at(-1)();
        check(() => assert.equal(button.visible, false, 'AI stays hidden while its request is pending'));
        releaseUiState();
        await loading;
        check(() => assert.equal(button.visible, mode !== 'off', `Button visible in ${mode}`));
        check(() => assert.match(button.hint, /\(Alt\+Shift\+A\)$/));
        button.open();
    }
    check(() => assert.deepEqual(events, ['jakh-ai:open', 'jakh-ai:open'], 'Hidden button and hotkey do nothing when off'));
    check(() => assert.equal(hotkeys[0][0], 'alt+shift+a'));
}

// ---------------------------------------------------------------- ai_panel.js
function loadPanel({ responses, element = null, lang = 'en_US', active = null, small = false } = {}) {
    const calls = [];
    const actions = [];
    const timers = [];
    const subscriptions = {};
    const context = vm.createContext({
        Component: class { env = {}; }, proxy: (value) => value, _t: (text, values) => (values ? text.replace(/%\((\w+)\)s/g, (_m, key) => values[key]) : text),
        registry: { category: () => ({ add() {} }) }, user: { context: { lang } },
        useBus: () => {}, aiEvents: {}, loadUiState: async () => ({ mode: 'full', consent_required: false, disclosure: { version: 'v1', text: 'Notice' } }),
        currentScreen: async () => ({ kind: 'window', view_type: 'form', model: 'jakh.claim', res_id: 7 }),
        useService: (name) => ({
            orm: { call: async (model, method, args, kwargs) => { calls.push([method, args, kwargs]); return responses[method].shift(); } },
            action: { doAction: (action) => actions.push(action) },
            bus_service: { subscribe: (type, fn) => { subscriptions[type] = fn; } },
            ui: { isSmall: small },
        })[name],
        browser: { setTimeout: (fn, ms) => { timers.push([fn, ms]); return timers.length; }, clearTimeout: () => {}, location: { href: 'https://erp.example/odoo/claims/7' },
            navigator: { clipboard: { writeText: async (text) => calls.push(['clipboard', text]) } } },
        document: { querySelector: () => element, activeElement: active }, CSS: { escape: (value) => value },
    });
    vm.runInContext(strip(read('ai_panel.js')) + '\nglobalThis.Panel = JakhAiPanel;', context);
    const panel = new context.Panel();
    panel.setup();
    return { panel, calls, actions, timers, subscriptions };
}

const doneResult = { verdict: 'hold', headline: 'Give the notice by 2026-11-05.', summary: ['A claim.'], unknowns: [], more_findings_count: 0,
    findings: [{ severity: 'critical', category: 'contractual', title: 'Notice due', finding_key: 'k1', suggested_action: 'Give notice', owner_role: 'commercial_manager',
        evidence: [{ id: 'f4', label: 'Notice due', value: '2026-11-05', model: 'jakh.claim', res_id: 7, field: 'notice_due' }], check_ids: ['clm.time_bar'], origin: 'ai' }] };
{
    const queued = { review_id: 9, state: 'queued', finished: false, queue_position: 3, dirty: true,
        checks: [{ id: 'clm.time_bar', result: 'hit', severity: 'critical', label: 'Claim time bar', measured: { days_left: 5 }, evidence: [] },
            { id: 'clm.records', result: 'clear', severity: 'medium', label: 'Records', measured: {} }], glance: { kind: 'form', lines: [] } };
    const done = { ...queued, state: 'done', finished: true, result: doneResult };
    const element = { classList: { added: [], add(name) { this.added.push(name); }, remove() {} }, scrollIntoView() { this.scrolled = true; } };
    const { panel, calls, actions, timers, subscriptions } = loadPanel({ responses: { request_review: [queued], review_status: [queued, done], give_feedback: [true] }, element });
    await panel.openPanel();
    check(() => assert.equal(panel.state.open, true));
    check(() => assert.equal(calls[0][0], 'request_review'));
    check(() => assert.equal(panel.statusLine, 'Checks done. AI review queued: 3 in line.', 'The queue position is shown'));
    check(() => assert.equal(panel.checksSummary, '2 checks: 1 need attention, 1 clear, 0 not evaluable', 'The checks show at once'));
    check(() => assert.equal(panel.state.payload.dirty, true));
    check(() => assert.ok(timers.some(([, ms]) => ms === 3000), 'Polling is the fallback'));
    // The bus says the review changed: the panel refreshes without waiting for the timer.
    await subscriptions['jakh_ai.review']({ review_id: 9, state: 'running' });
    await timers.at(-1)[0]();
    check(() => assert.equal(panel.state.payload.state, 'done'));
    check(() => assert.equal(panel.result.verdict, 'hold'));
    check(() => assert.equal(panel.state.payload.dirty, true, 'The unsaved-changes note stays'));
    // Evidence on the open record highlights the field; on another record it opens that record.
    panel.openEvidence(doneResult.findings[0].evidence[0]);
    check(() => assert.deepEqual(element.classList.added, ['jakh-ai-highlight']));
    check(() => assert.ok(element.scrolled));
    panel.openEvidence({ id: 'r1', label: 'Contract', model: 'jakh.project.contract', res_id: 3, field: '' });
    check(() => assert.deepEqual(plain([actions[0].res_model, actions[0].res_id, actions[0].views[0][1]]), ['jakh.project.contract', 3, 'form']));
    await panel.vote(doneResult.findings[0], 'up');
    check(() => assert.deepEqual(plain(calls.find((call) => call[0] === 'give_feedback')[1]), [9, 'k1', 'up']));
    await panel.copy();
    const copied = calls.find((call) => call[0] === 'clipboard')[1];
    check(() => assert.ok(copied.includes('Give the notice by 2026-11-05.') && copied.includes('https://erp.example/odoo/claims/7')));
    panel.close();
    check(() => assert.equal(panel.state.open, false));
}
{
    // Keyboard: focus moves to the panel heading on open, Escape closes, focus returns where it was.
    const heading = { focused: false, focus() { this.focused = true; } };
    const opener = { focused: false, focus() { this.focused = true; } };
    const done = { review_id: 3, state: 'done', finished: true, checks: [], result: { ...doneResult, headline_unverified: true, unknowns_unverified: true } };
    const { panel, timers } = loadPanel({ responses: { request_review: [done] }, element: heading, active: opener, small: true });
    await panel.openPanel();
    timers.filter(([, ms]) => ms === 0).forEach(([fn]) => fn());
    check(() => assert.equal(heading.focused, true, 'Focus moves into the panel'));
    check(() => assert.equal(panel.isNarrow, true, 'Full screen on a phone: a modal dialog'));
    let stopped = false;
    panel.onKeydown({ key: 'Escape', stopPropagation: () => { stopped = true; } });
    check(() => assert.equal(panel.state.open, false, 'Escape closes the panel'));
    check(() => assert.ok(stopped && opener.focused, 'Escape stays in the panel and focus returns to where it was'));
}
{
    // Consent: the disclosure shows, "I understand" records it and runs the review again; "Not now" keeps checks only.
    const checksOnly = { review_id: 4, state: 'checks_only', finished: true, checks: [], reason_text: 'Read and accept the notice' };
    const { panel, calls } = loadPanel({ responses: { request_review: [checksOnly, checksOnly], accept_disclosure: [{ mode: 'full', consent_required: false }] } });
    await panel.openPanel();
    panel.state.ui = { consent_required: true, disclosure: { version: 'v1', text: 'Notice' } };
    check(() => assert.equal(panel.showDisclosure, true));
    panel.declineDisclosure();
    check(() => assert.equal(panel.showDisclosure, false));
    panel.state.ui = { consent_required: true, disclosure: { version: 'v1', text: 'Notice' } };
    await panel.acceptDisclosure();
    check(() => assert.deepEqual(calls.filter((call) => call[0] !== 'clipboard').map((call) => call[0]), ['request_review', 'accept_disclosure', 'request_review']));
    check(() => assert.equal(panel.statusLine, 'Read and accept the notice'));
}
{
    const { panel } = loadPanel({ responses: { request_review: [] }, lang: 'ar_001' });
    check(() => assert.equal(panel.dir, 'rtl'));
}
{
    // Copied text: checks only is not called AI-generated; an AI answer is.
    const { panel } = loadPanel({ responses: { request_review: [] } });
    panel.state.payload = { review_id: 5, state: 'checks_only', finished: true, title: 'QA', checks: [] };
    check(() => assert.match(panel.plainText(), /JAKH's fixed checks, from what your role can see\./));
    check(() => assert.doesNotMatch(panel.plainText(), /AI-generated/));
    panel.state.payload = { review_id: 6, state: 'done', finished: true, title: 'QA', checks: [],
                            result: { headline: 'H', summary: [], findings: [], unknowns: [] } };
    check(() => assert.match(panel.plainText(), /AI-generated from what your role can see\./));
}

// ---------------------------------------------------------------- templates and styles
const panelXml = read('ai_panel.xml');
const buttonXml = read('ai_button.xml');
const scss = read('ai_panel.scss');
check(() => assert.match(panelXml, /role="status" aria-live="polite"/));
check(() => assert.match(panelXml, /t-att-dir="this\.dir"/));
check(() => assert.ok((panelXml.match(/dir="auto"/g) || []).length >= 15, 'Free text is dir="auto"'));
check(() => assert.ok((panelXml.match(/<bdi /g) || []).length >= 8, 'Numbers, codes and amounts are isolated'));
check(() => assert.match(panelXml, /This review uses the saved record\. Your unsaved changes are not included\./));
check(() => assert.match(panelXml, /AI never approves, posts, pays or changes anything\./));
// Checks-only mode (no AI answer) is never labelled AI-generated, in the panel or in the copied text.
check(() => assert.match(panelXml, /<footer t-if="this\.result" class="jakh-ai-foot" dir="auto">AI-generated/));
check(() => assert.match(panelXml, /<footer t-else="" class="jakh-ai-foot" dir="auto">JAKH's fixed checks, from what your role can see\./));
check(() => assert.match(panelXml, /role="dialog"/));
check(() => assert.match(buttonXml, /t-att-aria-keyshortcuts="this\.keys\.aria"/));
check(() => assert.match(panelXml, /t-att-role="this\.isNarrow \? 'dialog' : 'complementary'"/));
check(() => assert.match(panelXml, /t-on-keydown="\(ev\) => this\.onKeydown\(ev\)"/));
check(() => assert.match(panelXml, /id="jakh-ai-title" tabindex="-1"/));
check(() => assert.match(panelXml, /this\.result\.headline_unverified/), 'The headline flag is shown');
check(() => assert.match(panelXml, /this\.result\.unknowns_unverified/), 'The unknowns flag is shown');
check(() => assert.doesNotMatch(scss, /box-shadow: -\d/), 'No one-sided shadow that falls off-screen in RTL');
check(() => assert.match(scss, /width: 420px/));
check(() => assert.match(scss, /@media \(max-width: 767\.98px\)[\s\S]*width: 100vw/));
check(() => assert.match(scss, /inset-inline-end: 0/), 'RTL-safe placement');
check(() => assert.doesNotMatch(panelXml + buttonXml, /t-esc|t-raw|t-model=/), 'Owl 3: t-out only, no t-model');
check(() => assert.doesNotMatch(read('ai_panel.js') + read('ai_button.js') + read('ai_key.js'), /static props\s*=/), 'Owl 3: useProps, never static props');

// ---------------------------------------------------------------- every view type publishes
const patches = read('ai_view_patches.js');
const lazyPatches = read('ai_view_patches_lazy.js');
const patched = new Set([...(patches + lazyPatches).matchAll(/^\s+(\w+): \w+Controller,$/gm)].map((match) => match[1]));
// Graph, pivot, activity and hierarchy load in web.assets_backend_lazy: importing them from the main
// bundle leaves the patch module with unmet dependencies (found in the browser on 31 October 2026).
const manifest = fs.readFileSync(new URL('../addons/jakh_ai/__manifest__.py', import.meta.url), 'utf8');
check(() => assert.match(manifest, /'web\.assets_backend_lazy': \[[\s\S]*ai_view_patches_lazy\.js/));
check(() => assert.doesNotMatch(manifest.split("'web.assets_backend_lazy'")[0], /ai_view_patches_lazy/));
for (const lazy of ['graph_controller', 'pivot_controller', 'activity_controller', 'hierarchy_controller']) {
    check(() => assert.ok(!patches.includes(lazy) && lazyPatches.includes(lazy), `${lazy} is patched from the lazy bundle only`));
}
for (const type of ['form', 'list', 'kanban', 'pivot', 'graph', 'calendar', 'hierarchy', 'activity']) {
    check(() => assert.ok(patched.has(type), `${type} controllers publish their screen`));
}
const source = process.env.JAKH_NATIVE_SOURCE;
if (source) {
    // Base view types the installed apps register: each needs a patched controller.
    const base = new Set();
    for (const addon of ['web', 'mail', 'web_hierarchy']) {
        const walk = (dir) => {
            for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
                const full = path.join(dir, entry.name);
                if (entry.isDirectory() && !['tests', 'lib'].includes(entry.name)) {
                    walk(full);
                } else if (entry.name.endsWith('.js')) {
                    for (const match of fs.readFileSync(full, 'utf8').matchAll(/(?:viewRegistry|category\("views"\))\.add\("([a-z]+)"/g)) {
                        base.add(match[1]);
                    }
                }
            }
        };
        const dir = path.join(source, 'odoo/addons', addon, 'static/src');
        if (fs.existsSync(dir)) {
            walk(dir);
        }
    }
    check(() => assert.ok(base.size >= 6, 'Engine view registrations found'));
    for (const type of base) {
        check(() => assert.ok(patched.has(type), `View type ${type} is registered by the engine but not patched`));
    }
}
check(() => assert.match(read('ai_client_patches.js'), /JakhDashboard[\s\S]*period: this\.state\.period/));

// ---------------------------------------------------------------- the key never stays in the page
const key = read('ai_key.js');
check(() => assert.match(key, /"jakh\.ai\.admin", "set_key"/));
check(() => assert.match(key, /this\.value = "";/));
check(() => assert.match(read('ai_key.xml'), /type="password"[\s\S]*autocomplete="off"/));
check(() => assert.doesNotMatch(read('ai_key.xml'), /t-att-value|t-out="this\.value"/), 'The key is never rendered back');

console.log(`AI review frontend: ${assertions} assertions passed (context, button, panel, consent, evidence, RTL, mobile, view patches, key).`);
