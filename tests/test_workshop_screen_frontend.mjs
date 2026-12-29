/** Workshop screen: one step at a time, answers kept while a person works, and labels that lead to the work. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = (name) => fs.readFileSync(new URL(`../addons/jakh_manufacturing/static/src/${name}`, import.meta.url), 'utf8');
const source = read('screen.js');
const template = read('screen.xml');
const calls = [];
const replies = {};
const stored = {};
let mounted;
let unmounted;
let timer;
let opened;
let registered;
const reply = async (model, method, args) => {
    calls.push([model, method, ...args]);
    const answer = replies[method];
    if (answer instanceof Error) { throw answer; }
    return typeof answer === 'function' ? answer(...args) : answer;
};
const translate = (text, values) => typeof values === 'object'
    ? text.replace(/%\((\w+)\)s/g, (_all, name) => values[name]) : text.replace('%s', values);
const context = vm.createContext({
    Component: class {}, proxy: (value) => value, useProps: () => ({ action: { context: {} } }), standardActionServiceProps: {},
    onMounted(callback) { mounted = callback; }, onWillUnmount(callback) { unmounted = callback; },
    useService: (name) => name === 'orm' ? { call: reply, silent: { call: reply } } : { doAction: async (action) => { opened = action; } },
    browser: { localStorage: { getItem: (key) => stored[key], setItem: (key, value) => { stored[key] = value; } },
        setInterval: (callback) => { timer = callback; return 7; }, clearInterval: (id) => { timer = id === 7 ? null : timer; } },
    markup: (value) => value, scanBarcode: async () => 'WH/MO/1', isBarcodeScannerSupported: () => true, _t: translate,
    registry: { category: (name) => ({ add(key) { registered = [name, key]; } }) },
});
vm.runInContext(source.replace(/^import .*;\n/gm, '').replace('export class', 'class') + '\nglobalThis.Screen = JakhWorkshopScreen;', context);
assert.deepEqual(registered, ['actions', 'jakh_workshop_screen']);
assert.match(template, /<main class="jakh-workshop jakh-scroll-root o_action"/, 'the page scrolls through the shared rule');

const list = (id) => ({ centres: [{ id: 3, name: 'Casting' }], centre: { id, name: 'Casting' }, stopped: false, reasons: [], work: [{ id: 9 }] });
const details = (check = {}) => ({ id: 9, name: 'Cast', state: 'progress', mine: true, tools: [{ id: 5, name: 'M-01' }], tool: false, plans: [], components: [],
    minutes: 5, expected: 20, check: { id: 4, state: 'waiting', lines: [{ id: 1, kind: 'yes_no', answer: '', gauge: false }, { id: 2, kind: 'minimum', value: '', gauge: 6 }], ...check } });
stored.jakh_workshop_centre = '3';
replies.get_work = (id) => list(id);
replies.get_details = () => details();
const screen = new context.Screen();
screen.setup();
await mounted();
assert.deepEqual(calls.shift(), ['jakh.workshop.screen', 'get_work', 3], 'the last work centre opens again');
assert.equal(screen.state.loading, false);

await screen.choose(9);
assert.equal(screen.checkBlocks, true, 'an open check keeps Finish closed');
screen.setAnswer({ id: 1 }, 'yes');
screen.setAnswer({ id: 2 }, '30,5');
screen.setGauge({ id: 2 }, '8');
calls.length = 0;
await timer();
assert.equal(calls.length, 0, 'the timer never touches an open operation');
replies.save_check = () => details({ state: 'passed' });
await screen.saveCheck('pass');
assert.deepEqual(JSON.parse(JSON.stringify(calls[0].slice(2))),
    [4, { 1: { value: 'yes', gauge: false }, 2: { value: '30,5', gauge: 8 } }, 'pass', { cause: '', note: '', correction: '' }]);
assert.equal(screen.checkBlocks, false);
assert.equal(screen.state.message, 'The check is passed.');

replies.run_step = Object.assign(new Error('x'), { data: { message: 'Choose the mould first.' } });
await screen.step('finish');
assert.equal(screen.state.error, 'Choose the mould first.', 'the reason of the ERP is shown');
assert.ok(screen.state.work && !screen.state.busy, 'the operation stays open');

replies.read_label = { tool: 5, name: 'M-01' };
await screen.onCode({ key: 'Enter', preventDefault() {} });
screen.state.code = ' m-01 ';
await screen.onCode({ key: 'Enter', preventDefault() {} });
assert.equal(screen.state.tool, 5, 'a scanned mould is chosen for the open operation');
replies.run_step = () => list(3);
calls.length = 0;
await screen.step('finish');
assert.deepEqual(calls[0].slice(1), ['run_step', 9, 'finish', 5]);
assert.equal(screen.state.work, false);
await screen.read('m-01');
assert.equal(screen.state.error, 'Open an operation that uses M-01 first.');
replies.read_label = { centre: 3, work: 9 };
await screen.scan();
assert.equal(screen.state.work.id, 9);
screen.openCheck();
assert.equal(opened.res_id, 4);

let release;
replies.get_work = () => new Promise((resolve) => { release = () => resolve(list(3)); });
calls.length = 0;
const first = screen.load(3);
await screen.load(3);
release();
await first;
assert.equal(calls.length, 1, 'a second press while a step runs is ignored');
unmounted();
assert.equal(timer, null);
console.log('Workshop screen checks passed.');
