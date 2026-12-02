// R44 Automation Builder and Report Builder (18 November 2026): typed pickers, previews, sharing, rule definitions,
// lifecycle calls and templates. Runs the builders' own code in a VM with a fake ORM.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const root = new URL('../addons/jakh_designer/static/src/', import.meta.url);
const context = vm.createContext({Component: class {}, proxy: value => value, useProps: () => ({}), standardActionServiceProps: {},
    onWillStart() {}, registry: {category: () => ({add() {}})}, _t: value => value, URL, Blob: class {}, document: {}, setTimeout});
vm.runInContext(fs.readFileSync(new URL('layout.js', root), 'utf8').replaceAll('export function', 'function'), context);
const source = fs.readFileSync(new URL('builders.js', root), 'utf8');
vm.runInContext(source.replace(/^import .*;\n/gm, '').replaceAll('export class', 'class')
    + '\nglobalThis.api={operatorsFor,typedValue,operatorLabel,JakhReportBuilder,JakhAutomationBuilder};', context);
const {operatorsFor, typedValue, operatorLabel, JakhReportBuilder, JakhAutomationBuilder} = context.api;
let count = 0;
const ok = (value, message) => { assert.ok(value, message); count += 1; };
const plain = value => value === undefined ? value : JSON.parse(JSON.stringify(value));
const eq = (actual, expected, message) => { assert.deepEqual(plain(actual), expected, message); count += 1; };

// Typed operators and values: never free text where a type is known.
eq([...operatorsFor('boolean')], ['=']);
eq([...operatorsFor('link')], ['=', '!=', 'ilike', 'set', 'not_set']);
ok(!operatorsFor('date').includes('within_days') && operatorsFor('date', true).includes('within_days'), 'Relative days only in rule conditions');
ok(!operatorsFor('monetary').includes('ilike'), 'No "contains" on amounts');
eq(typedValue('integer', '=', '12'), 12);
assert.throws(() => typedValue('integer', '=', '1.5')); count += 1;
assert.throws(() => typedValue('float', '>', 'abc')); count += 1;
eq(typedValue('boolean', '=', ' TRUE '), true);
assert.throws(() => typedValue('boolean', '=', 'yes'), /true or false/); count += 1;
eq(typedValue('link', '=', 7), 7);
assert.throws(() => typedValue('link', '=', 'Marina tower'), /linked record/); count += 1;
eq(typedValue('link', 'ilike', ' Marina '), 'Marina');
eq(typedValue('date', 'within_days', '30'), 30);
assert.throws(() => typedValue('date', 'days_ago', '-1')); count += 1;
eq(typedValue('char', 'set', ''), true);
ok(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/.test(typedValue('datetime', '>', '2026-11-18T09:30')), 'A local date-time is sent as a stored UTC time');
eq(operatorLabel('not_set'), 'Is empty');

// Report Builder: curated palette, column cap, typed filters, preview before saving, sharing, totals text.
const fields = {name: {string: 'Number', type: 'char', offered: true, sortable: true},
    amount_total: {string: 'Total', type: 'monetary', offered: true, sortable: true},
    show_receive_button: {string: 'Show Receive Button', type: 'boolean', offered: false},
    'partner_id.display_name': {string: 'Vendor', type: 'link', relation: 'res.partner', offered: true, sortable: true},
    'project_id.user_id.display_name': {string: 'Project › Project Manager', type: 'link', relation: 'res.users', offered: true, sortable: false}};
const reportCatalog = {models: [{model: 'purchase.order', label: 'Purchase orders', fields}], companies: [{id: 1, name: 'One'}, {id: 2, name: 'Two'}],
    reports: [{id: 9, name: 'Saved', model: 'purchase.order', company_id: 2, company: 'Two', version: 3, shared_with: [5],
        spec: {columns: ['name'], group_by: '', filters: [], order: 'name asc'}}], presets: [{id: 5, name: 'Quantity Surveyor'}], current_company: 2};
