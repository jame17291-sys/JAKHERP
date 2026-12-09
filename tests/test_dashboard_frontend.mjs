/** Exercise actual dashboard drill-down with native-boundary spies. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { withReorder } from "./reorder_context.mjs";
const source = fs.readFileSync(new URL('../addons/jakh_core/static/src/dashboard.js', import.meta.url), 'utf8');
let opened;
let mountedCallback;
let serviceMap = {};
const context = vm.createContext({
    Component: class {}, proxy: (value) => value, useProps: () => ({}), standardActionServiceProps: {},
    onMounted(callback) { mountedCallback = callback; },
    useService(name) { return serviceMap[name]; },
    getModuleEntries: (menu) => menu.entries,
    JakhProblemNumber: class {}, JakhChart: class {}, JAKH_COLORS: { teal: '#146e65', orange: '#d97706', red: '#b42318', slate: '#64748b' },
    getFirstActionMenu: (entry) => entry.childrenTree?.[0],
    registry: { category: () => ({ add() {} }) },
    user: { context: { uid: 17, lang: 'en_US' } }, _t: (value) => value,
    makeContext: (values) => Object.assign({}, ...values),
    rpc: async () => ({ name: 'Invoices', help: '<p>Sample guidance</p>', domain: [], useSampleModel: true,
        context: { search_default_draft: 1, default_move_type: 'out_invoice' } }),
});
withReorder(context);
vm.runInContext(source.replace(/^import .*;\n/gm, '').replace('export class', 'class') + '\nglobalThis.Dashboard = JakhDashboard;', context);
const dashboard = new context.Dashboard();
dashboard.action = { doAction: async (action) => { opened = action; } };
const domain = [['state', '=', 'posted'], ['company_id', 'in', [1]], ['move_type', '=', 'out_invoice']];
await dashboard.openCard({ action: 'account.action_move_out_invoice_type', domain, label: 'Overdue customer invoices' });
assert.equal(opened.useSampleModel, false);
assert.equal(opened.name, 'Overdue customer invoices');
assert.equal(opened.domain, domain);
assert.equal(opened.context.search_disable_custom_filters, true);
assert.equal('search_default_draft' in opened.context, false);
assert.equal(opened.context.default_move_type, 'out_invoice');
assert.equal(opened.help, 'No records match this indicator for your selected companies.');
assert.match(dashboard.formatAmount(250, 'AED'), /250/);
assert.equal(dashboard.formatIndex(null, true), 'Not enough data');
assert.equal(dashboard.formatIndex(60, true), '60%');
assert.equal(dashboard.formatIndex(0.375), '0.375');
let reportRequest;
const generatedReport = { type: 'ir.actions.act_window', res_model: 'jakh.construction.report',
    res_id: 912, name: 'Construction control · Project 81', views: [[false, 'form']] };
dashboard.orm = { call: async (model, method, args, kwargs) => {
    reportRequest = { model, method, args, kwargs };
    return generatedReport;
} };
await dashboard.openConstruction({ id: 81 }, { company_id: 4 });
assert.equal(reportRequest.model, 'jakh.construction.report');
assert.equal(reportRequest.method, 'action_open_for_project');
assert.deepEqual(Array.from(reportRequest.args), [81]);
assert.deepEqual(Array.from(reportRequest.kwargs.context.allowed_company_ids), [4]);
assert.equal(reportRequest.kwargs.context.lang, 'en_US');
assert.equal(opened, generatedReport, 'open the populated native report returned by the permission-checked server action');
dashboard.orm.call = async () => { throw new Error('Report access denied'); };
await assert.rejects(dashboard.openConstruction({ id: 82 }, { company_id: 5 }), /Report access denied/);
assert.equal(opened, generatedReport, 'a failed generation must not navigate to an empty or fabricated report');
context.user.context.lang = 'ar_001';
assert.match(dashboard.formatAmount(250, 'AED'), /د\.إ\./);
assert.equal(dashboard.formatIndex(null), 'Not enough data');
// First render must not wait for the potentially slow dashboard RPC.
let resolveOverview;
let overviewCalls = 0;
let selectedModule;
const overview = { cards: [], companies: ['Synthetic company'], portfolio: [] };
const child = { id: 22, name: 'Opportunities' };
serviceMap = {
    orm: { call(model, method, args) {
        overviewCalls += 1;
        assert.equal(model, 'jakh.dashboard');
        assert.equal(method, 'get_data');
        assert.equal(args.length, 0);
        return new Promise((resolve) => { resolveOverview = resolve; });
    } },
    action: {},
    menu: { entries: [
        { id: 1, xmlid: 'jakh_core.menu_construction', name: 'My Work', childrenTree: [{ id: 11 }] },
        { id: 2, xmlid: 'jakh_core.menu_crm', name: 'CRM', childrenTree: [child] },
    ], selectMenu(destination) { selectedModule = destination; } },
};
const loadingDashboard = new context.Dashboard();
loadingDashboard.setup();
assert.equal(overviewCalls, 0, 'setup must allow the first render without starting a blocking hook');
assert.equal(typeof mountedCallback, 'function');
assert.equal(loadingDashboard.modules.length, 1, 'permission-derived modules are available before the overview');
assert.equal(mountedCallback(), undefined, 'mount hook must not return the overview promise');
assert.equal(overviewCalls, 1);
assert.equal(loadingDashboard.state.loading, true);
assert.equal(loadingDashboard.state.showModules, false, 'project controls are visible before the duplicate shortcut directory');
loadingDashboard.toggleModules();
assert.equal(loadingDashboard.state.showModules, true, 'shortcuts can expand while the overview request is unresolved');
loadingDashboard.openModule(loadingDashboard.modules[0]);
assert.equal(selectedModule, child, 'navigation works while the overview request is unresolved');
loadingDashboard.toggleModules();
assert.equal(loadingDashboard.state.showModules, false, 'shortcuts can collapse without changing navigation or summaries');
resolveOverview(overview);
await new Promise(setImmediate);
assert.equal(loadingDashboard.state.loading, false);
assert.equal(loadingDashboard.state.data, overview);

serviceMap.orm = { call: async () => { throw new Error('Synthetic request failed'); } };
const failedDashboard = new context.Dashboard();
failedDashboard.setup();
mountedCallback();
await new Promise(setImmediate);
assert.equal(failedDashboard.state.loading, false);
assert.equal(failedDashboard.state.error, 'Synthetic request failed');
assert.equal(failedDashboard.modules.length, 1, 'an overview error must not prevent module navigation');
// Per-company project paging keeps totals server-side and rejects stale or invalid pages.
const calls = [];
const pager = new context.Dashboard();
pager.orm = { call: async (...args) => { calls.push(args); return { cards: [], companies: [], portfolio: [] }; } };
pager.state.loading = false;
const company = { company_id: 4, offset: 0, limit: 20, has_previous: false, has_next: true };
await pager.pageProjects(company, 1);
assert.equal(pager.state.projectOffsets['4'], 20);
assert.equal(calls.at(-1)[3].project_offsets['4'], 20);
assert.equal(calls.at(-1)[3].project_limit, 20);
await pager.pageProjects({ company_id: 5, offset: 20, limit: 20, has_previous: true, has_next: false }, -1);
assert.equal(pager.state.projectOffsets['5'], 0);
assert.equal(pager.state.projectOffsets['4'], 20);
const previousCount = calls.length;
await pager.pageProjects(company, -1);
await pager.pageProjects(company, 2);
pager.state.loading = true;
await pager.pageProjects(company, 1);
assert.equal(calls.length, previousCount, 'Reject unavailable pages, invalid directions and repeated clicks while loading');
pager.state.loading = false;
const pending = [];
pager.orm.call = () => new Promise((resolve) => pending.push(resolve));
const older = pager.refresh();
const newer = pager.refresh();
pending[1]({ cards: [{ label: 'Current page' }], companies: [], portfolio: [] });
await newer;
pending[0]({ cards: [{ label: 'Stale page' }], companies: [], portfolio: [] });
await older;
assert.equal(pager.state.data.cards[0].label, 'Current page');
// Switching the period reloads only the role centre; cards and the portfolio are kept, not recalculated.
const periodCalls = [];
const periods = new context.Dashboard();
periods.state.loading = false;
periods.state.data = { cards: [{ label: 'Kept card' }], companies: ['Demo'], portfolio: [{ company: 'Demo', projects: [{ id: 3 }] }],
    role_centre: { family: 'finance_exec', period: 'month' } };
periods.orm = { call: async (...args) => { periodCalls.push(args); return { family: 'finance_exec', period: args[3].period }; } };
await periods.setPeriod('year');
assert.deepEqual(periodCalls.map((call) => call.slice(0, 2)), [['jakh.dashboard', 'get_role_centre']]);
assert.equal(periodCalls[0][3].period, 'year');
assert.equal(periods.state.data.role_centre.period, 'year');
assert.equal(periods.state.data.cards[0].label, 'Kept card');
assert.equal(periods.state.data.portfolio[0].projects[0].id, 3);
assert.equal(periods.state.loading, false);
await periods.setPeriod('year');
assert.equal(periodCalls.length, 1, 'the same period is not reloaded');
const periodPending = [];
periods.orm.call = () => new Promise((resolve) => periodPending.push(resolve));
const quarter = periods.setPeriod('quarter');
const fullReload = periods.refresh();
periodPending[1]({ cards: [{ label: 'Full reload' }], companies: [], portfolio: [], role_centre: { period: 'quarter' } });
await fullReload;
periodPending[0]({ family: 'finance_exec', period: 'stale' });
await quarter;
assert.equal(periods.state.data.cards[0].label, 'Full reload', 'a stale period response never overwrites a newer reload');
assert.equal(periods.state.data.role_centre.period, 'quarter');
periods.orm.call = async () => { throw new Error('Role centre failed'); };
await periods.setPeriod('month');
assert.equal(periods.state.error, 'Role centre failed');
assert.equal(periods.state.data.cards[0].label, 'Full reload', 'a failed period switch keeps the loaded dashboard');
// The first load asks for no period: the server opens on the database's default (the last twelve months on a
// demonstration database, 18 November 2026) and the period buttons follow its answer; a chosen period is kept.
const defaults = new context.Dashboard();
const defaultCalls = [];
defaults.orm = { call: async (...args) => { defaultCalls.push(args); return { cards: [], companies: [], portfolio: [],
    role_centre: { family: 'projects', period: { key: 'twelve_months' } } }; } };
assert.equal(defaults.state.period, null);
assert.equal(defaults.periods.map((period) => period.key).join(), 'month,quarter,year,twelve_months');
assert.equal(defaults.periods.at(-1).label, '12 months');
await defaults.refresh();
assert.equal(defaultCalls[0][3].period, false, 'no period: the database default');
assert.equal(defaults.state.period, 'twelve_months');
defaults.state.loading = false;
await defaults.setPeriod('month');
await defaults.refresh();
assert.equal(defaultCalls.at(-1)[3].period, 'month', 'a refresh keeps the chosen period');
assert.equal(defaults.state.period, 'month');
console.log('Dashboard scope, navigation during pending RPC, mounted loading, error handling, project paging, stale-response and period-only reload and default-period checks passed.');
// Role centre: sparkline geometry, change formatting and report shortcuts.
const points = dashboard.sparkPoints([{ value: 0 }, { value: 50 }, { value: 100 }]).split(' ');
assert.deepEqual(points, ['0.0,26.0', '50.0,14.0', '100.0,2.0']);
assert.equal(dashboard.sparkPoints([]), '');
assert.equal(dashboard.sparkPoints([{ value: -20 }, { value: 20 }]).split(' ').length, 2);
// The current month is still running: solid line for complete months, dashed last segment.
const trend = [{ value: 0 }, { value: 50 }, { value: 100 }];
assert.equal(dashboard.sparkPoints(trend, 'complete'), '0.0,26.0 50.0,14.0');
assert.equal(dashboard.sparkPoints(trend, 'current'), '50.0,14.0 100.0,2.0');
assert.equal(dashboard.sparkPoints([{ value: 5 }], 'current'), '');
const plain = (text) => text.replace(/[\u200e\u200f]/g, '');
assert.equal(plain(dashboard.formatChange(150)), '+150%');
assert.equal(plain(dashboard.formatChange(-12.34)), '-12.3%');
assert.equal(plain(dashboard.formatChange(0)), '0%');
await dashboard.openReport({ action: 'jakh_operations.action_cashflow_report' });
assert.equal(opened, 'jakh_operations.action_cashflow_report');
const data = (value) => JSON.parse(JSON.stringify(value));
// Gauges: half-circle geometry, target state and missing data.
assert.deepEqual(data(dashboard.gaugePoint(0, 100)), [10, 50]);
assert.deepEqual(data(dashboard.gaugePoint(100, 100)), [90, 50]);
assert.deepEqual(data(dashboard.gaugePoint(50, 100)), [50, 10]);
assert.deepEqual(data(dashboard.gaugePoint(500, 100)), [90, 50], 'Values above the maximum stay on the dial');
assert.equal(dashboard.gaugeArc(50, 100), 'M10,50 A40,40 0 0 1 50,10');
assert.equal(dashboard.gaugeState({ value: 1.1, target: 1, good: 'high' }), 'good');
assert.equal(dashboard.gaugeState({ value: 40, target: 20, good: 'low' }), 'bad');
assert.equal(dashboard.gaugeState({ value: null, target: 20, good: 'low' }), 'unknown');
assert.equal(dashboard.formatValue(null, 'percent', 'AED'), 'Not enough data');
assert.equal(plain(dashboard.formatValue(12.345, 'percent', 'AED')), '12.3%');
assert.equal(dashboard.formatValue(0.9876, 'index', 'AED'), '0.99');
assert.equal(dashboard.formatValue(7, 'count', 'AED'), '7');
assert.match(dashboard.formatValue(1500, 'currency', 'AED'), /1,500/);
// Card headlines stay short enough for the card; exact values stay available.
context.user.context.lang = 'en_US';
const flat = (text) => plain(text).replace(/\u00a0/g, ' ');
assert.equal(flat(dashboard.formatHeadline(17968108.75, 'currency', 'AED')), 'AED 17.97M');
assert.equal(flat(dashboard.formatHeadline(945300.4, 'currency', 'AED')), 'AED 945,300');
assert.equal(flat(dashboard.formatHeadline(-1250000, 'currency', 'AED')), '-AED 1.25M');
assert.equal(dashboard.formatHeadline(null, 'currency', 'AED'), 'Not enough data');
assert.equal(plain(dashboard.formatHeadline(12.345, 'percent', 'AED')), '12.3%');
assert.match(dashboard.formatValue(17968108.75, 'currency', 'AED'), /17,968,108\.75/);
context.user.context.lang = 'ar_001';
assert.match(flat(dashboard.formatHeadline(17968108.75, 'currency', 'AED')), /17\.97 مليون د\.إ\./);
// Charts: bars sit on the zero axis, negative values below it; lines span the width.
const bars = dashboard.chartGeometry({ kind: 'bars', series: [{ label: 'A', points: [{ label: 'm1', value: 10 }, { label: 'm2', value: -10 }] }] });
assert.equal(bars.bars.length, 2);
assert.ok(bars.bars[0].y < bars.zero && Math.abs(bars.bars[0].y + bars.bars[0].height - bars.zero) < 0.02);
assert.ok(Math.abs(bars.bars[1].y - bars.zero) < 0.02 && bars.bars[1].height > 0);
const line = dashboard.chartGeometry({ kind: 'line', series: [{ label: 'Cash', points: [{ label: 'w1', value: 5 }, { label: 'w2', value: 15 }, { label: 'w3', value: 10 }] }] });
assert.equal(line.lines[0].split(' ').length, 3);
assert.equal(line.lines[0].split(' ')[2].split(',')[0], '320.0');
assert.deepEqual(data(dashboard.chartRows({ series: [{ label: 'A', points: [{ label: 'x', value: 1 }] }, { label: 'B', points: [{ label: 'x', value: 2 }] }] })),
    [{ label: 'x', values: [1, 2] }]);
// Personalise: order, hide, move, reset and save through the server method only.
const rc = { family: 'finance_exec', layout: { order: ['reminders'], hidden: ['chart'] } };
assert.deepEqual(data(dashboard.sectionOrder(rc)), ['reminders', 'kpis', 'gauges', 'chart', 'reports']);
assert.equal(dashboard.isHidden(rc, 'chart'), true);
dashboard.startPersonalise(rc);
dashboard.toggleSection('chart');
dashboard.toggleSection('reports');
dashboard.moveSection(rc, 'kpis', -1);
assert.deepEqual(data(dashboard.state.draft), { order: ['kpis', 'reminders', 'gauges', 'chart', 'reports'], hidden: ['reports'] });
let saved;
dashboard.orm = { call: async (model, method, args) => { saved = [model, method, args]; return true; } };
await dashboard.savePersonalise(rc);
assert.deepEqual(data(saved), ['jakh.dashboard', 'set_role_centre_layout', ['finance_exec', { order: ['kpis', 'reminders', 'gauges', 'chart', 'reports'], hidden: ['reports'] }]]);
assert.equal(dashboard.state.editing, false);
dashboard.startPersonalise(rc);
dashboard.resetPersonalise();
assert.deepEqual(data(dashboard.state.draft), { order: ['kpis', 'gauges', 'chart', 'reminders', 'reports'], hidden: [] });
dashboard.cancelPersonalise();
console.log('Role centre gauges, charts, formatting and personalisation checks passed.');
