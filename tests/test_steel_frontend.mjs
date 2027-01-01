/** Steelwork screens: scanning pieces, the drawing at the work centre, and the 3D progress with its numbers. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = (name) => fs.readFileSync(new URL(`../addons/${name}`, import.meta.url), 'utf8');
const plain = (value) => JSON.parse(JSON.stringify(value));
const calls = [];
const replies = {};
const opened = [];
let mounted;
const call = async (_model, method, args) => {
    calls.push([method, ...plain(args)]);
    const answer = replies[method];
    if (answer instanceof Error) { throw answer; }
    return plain(typeof answer === 'function' ? answer(...args) : answer);
};
const translate = (text, values) => typeof values === 'object'
    ? text.replace(/%\((\w+)\)s/g, (_all, name) => values[name]) : text.replace('%s', values);
const context = vm.createContext({
    Component: class {}, proxy: (value) => value, signal: { ref: () => () => null }, t: { array() {}, string() {} }, standardActionServiceProps: {},
    useProps: () => ({ action: { context: {} }, files: [{ id: 1, kind: 'pdf', url: '/jakh/workshop/drawing/9/1' }, { id: 2, kind: 'picture', url: '/p' }] }),
    onMounted(callback) { mounted = callback; }, onWillUnmount() {}, _t: translate,
    useService: (name) => name === 'orm' ? { call } : { doAction: async (action) => { opened.push(plain(action)); } },
    scanBarcode: async () => 'B1/1', isBarcodeScannerSupported: () => true, JakhWorkshopScreen: class {},
    registry: { category: () => ({ add() {} }) }, fetch: async () => ({ ok: true, json: async () => [] }),
});
const load = (files, names) => vm.runInContext(`(() => {${files.map((name) => read(name).replace(/^import .*;\n/gm, '').replace(/^export /gm, '')).join('\n')}
    Object.assign(globalThis, { ${names} }); })()`, context);
load(['jakh_manufacturing/static/src/drawing.js'], 'JakhWorkshopDrawing');
load(['jakh_steel/static/src/scan.js'], 'JakhSteelScan');
load(['jakh_steel/static/src/viewer.js', 'jakh_steel/static/src/model.js'], 'JakhSteelModel, build, camera, COLOURS');

// The drawing opens and closes at the work centre.
const drawing = new context.JakhWorkshopDrawing();
assert.equal(drawing.shown, undefined);
drawing.toggle({ id: 1 });
assert.match(drawing.source(drawing.shown), /viewer\.html\?file=%2Fjakh%2Fworkshop%2Fdrawing%2F9%2F1#/);
drawing.toggle({ id: 1 });
assert.equal(drawing.shown, undefined);

// Scanning: nothing is sent before a step is chosen, and a damaged mark counts for one piece only.
const truck = (values) => ({ id: 7, name: 'TLL/1', state: 'left', kg: 1, limit: 0, lines: [{ id: 1, loaded: true, received: false }, { id: 2, loaded: true, received: true }], ...values });
replies.get_start = { modes: ['work', 'in'], steps: [{ key: 'cut', name: 'Cut' }], loads: [{ id: 7, name: 'TLL/1', state: 'left' }, { id: 8, name: 'TLL/2', state: 'draft' }] };
replies.get_load = () => truck();
const scan = new context.JakhSteelScan();
scan.setup();
await mounted();
await new Promise((done) => setImmediate(done));
assert.equal(scan.state.mode, 'work');
assert.equal(scan.ready, false, 'a workshop step has to be chosen first');
scan.state.step = 'cut';
assert.equal(scan.ready, true);
scan.choose('in');
assert.deepEqual(plain(scan.openLoads.map((row) => row.id)), [7], 'only trucks on the road can be received');
await scan.pick('7');
assert.equal(scan.waiting.length, 1);
Object.assign(scan.state, { damaged: true, note: 'Bent flange' });
replies.scan = { piece: { id: 1, name: 'B1/1', stage: 'On site' }, load: truck({ state: 'arrived' }) };
await scan.read('B1/1');
assert.deepEqual(calls.at(-1), ['scan', 'in', 'B1/1', 'cut', 7, 'damaged', 'Bent flange']);
assert.equal(scan.state.damaged, false);
assert.equal(scan.state.loads[0].state, 'arrived');
replies.scan = Object.assign(new Error('x'), { data: { message: 'B9/1 is not on this truck.' } });
await scan.read('B9/1');
assert.equal(scan.state.error, 'B9/1 is not on this truck.');
assert.equal(scan.state.done.length, 1, 'a refused scan is not listed');

// 3D progress: held pieces count apart, and a phase narrows the numbers.
replies.get_model = { projects: [], project: { id: 1 }, stages: [{ key: 'planned', name: 'To make' }, { key: 'site', name: 'On site' }], phases: ['1', '2'], sources: [],
    pieces: [{ id: 1, guid: 'a', stage: 'planned', state: 'live', weight: 1500, phase: '1' }, { id: 2, guid: 'b', stage: 'site', state: 'hold', weight: 500, phase: '2' }] };
const model = new context.JakhSteelModel();
model.setup();
await mounted();
assert.deepEqual(plain(model.rows.map((row) => [row.key, row.count, row.tonnes])), [['planned', 1, '1.5'], ['site', 0, '0.0'], ['stop', 1, '0.5']]);
let colourOf;
model.viewer = { paint(callback) { colourOf = callback; } };
model.toggle('stop');
assert.equal(colourOf('b'), false, 'a hidden stage is not drawn');
assert.deepEqual(plain(colourOf('a')), plain(context.COLOURS.planned));
assert.deepEqual(plain(colourOf('other')), plain(context.COLOURS.unknown));
model.setPhase('2');
assert.equal(colourOf('a'), false);
model.openStage('stop');
assert.deepEqual(opened.at(-1).domain.at(-1), ['state', 'in', ['changed', 'hold']]);

// The picture: middle of the steel in the middle of the view, whole numbers for picking.
const shape = context.build([['a', 'B1', [0, 0, 0, 2, 0, 0, 0, 2, 0], [0, 1, 2]], ['b', 'B2', [0, 0, 4, 2, 0, 4, 0, 2, 4], [0, 1, 2]]]);
assert.equal(shape.places.length, 18);
assert.deepEqual([...shape.places.slice(0, 3)], [-1, -1, -2]);
assert.deepEqual([...shape.normals.slice(0, 3)], [0, 0, 127]);
assert.equal(shape.numbers[3 * 4], 2);
const { view } = context.camera([1, 2, 3], 0.4, 0.3, 10, 1.5);
const point = [1, 2, 3, 1], seen = [0, 1, 3].map((row) => point.reduce((sum, value, column) => sum + view[column * 4 + row] * value, 0));
assert.ok(Math.abs(seen[0]) < 1e-4 && Math.abs(seen[1]) < 1e-4, 'the camera looks at its aim');
assert.ok(Math.abs(seen[2] - 10) < 1e-4, 'from the distance asked');
console.log('Steelwork screens: ok');