const report = new JakhReportBuilder();
let calls = [];
report.orm = {call: async (model, method, args, kwargs) => { calls.push({model, method, args, kwargs}); return method === 'get_report_catalog' ? reportCatalog : {rows: [], groups: [], totals: {}}; }};
report.props = {action: {context: {}}};
await report.load();
eq(report.state.company, '2', 'Opens on the company in use when it is one of the person\'s companies');
ok(!report.offeredFields.some(item => item.key === 'show_receive_button'), 'Technical fields are not offered');
report.state.columns.push('show_receive_button');
ok(report.offeredFields.some(item => item.key === 'show_receive_button'), 'A column a saved report already uses stays visible');
report.state.columns.splice(report.state.columns.indexOf('show_receive_button'), 1);
report.state.columnQuery = 'vend';
eq(report.paletteFields.map(item => item.key), ['partner_id.display_name']);
report.state.columns = Array.from({length: 12}, (_, n) => 'c' + n);
report.toggleColumn('name');
eq(report.state.columns.length, 12, 'At most 12 columns');
report.state.columns = ['name', 'partner_id.display_name', 'project_id.user_id.display_name', 'amount_total'];
eq(report.sortable, ['name', 'partner_id.display_name', 'amount_total'], 'Sorting by stored columns and a direct link only');
report.addFilter();
report.setField(report.state.filters[0], 'partner_id.display_name');
eq(report.inputKind(report.state.filters[0]), 'link');
calls = [];
await report.preview();
eq(calls.map(call => call.method), [], 'An unchosen linked record stops before any call');
ok(/linked record/.test(report.state.error));
report.chooseLink(report.state.filters[0], {id: 4, name: 'Gulf Steel'});
await report.preview();
eq(calls[0].method, 'preview_report', 'An unsaved definition is previewed before saving');
eq(calls[0].args[2].filters[0], {field: 'partner_id.display_name', operator: '=', value: 4, label: 'Gulf Steel'});
report.state.name = 'Orders'; report.changeSource('purchase.order');
eq([report.state.name, report.state.reportId, report.state.filters.length], ['Orders', false, 0], 'Choosing the source keeps the name typed so far');
report.addFilter(); report.chooseLink(report.state.filters[0], {id: 4, name: 'Gulf Steel'});
report.state.selectedId = '9'; report.chooseReport();
eq([report.state.company, report.state.sharedWith.slice()], ['2', [5]]);
calls = [];
await report.preview();
eq(calls[0].method, 'get_report_data', 'A saved, unchanged report previews what exports will contain');
report.toggleShare(5); report.toggleShare(6);
ok(report.state.dirty && !report.canExport, 'A changed definition must be saved before exporting');
calls = [];
await report.save();
eq(calls[0].kwargs, {shared_with: [6]});
eq(report.totalText({amount_total: [{display: '1.000 KWD'}, {display: '5.00 AED'}]}, 'amount_total'), '1.000 KWD · 5.00 AED');
// A person of a shared designation opens the report read-only, with their own rights.
const viewer = new JakhReportBuilder();
calls = [];
viewer.orm = {call: async (model, method, args) => { calls.push({method, args}); return method === 'open_shared_report' ? {id: 9, name: 'Saved', viewer: true} : {rows: []}; }};
viewer.props = {action: {context: {jakh_report_id: 9}}};
await viewer.load();
eq(calls.map(call => call.method), ['open_shared_report'], 'A viewer never loads the builder catalogue');
ok(viewer.canExport);
await viewer.preview();
eq(calls[1].method, 'get_report_data');

// Automation Builder: triggers and actions offered where they work; definitions typed before saving.
const info = {activities: true, notes: true, templates: [{id: 3, name: 'RFQ'}], settable: {priority: {type: 'selection', string: 'Priority', selection: [['0', 'Normal'], ['1', 'Urgent']]},
    user_id: {type: 'many2one', string: 'Buyer', relation: 'res.users'}}, conditions: {name: fields.name}, people: {'project_id.user_id': 'Project › Project Manager'},
    dates: {date_order: 'Order Date'}, watchable: {name: 'Number'}, status_field: 'state', statuses: [{value: 'draft', label: 'RFQ'}],
    tasks: true, submit: false, approval: false, read_only: false};
const flowCatalog = {models: [{model: 'purchase.order', label: 'Purchase orders', fields, automation: info}], companies: [{id: 1, name: 'One'}],
    presets: [{id: 5, name: 'Quantity Surveyor'}], rules: [{id: 11, name: 'R', model: 'purchase.order', company_id: 1, stage: 'testing',
        spec: {trigger: {kind: 'date', field: 'date_order', offset: -3}, match: 'any', conditions: [], actions: [{kind: 'todo', to: {type: 'owner'}, summary: 'S', note: '', days: 1}], catch_up: true}}],
    current_company: 1};
