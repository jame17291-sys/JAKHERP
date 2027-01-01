/** Planning board: dragging and the window do the same, and a refused step leaves the board as it was. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = (name) => fs.readFileSync(new URL(`../addons/jakh_manufacturing/static/src/${name}`, import.meta.url), 'utf8');
const source = read('board.js');
const template = read('board.xml');
const calls = [];
const replies = {};
const registered = [];
let mounted;
let opened;
let dialog;
const translate = (text, values) => values ? text.replace(/%\((\w+)\)s/g, (_all, name) => values[name]) : text;
const context = vm.createContext({
    Component: class {}, Dialog: class {}, proxy: (value) => value, useProps: () => ({}), standardActionServiceProps: {},
    onMounted(callback) { mounted = callback; }, _t: translate, recordsAction: async (card) => ({ records: card.label }),
    useService: (name) => ({
        orm: { call: async (model, method, args) => {
            calls.push([method, ...args]);
            if (replies[method] instanceof Error) { throw replies[method]; }
            return replies[method];
        } },
        action: { doAction: async (action) => { opened = action; } },
        dialog: { add: (_dialog, props) => { dialog = props; } },
    })[name],
    registry: { category: (name) => ({ add(key) { registered.push([name, key]); } }) },
});
vm.runInContext(source.replace(/^import .*;\n/gm, '').replace(/^export /gm, '')
    + '\nObject.assign(globalThis, { shiftDay, matches, Board: JakhPlanningBoard, Plan: JakhPlanDialog, Overview: JakhManufacturingOverview });', context);
const plain = (value) => JSON.parse(JSON.stringify(value));
assert.deepEqual(registered, [['actions', 'jakh_planning_board'], ['jakh_area_overviews', 'mrp.menu_mrp_root']]);
assert.match(template, /<main class="jakh-plan jakh-scroll-root o_action"/, 'the page scrolls through the shared rule');

// Days are calendar days: no time zone and no change to summer time moves them.
assert.equal(context.shiftDay('2026-12-31', 1), '2027-01-01');
assert.equal(context.shiftDay('2027-03-01', -1), '2027-02-28');
assert.equal(context.shiftDay('2027-01-04', 7), '2027-01-11');
const row = { name: 'Cast', order: 'WH/MO/7', product: 'Kerb 900 mm', project: 'Silver Palm', mark: '' };
assert.ok(context.matches(row, '') && context.matches(row, 'silver kerb') && context.matches(row, 'mo/7'));
assert.ok(!context.matches(row, 'kerb gate'));

const job = { id: 31, order_id: 7, order: 'WH/MO/7', name: 'Cast', product: 'Kerb', centre: 3, from: 1, to: 2, day: '2027-01-04', movable: true };
const waiting = { order_id: 8, order: 'WH/MO/8', product: 'Gate', day: '2027-01-02', movable: true };
replies.get_board = { days: ['03', '04', '05'].map((day) => ({ date: `2027-01-${day}`, name: day })), centres: [{ id: 3 }, { id: 4 }], jobs: [job],
    waiting: [waiting, { ...waiting, order_id: 9, product: 'Kerb' }], can_plan: true, moved: 0, today: '2027-01-04', start: '2027-01-03' };
const board = new context.Board();
board.setup();
await mounted();
assert.deepEqual(plain(calls), [['get_board', false, 7]], 'the board opens on the week the server chooses');
assert.equal(board.state.loading, false);
assert.deepEqual([0, 1, 2].map((index) => board.jobs({ id: 3 }, index).length), [0, 1, 1], 'a long operation shows on each of its days');
assert.equal(board.jobs({ id: 4 }, 1).length, 0);
board.state.query = 'gate';
assert.deepEqual(plain(board.waiting.map((item) => item.order_id)), [8]);
board.state.query = '';
assert.equal(board.load_of({ open: 8, planned: 4 }), 50);
assert.equal(board.load_of({ open: 8, planned: 20 }), 100, 'the bar stays inside its cell');
assert.equal(board.load_of({ open: 0, planned: 2 }), 100);

const event = () => ({ prevented: false, preventDefault() { this.prevented = true; }, dataTransfer: { setData() {} } });
const locked = event();
board.startDrag(locked, 'operation', { ...job, movable: false });
assert.ok(locked.prevented && !board.state.dragging, 'running work cannot be dragged');
replies.move_operation = 'Cast starts on Tuesday.';
board.startDrag(event(), 'operation', job);
const past = event();
board.dragOver(past, { id: 4 }, 0);
assert.ok(!past.prevented, 'a past day takes nothing');
const over = event();
board.dragOver(over, { id: 4 }, 2);
assert.ok(over.prevented);
assert.equal(board.state.over, '4:2');
calls.length = 0;
await board.drop(event(), { id: 4 }, 2);
assert.deepEqual(plain(calls), [['move_operation', 31, 4, '2027-01-05'], ['get_board', '2027-01-03', 7]]);
assert.equal(board.state.message, 'Cast starts on Tuesday.');
assert.ok(!board.state.dragging && !board.state.over);
calls.length = 0;
await board.drop(event(), { id: 4 }, 2);
assert.equal(calls.length, 0, 'something else dropped on the board does nothing');

// A refused step says why and does not read the board again.
replies.plan_order = Object.assign(new Error('RPC'), { data: { message: 'Choose today or a later day.' } });
board.startDrag(event(), 'order', waiting);
await board.drop(event(), { id: 3 }, 1);
assert.deepEqual(plain(calls), [['plan_order', 8, '2027-01-04']]);
assert.equal(board.state.error, 'Choose today or a later day.');
assert.equal(board.state.message, '');
assert.equal(board.state.busy, false);

// The window does the same as dragging, and stays open with the reason when the step is refused.
board.details('order', waiting);
assert.equal(dialog.day, '2027-01-04', 'an order of yesterday is planned from today');
let closed = 0;
const plan = new context.Plan();
plan.props = { ...dialog, close: () => { closed += 1; } };
plan.setup();
await plan.save();
assert.equal(plan.state.error, 'Choose today or a later day.');
assert.equal(closed, 0);
replies.plan_order = 'WH/MO/8 is planned.';
calls.length = 0;
plan.state.day = '2027-01-05';
await plan.save();
assert.deepEqual(plain(calls[0]), ['plan_order', 8, '2027-01-05']);
assert.equal(closed, 1);
board.details('operation', job);
replies.take_off = 'Off the plan.';
calls.length = 0;
await dialog.takeOff();
assert.deepEqual(plain(calls[0]), ['take_off', 7]);
await dialog.open();
assert.equal(opened.res_id, 7);
dialog = null;
board.details('operation', { id: 1, product: 'Other work' });
assert.equal(dialog, null, 'work of a project the person may not open stays closed');

calls.length = 0;
await board.length(14);
await board.step(1);
await board.today();
assert.deepEqual(plain(calls), [['get_board', '2027-01-03', 14], ['get_board', '2027-01-17', 14], ['get_board', false, 14]]);

// The first page of Manufacturing keeps its sections when the figures cannot be read.
replies.get_manufacturing = Object.assign(new Error('RPC'), { data: {} });
const overview = new context.Overview();
overview.setup();
await mounted();
assert.match(overview.state.error, /screens below still work/);
await overview.openRecords({ label: 'Late' });
assert.equal(opened.records, 'Late');
overview.openBoard();
assert.equal(opened, 'jakh_manufacturing.action_board');
assert.equal(overview.load({ load: 140 }), 100);
console.log('planning board: ok');
