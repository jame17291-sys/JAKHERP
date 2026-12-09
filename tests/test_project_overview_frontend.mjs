/** R44 (18 November 2026): red problem numbers, the Projects overview cards and strip, the project page headline and
 * the project manager's dashboard sections: rendering logic, exercised with native-boundary stubs. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { withReorder } from "./reorder_context.mjs";

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const strip = (source) => source.replace(/^import .*;\n/gm, '').replace(/export /g, '');
const translate = (text, ...args) => {
    if (args.length === 1 && args[0] && typeof args[0] === 'object') {
        return text.replace(/%\((\w+)\)s/g, (_match, key) => String(args[0][key]));
    }
    return args.reduce((value, arg) => value.replace('%s', arg), text);
};
const data = (value) => JSON.parse(JSON.stringify(value));

// ------------------------------------------------------------------ problem number and chart (jakh_core)
const core = { Component: class {}, t: new Proxy({}, { get: () => () => ({ optional: () => ({}) }) }), useProps: () => ({}),
    _t: translate, user: { context: { lang: 'en_US' } }, useChart: () => ({}), Intl };
vm.createContext(core);
vm.runInContext(strip(read('../addons/jakh_core/static/src/problem_number.js')) + '\nthis.problemLabel = problemLabel; this.Problem = JakhProblemNumber;', core);
vm.runInContext(strip(read('../addons/jakh_core/static/src/chart.js')) + '\nthis.chartConfig = chartConfig; this.formatChartValue = formatChartValue; this.COLORS = JAKH_COLORS;', core);
const reason = { rule: 'overrun', reason: 'Forecast is AED 1,127,000.00 above budget' };
assert.equal(core.problemLabel('AED 17,227,000.00', null), 'AED 17,227,000.00', 'A figure without a problem reads as itself');
assert.equal(core.problemLabel('AED 17,227,000.00', reason),
    'AED 17,227,000.00. Forecast is AED 1,127,000.00 above budget. Open the explanation.', 'Not colour alone: the reason is spoken');
const number = new core.Problem();
let explained;
number.props = { text: '0.82', problem: { rule: 'spi', reason: 'SPI 0.82: behind the planned schedule' }, onOpen: (problem) => { explained = problem; } };
let stopped = false;
number.open({ stopPropagation() { stopped = true; } });
assert.equal(explained.rule, 'spi');
assert.ok(stopped, 'A red number inside a card never also opens the card');
number.props = { text: 'Not enough data', muted: true, onOpen: () => { throw new Error('never opened'); } };
number.open({ stopPropagation() {} });
const bars = core.chartConfig({ kind: 'bar', labels: ['2026-10', '2026-11'], currency: 'AED', series: [
    { label: 'Certified revenue', values: [100, null] }, { label: 'Approved cash-in forecast', values: [null, 250], color: core.COLORS.orange }] });
assert.equal(bars.type, 'bar');
assert.deepEqual(data(bars.data.datasets.map((set) => set.data)), [[100, null], [null, 250]], 'Missing values stay gaps, never 0');
assert.equal(bars.data.datasets[0].backgroundColor, core.COLORS.teal);
assert.equal(bars.data.datasets[1].backgroundColor, core.COLORS.orange);
assert.equal(bars.options.scales.x.reverse, false);
core.user.context.lang = 'ar_001';
const rtl = core.chartConfig({ kind: 'bar', horizontal: true, labels: ['A'], series: [{ label: 'Open pipeline', values: [5] }], currency: 'AED' });
assert.equal(rtl.options.indexAxis, 'y');
assert.equal(rtl.options.scales.x.reverse, true, 'Arabic charts read right to left');
assert.equal(rtl.options.plugins.legend.rtl, true);
const donut = core.chartConfig({ kind: 'doughnut', labels: ['On track', 'Over budget'], unit: 'count',
    series: [{ label: 'Projects', values: [2, 3], colors: [core.COLORS.teal, core.COLORS.red] }] });
assert.equal(donut.options.scales, undefined);
assert.deepEqual(data(donut.data.datasets[0].backgroundColor), [core.COLORS.teal, core.COLORS.red]);
core.user.context.lang = 'en_US';
assert.equal(core.formatChartValue(1250000, 'currency', 'AED').replace(/\s/g, ' '), 'AED 1.3M');
assert.equal(core.formatChartValue(null, 'currency', 'AED'), '');

// ------------------------------------------------------------------ Projects overview (jakh_operations)
const registered = new Map();
const views = new Map();
const overview = { Component: class {}, KanbanRenderer: class { static components = {}; }, kanbanView: { type: 'kanban' },
    JakhProblemNumber: class {}, t: new Proxy({}, { get: () => () => ({ optional: () => ({}) }) }), useProps: () => ({}),
    proxy: (value) => value, onWillStart() {}, onWillUpdateProps(callback) { overview.updated = callback; }, useService() { return {}; },
    _t: translate, user: { context: { lang: 'en_US' } }, Intl, JSON,
    registry: { category: (name) => ({ add: (key, value) => (name === 'views' ? views : registered).set(key, value) }) } };
vm.createContext(overview);
vm.runInContext(strip(read('../addons/jakh_operations/static/src/project_overview.js')) + `
this.money = overviewMoney; this.percent = overviewPercent; this.index = overviewIndex; this.width = barWidth;
this.hidden = hiddenKindLabel; this.bars = cardBars; this.Card = JakhProjectOverviewCard; this.Strip = JakhProjectOverviewStrip;
this.Renderer = JakhProjectOverviewRenderer;`, overview);
assert.equal(registered.get('jakh_project_overview_card').component, overview.Card, 'The card is a view widget');
assert.equal(views.get('jakh_project_overview_kanban').Renderer, overview.Renderer, 'The kanban keeps the native view, with the strip');
assert.equal(views.get('jakh_project_overview_kanban').type, 'kanban');
assert.ok(overview.Renderer.components.JakhProjectOverviewStrip);
assert.equal(overview.money(17227000, 'AED').replace(/\s/g, ' '), 'AED 17.23M');
assert.equal(overview.money(1150, 'AED').replace(/\s/g, ' '), 'AED 1,150');
assert.equal(overview.money(null, 'AED'), 'Not enough data');
assert.equal(overview.percent(73.47), '73.5%');
assert.equal(overview.percent(undefined), 'Not enough data');
assert.equal(overview.index(0.82), '0.82');
assert.equal(overview.width(null), 0);
assert.equal(overview.width(-5), 0);
assert.equal(overview.width(140), 100, 'A bar never overflows its track; the number stays exact');
assert.equal(overview.hidden('template'), 'Template');
assert.equal(overview.hidden('demo'), 'Demonstration only');
assert.equal(overview.hidden(false), '');
const harbour = { currency: 'AED', physical_percent: 73.47, financial_percent: 73.92, billing_percent: 70.1, figures: true,
    health: { status: 'over_budget', problems: {
        forecast_final_cost: { rule: 'overrun', reason: 'Forecast is AED 1,127,000.00 above budget' },
        cost_performance_index: { rule: 'cpi', reason: 'CPI 0.93: less value earned than cost spent' },
        schedule_performance_index: { rule: 'spi', reason: 'SPI 0.82: behind the planned schedule' } } } };
assert.deepEqual(data(overview.bars(harbour).map((bar) => [bar.key, bar.value, bar.problem])),
    [['physical', 73.47, null], ['certified', 73.92, null], ['billed', 70.1, null]]);
const lagging = { ...harbour, health: { status: 'at_risk', problems: { financial_percent: { rule: 'certification_lag', reason: 'Certified progress is 12.0 points behind physical progress' } } } };
assert.equal(overview.bars(lagging)[1].problem.rule, 'certification_lag', 'Only the certified bar carries the lag');
const card = new overview.Card();
card.props = { record: { resId: 41, data: { display_name: 'Harbour Logistics Warehouse', jakh_overview_card: harbour } } };
assert.equal(card.problem('forecast_final_cost').rule, 'overrun');
assert.equal(card.problem('forecast_margin'), null, 'A figure no rule flags is never red');
assert.equal(card.name, 'Harbour Logistics Warehouse');
let called;
card.orm = { call: async (...args) => { called = args; return { type: 'ir.actions.act_window', res_model: 'jakh.project.control.report.line' }; } };
card.action = { doAction: async (action) => { called.push(action); } };
await card.openProblem({ rule: 'spi' });
assert.deepEqual(data(called.slice(0, 3)), ['project.project', 'action_jakh_open_problem', [[41], 'spi']]);
let opened; let cancelled = false;
card.action = { doAction: (action) => { opened = action; } };
card.openExceptions({ stopPropagation() { cancelled = true; } });
assert.ok(cancelled);
assert.equal(opened.res_model, 'jakh.project.threshold.alert');
assert.deepEqual(data(opened.domain), [['project_id', '=', 41], ['state', 'in', ['open', 'escalated']]]);
const empty = new overview.Card();
empty.props = { record: { resId: 7, data: { display_name: 'Internal', jakh_overview_card: { figures: false, hidden_kind: 'internal' } } } };
assert.equal(empty.problem('forecast_final_cost'), null, 'Without figure access nothing is red');
// The strip reloads only when the search changes, and never shows an older answer.
const strip_ = new overview.Strip();
strip_.props = { domain: [['jakh_overview_hidden', '=', false]] };
const requests = [];
strip_.orm = { call: (model, method, args, kwargs) => new Promise((resolve) => requests.push({ model, method, kwargs, resolve })) };
strip_.state = { loading: true, error: false, data: null };
const first = strip_.load(strip_.props.domain);
const second = strip_.load([]);
requests[1].resolve({ project_count: 11 }); await second;
requests[0].resolve({ project_count: 8 }); await first;
assert.equal(strip_.state.data.project_count, 11);
assert.equal(requests[0].method, 'get_jakh_overview_summary');
assert.deepEqual(data(requests[0].kwargs.domain), [['jakh_overview_hidden', '=', false]]);
assert.equal(strip_.tileText({ unit: 'count', value: 3 }, 'AED'), '3');
assert.equal(strip_.tileProblem({ problem: true, value: 3 }).reason, '3 projects are at risk or over budget');
assert.equal(strip_.tileProblem({ problem: false, value: 0 }), null);

// ------------------------------------------------------------------ project page headline (jakh_operations)
const page = { Component: class {}, onWillStart() {}, proxy: (value) => value, useProps: () => ({}), registry: { category: () => ({ add() {} }) },
    useService() {}, standardActionServiceProps: {}, localization: { code: 'en_US' }, _t: translate, Intl,
    JakhProblemNumber: class {}, JakhChart: class {}, JAKH_COLORS: { teal: '#146e65', orange: '#d97706', red: '#b42318', slate: '#64748b' } };
vm.createContext(page); withReorder(page);
vm.runInContext(strip(read('../addons/jakh_operations/static/src/project_workspace.js')) + '\nthis.headline = projectHeadline; this.View = ProjectWorkspace;', page);
const sentence = (cost, schedule, extra = {}) => page.headline({ project: 'Harbour Logistics Warehouse', cost, schedule, overrun: 1127000, spi: 0.82, ...extra }, 'AED').replace(/\s/g, ' ');
assert.equal(sentence('over', 'behind'), 'Harbour Logistics Warehouse is AED 1.13M over budget and behind schedule (SPI 0.82).');
assert.equal(sentence('within', 'on_track', { overrun: null, spi: 1 }), 'Harbour Logistics Warehouse is within its revised budget and on schedule (SPI 1.00).');
assert.match(sentence('no_budget', 'unknown', { overrun: null, spi: null }), /no positive revised budget or approved progress/);
for (const cost of ['over', 'within', 'no_budget']) {
    for (const schedule of ['behind', 'on_track', 'unknown']) {
        assert.ok(!/undefined|AI/.test(sentence(cost, schedule)), `${cost}/${schedule} is a complete rule-based sentence`);
    }
}
const view = new page.View();
view.state.data = { currency: 'AED', currency_digits: 2, page: {
    headline: { project: 'Harbour Logistics Warehouse', cost: 'over', schedule: 'behind', overrun: 1127000, spi: 0.82 },
    health: { status: 'over_budget', problems: { forecast_final_cost: { rule: 'overrun', reason: 'Forecast is AED 1,127,000.00 above budget' },
        cost_performance_index: { rule: 'cpi', reason: 'CPI 0.93: less value earned than cost spent' },
        schedule_performance_index: { rule: 'spi', reason: 'SPI 0.82: behind the planned schedule' } } },
    progress_billing: Array.from({ length: 11 }, (_value, index) => ({ id: index, value: 100 - index, percent: index * 10 })),
    cost_types: { rows: [{ key: 'labour', label: 'Labour', amount: 5 }, { key: 'material', label: 'Material', amount: 7 }], total: 12 },
    wip: [{ revised_budget: 10, forecast_final_cost: 12 }, { revised_budget: 5, forecast_final_cost: 5 }] } };
assert.deepEqual(data(view.otherProblems.map((problem) => problem.rule)), ['cpi'], 'The headline already says over budget and behind schedule');
assert.equal(view.billingLines.length, 8, 'The top lines first');
assert.equal(view.moreBillingLines, 3);
assert.equal(view.linesToggleLabel, 'Show all 11 lines');
view.toggleLines();
assert.equal(view.billingLines.length, 11);
assert.equal(view.wipTotal('revised_budget'), 15);
assert.equal(view.barWidth(130), 100);
assert.equal(view.percent(null), 'Not enough data');
const costs = view.costSpec();
assert.equal(costs.kind, 'doughnut');
assert.deepEqual(data(costs.series[0].values), [5, 7]);
assert.equal(costs.series[0].colors[0], '#146e65');
let problemCall;
view.projectId = 41;
view.orm = { call: async (...args) => { problemCall = args; return { type: 'ir.actions.act_window' }; } };
view.action = { doAction: async () => {} };
await view.openLink({ key: 'cvr', rule: 'cvr' });
assert.deepEqual(data(problemCall), ['jakh.construction.control', 'action_open_problem', [41, 'cvr']]);

// ------------------------------------------------------------------ dashboard: red cells and project manager sections
const dash = { Component: class {}, proxy: (value) => value, useProps: () => ({}), standardActionServiceProps: {}, onMounted() {},
    useService() { return {}; }, getModuleEntries: () => [], getFirstActionMenu: () => null, registry: { category: () => ({ add() {} }) },
    user: { context: { lang: 'en_US' } }, _t: translate, makeContext: (values) => Object.assign({}, ...values), rpc: async () => ({}),
    JakhProblemNumber: class {}, JakhChart: class {}, JAKH_COLORS: { teal: '#146e65', orange: '#d97706', red: '#b42318', slate: '#64748b' }, Intl };
vm.createContext(dash); withReorder(dash);
vm.runInContext(strip(read('../addons/jakh_core/static/src/dashboard.js')) + '\nthis.Dashboard = JakhDashboard;', dash);
const dashboard = new dash.Dashboard();
const row = { id: 41, health: { problems: { forecast_final_cost: { rule: 'overrun', reason: 'r' } } } };
assert.equal(dashboard.projectProblem(row, 'forecast_final_cost').rule, 'overrun');
assert.equal(dashboard.projectProblem(row, 'forecast_margin'), null);
assert.equal(dashboard.projectProblem({ id: 2 }, 'forecast_final_cost'), null, 'A row without health is never red');
let request;
dashboard.orm = { call: async (...args) => { request = args; return { type: 'ir.actions.act_window' }; } };
dashboard.action = { doAction: async () => {} };
await dashboard.openProblem(row, { company_id: 2 }, { rule: 'overrun' });
assert.equal(request[1], 'action_open_problem');
assert.deepEqual(data(request[2]), [41, 'overrun']);
assert.deepEqual(data(request[3].context.allowed_company_ids), [2], 'The explanation opens in the project company');
assert.deepEqual(data(dashboard.defaultSections({ kpis: [] })), ['kpis', 'gauges', 'chart', 'reminders', 'reports'], 'Other positions keep their sections');
const pm = { attention: { items: [], projects: [] }, health: false, outlook: false, bids: false, pipeline: false };
assert.deepEqual(data(dashboard.defaultSections(pm)),
    ['attention', 'reminders', 'kpis', 'health', 'pipeline', 'outlook', 'bids', 'gauges', 'chart', 'reports']);
assert.deepEqual(data(dashboard.sectionOrder({ ...pm, layout: { order: ['outlook'] } })).slice(0, 2), ['outlook', 'attention']);
const health = dashboard.healthSpec({ rows: [{ key: 'on_track', label: 'On track', count: 2 }, { key: 'at_risk', label: 'At risk', count: 0 },
    { key: 'over_budget', label: 'Over budget', count: 3 }, { key: 'not_enough_data', label: 'Not enough data', count: 1 }] });
assert.deepEqual(data(health.labels), ['On track', 'Over budget', 'Not enough data'], 'Empty statuses are not drawn');
assert.deepEqual(data(health.series[0].colors), ['#146e65', '#b42318', '#c3ccd0'], 'Red only for over budget; not enough data is muted');
const outlook = dashboard.outlookSpec({ months: [{ label: '2026-11', certified: 10, forecast: 4 }, { label: '2026-12', certified: null, forecast: 9 }] }, 'AED');
assert.deepEqual(data(outlook.series.map((series) => series.values)), [[10, null], [4, 9]]);
assert.equal(dashboard.winRate({ win_rate: null }), 'Not enough data');
assert.equal(dashboard.statusClass('at_risk'), 'jakh-status jakh-status-at_risk');
const xml = read('../addons/jakh_core/static/src/dashboard.xml');
assert.ok(!xml.includes('missing approved progress is Undefined'), 'The footer says what the cells say since R43');
assert.ok(xml.includes('shows Not enough data'));
assert.ok(/<th scope="row" t-out="project.name"\/>/.test(xml), 'The project name stays a plain heading, never red');
console.log('R44 red problem numbers, Projects overview, project page and project manager sections passed.');