const flow = new JakhAutomationBuilder();
calls = [];
flow.orm = {call: async (model, method, args) => { calls.push({model, method, args}); return method === 'get_automation_catalog' ? flowCatalog : {id: 12, stage: 'draft'}; }};
flow.props = {action: {context: {}}};
await flow.load();
eq(flow.triggerKinds, ['create', 'save', 'status', 'date'], 'No approval trigger where the record has no JAKH approval route');
ok(flow.actionKinds.includes('warning') && flow.actionKinds.includes('block') && !flow.actionKinds.includes('submit'));
flow.state.actions.push({kind: 'warning', message: 'Check'});
flow.setTrigger('date');
ok(!flow.actionKinds.includes('warning') && !flow.state.actions.some(action => action.kind === 'warning'), 'No warning on a scheduled date rule');
flow.state.trigger.offset = '-3'; flow.state.catchUp = true;
flow.state.actions = [{kind: 'todo', to: {type: 'owner'}, summary: 'Chase the vendor', note: '', days: '2'}];
flow.setAssignee(flow.state.actions[0], 'field');
eq(flow.state.actions[0].to, {type: 'field', field: 'project_id.user_id'});
flow.addAction('set'); flow.setSetField(flow.state.actions[1], 'priority');
eq(flow.state.actions[1].value, '0', 'A choice field starts on its first choice');
flow.addAction('set'); flow.setSetField(flow.state.actions[2], 'user_id');
flow.state.name = 'Chase';
calls = [];
await flow.save();
eq(calls.length, 0, 'A person field without a chosen person stops before any call');
flow.chooseLink(flow.state.actions[2], {id: 8, name: 'Omar'});
await flow.save();
const spec = calls[0].args[3];
eq([spec.schema, spec.trigger, spec.catch_up], [2, {kind: 'date', field: 'date_order', offset: -3}, true]);
eq(spec.actions[0].days, 2);
eq(spec.actions[2], {kind: 'set', field: 'user_id', value: 8}, 'The picked person is sent by id only');
flow.state.name = 'Typed first'; flow.changeModel('purchase.order');
eq([flow.state.name, flow.state.ruleId], ['Typed first', false], 'Choosing the record type keeps the name typed so far');
flow.state.name = 'Chase';
flow.setTrigger('save'); flow.state.catchUp = true;
flow.toggleWatched('name');
eq(flow.buildSpec().catch_up, false, '"Already due" applies to date rules only');
eq(flow.buildSpec().trigger, {kind: 'save', fields: ['name']});
flow.editRule(flowCatalog.rules[0]);
eq([flow.state.ruleId, flow.state.match, flow.state.catchUp], [11, 'any', true]);
calls = [];
await flow.setStage(flowCatalog.rules[0], 'live');
eq(calls[0].method, 'set_stage');
eq(calls[0].args, [11, 'live']);
flow.openDry(flowCatalog.rules[0]);
await flow.dryRun(flowCatalog.rules[0], 44);
eq(calls.at(-1).args, [11, 44]);
eq(flow.stageClass('paused'), 'text-bg-warning');

// Templates: no raw HTML, typed pickers, translated history outcomes (never raw codes).
const xml = fs.readFileSync(new URL('builders.xml', root), 'utf8');
ok(!xml.includes('t-raw') && !xml.includes('t-out="entry.status"'), 'History shows the translated outcome, not the stored code');
ok(xml.includes('entry.status_label') && xml.includes("this.inputKind(filter) === 'link'") && xml.includes("this.inputKind(condition) === 'selection'") && xml.includes('Dry run on one record'), 'Typed pickers on filters and conditions');
ok(!xml.includes('t-call='), 'Pickers are inline: values set in a called template body are not passed on');
ok(xml.includes('Start testing') && xml.includes('Put live') && xml.includes('Pause') && xml.includes('Back to draft'));
ok(xml.includes('Share with designations') && xml.includes('Subtotal') && xml.includes('Totals cover the records shown.'));
ok(!/\b(Number|String)\(|Object\./.test(xml), 'Template expressions use component helpers only');
const history = fs.readFileSync(new URL('automation_history.xml', root), 'utf8');
ok(history.includes('Automation history') && history.includes('row.status_label') && !history.includes('t-raw'));
ok(fs.readFileSync(new URL('automation_history.js', root), 'utf8').includes("category('view_widgets').add('jakh_automation_history'"));
console.log(`Automation and report builder frontend: ${count} assertions passed (typed pickers, curated columns, preview before saving, sharing, viewer mode, rule definitions, lifecycle, dry run, translated history).`);
