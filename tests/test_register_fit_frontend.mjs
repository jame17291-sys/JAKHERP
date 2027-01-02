/** R45 fix 4 (owner, 19 November 2026: "Fold the side panel"): registers beside a status panel fit laptop widths.
 * The real patch runs against stand-ins for the engine's search panel and list renderer. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const branding = new URL('../addons/jakh_branding/', import.meta.url);
const read = (path) => fs.readFileSync(new URL(path, branding), 'utf8');
let assertions = 0;
const check = (fn) => { fn(); assertions += 1; };

function patch(target, extension) {
    const previous = Object.create(Object.getPrototypeOf(target));
    for (const key of Reflect.ownKeys(extension)) {
        const descriptor = Object.getOwnPropertyDescriptor(target, key);
        if (descriptor) Object.defineProperty(previous, key, descriptor);
    }
    Object.setPrototypeOf(extension, previous);
    for (const key of Reflect.ownKeys(extension)) Object.defineProperty(target, key, Object.getOwnPropertyDescriptor(extension, key));
}

function load(width, storage) {
    const hooks = { mounted: [], patched: [], listeners: [] };
    const renders = [];
    class SearchPanel { setup() { this.keyExpandSidebar = 'search_panel_expanded,1,2'; this.state = { sidebarExpanded: true }; this.hasImportedState = false; } }
    class ListRenderer {
        setup() { this.keyOptionalFields = 'optional_fields,x'; }
        processAllColumn(columns) { return columns; }
        evalColumnInvisible(expression) { return expression === 'True'; }
        computeOptionalActiveFields() { return { revenue: true, questions: true, bond: true }; }
    }
    const context = vm.createContext({
        onMounted: (fn) => hooks.mounted.push(fn), onPatched: (fn) => hooks.patched.push(fn),
        useListener: (target, name, fn) => hooks.listeners.push([name, fn]),
        browser: { localStorage: { getItem: (key) => (key in storage ? storage[key] : null) } },
        window: { innerWidth: width }, patch, render: (component) => renders.push(component), SearchPanel, ListRenderer,
    });
    const source = read('static/src/register_fit.js').replace(/^import[\s\S]*?;\n/gm, '').replace(/^export /gm, '');
    vm.runInContext(source + '\nglobalThis.exported = { startsFolded, nextColumnToFold, choosableColumns, FOLD_BELOW };', context);
    return { ...context.exported, SearchPanel, ListRenderer, hooks, renders };
}

// The panel starts folded below 1,280 px, unless the person chose or came back to the screen.
const narrow = load(1100, {});
check(() => assert.equal(narrow.FOLD_BELOW, 1280));
check(() => assert.equal(narrow.startsFolded({ stored: null, imported: false, width: 1279 }), true));
check(() => assert.equal(narrow.startsFolded({ stored: null, imported: false, width: 1280 }), false));
check(() => assert.equal(narrow.startsFolded({ stored: 'true', imported: false, width: 1000 }), false, 'the person\'s own choice'));
check(() => assert.equal(narrow.startsFolded({ stored: null, imported: true, width: 1000 }), false, 'back on the screen: as it was'));
const panel = new narrow.SearchPanel(); panel.setup();
check(() => assert.equal(panel.state.sidebarExpanded, false));
const wide = load(1440, {}); const widePanel = new wide.SearchPanel(); widePanel.setup();
check(() => assert.equal(widePanel.state.sidebarExpanded, true));
const chosen = load(1000, { 'search_panel_expanded,1,2': 'true' }); const chosenPanel = new chosen.SearchPanel(); chosenPanel.setup();
check(() => assert.equal(chosenPanel.state.sidebarExpanded, true, 'never overrides a stored choice'));

// Every column but the record's name, its main status and its money can be hidden from the column picker.
const fields = { name: { type: 'char' }, ref: { type: 'char' }, partner_id: { type: 'many2one' }, amount: { type: 'monetary' },
    retention: { type: 'monetary' }, net: { type: 'monetary' },
    tender_status: { type: 'selection' }, bond_status: { type: 'selection' }, deadline: { type: 'date' }, note: { type: 'char' },
    hidden: { type: 'char' } };
const arch = [{ type: 'field', name: 'hidden', column_invisible: 'True' }, { type: 'field', name: 'name' }, { type: 'field', name: 'ref' },
    { type: 'field', name: 'partner_id' }, { type: 'field', name: 'amount', optional: 'show' }, { type: 'field', name: 'tender_status' },
    { type: 'field', name: 'bond_status' }, { type: 'field', name: 'retention' }, { type: 'field', name: 'deadline' },
    { type: 'field', name: 'note', optional: 'show' }, { type: 'field', name: 'net' }, { type: 'button_group', name: 'buttons' }];
const choosable = narrow.choosableColumns(arch, fields, (column) => column.column_invisible === 'True');
const byName = Object.fromEntries(choosable.map((column) => [column.name, column]));
check(() => assert.equal(byName.hidden.optional, undefined, 'a hidden column is left as it is'));
for (const name of ['name', 'amount', 'net', 'tender_status']) check(() => assert.equal(byName[name].jakhKeep, true, name + ' is kept'));
check(() => assert.equal(byName.name.optional, undefined, 'the record name is not in the picker'));
check(() => assert.equal(byName.amount.optional, 'show', 'the view\'s own optional money stays in the picker, never hidden automatically'));
for (const name of ['ref', 'partner_id', 'bond_status', 'deadline']) check(() => assert.deepEqual([byName[name].optional, byName[name].jakhChoosable], ['show', true], name + ' is choosable'));
check(() => assert.equal(byName.note.jakhChoosable, undefined, 'the view\'s own optional column keeps its setting'));
check(() => assert.deepEqual([byName.retention.optional, byName.retention.jakhLast], ['show', true], 'money between the first and the last is hidden last'));
check(() => assert.equal(byName.buttons.optional, undefined));
check(() => assert.equal(arch[2].optional, undefined, 'the view itself is unchanged'));
const marked = narrow.choosableColumns([{ type: 'field', name: 'name' }, { type: 'field', name: 'note', optional: 'show', className: 'x jakh-keep-column' }], fields);
check(() => assert.equal(marked[1].jakhKeep, true, 'a column that the view marks is never hidden by itself'));
// Folding: the view's own optional columns first, then the others, the rightmost first; kept columns never.
const shownAll = Object.fromEntries(choosable.filter((c) => c.optional).map((c) => [c.name, true]));
const order = [];
for (let name; (name = narrow.nextColumnToFold(choosable, shownAll, new Set(order)));) order.push(name);
check(() => assert.deepEqual(order, ['note', 'deadline', 'bond_status', 'partner_id', 'ref', 'retention']));
check(() => assert.equal(narrow.nextColumnToFold(choosable, { ...shownAll, note: false }, new Set()), 'deadline', 'a column the person hid is not counted'));
const columns = [{ name: 'name', jakhKeep: true }, { name: 'revenue', optional: 'show' }, { name: 'questions', optional: 'show' }, { name: 'bond', optional: 'show' }, { name: 'user', optional: 'hide' }];
const active = { revenue: true, questions: true, bond: true, user: false };

function list(ui, storage, overflow, besidePanel = true) {
    const loaded = load(1100, storage);
    const renderer = new loaded.ListRenderer();
    renderer.env = { searchModel: { display: { searchPanel: besidePanel } } };
    renderer.setup();
    renderer.uiService = ui; // the engine's ui service (env.isSmall was removed)
    renderer.allColumns = columns;
    renderer.optionalActiveFields = { ...active };
    const root = { scrollWidth: overflow ? 1800 : 600, clientWidth: 700, closest: () => (besidePanel ? {} : null) };
    renderer.rootRef = () => root;
    return { renderer, loaded };
}
const overflowing = list({ isSmall: false }, {}, true);
overflowing.renderer.jakhFitColumns();
check(() => assert.deepEqual([...overflowing.renderer.jakhFolded], ['bond']));
check(() => assert.equal(overflowing.loaded.renders.length, 1));
check(() => assert.deepEqual(JSON.parse(JSON.stringify(overflowing.renderer.computeOptionalActiveFields())), { revenue: true, questions: true, bond: false }));
const ownChoice = list({ isSmall: false }, { 'optional_fields,x': 'revenue,questions,bond' }, true);
ownChoice.renderer.jakhFitColumns();
check(() => assert.equal(ownChoice.renderer.jakhFolded.size, 0, 'the column picker\'s choice is kept'));
const fits = list({ isSmall: false }, {}, false); fits.renderer.jakhFitColumns();
check(() => assert.equal(fits.renderer.jakhFolded.size, 0));
const noPanel = list({ isSmall: false }, {}, true, false); noPanel.renderer.jakhFitColumns();
check(() => assert.equal(noPanel.renderer.jakhFolded.size, 0, 'lists without a side panel are unchanged'));
const phone = list({ isSmall: true }, {}, true); phone.renderer.jakhFitColumns();
check(() => assert.equal(phone.renderer.jakhFolded.size, 0, 'phones keep their own layout'));
// Only lists beside a side panel make their columns choosable (not a list inside a form, not on a phone).
check(() => assert.equal(overflowing.renderer.processAllColumn(arch, { fields }).find((c) => c.name === 'ref').jakhChoosable, true));
check(() => assert.equal(noPanel.renderer.processAllColumn(arch, { fields }).find((c) => c.name === 'ref').optional, undefined));
check(() => assert.equal(phone.renderer.processAllColumn(arch, { fields }).find((c) => c.name === 'ref').optional, undefined));

// Styles and assets.
const scss = read('static/src/register_fit.scss');
check(() => assert.match(scss, /\.o_component_with_search_panel \.o_list_renderer \.o_list_table/));
check(() => assert.match(scss, /td\.o_data_cell\.o_list_char,[\s\S]*?\{ min-width: 120px; \}/));
check(() => assert.match(scss, /th\.o_list_record_selector, th\.o_list_actions_header \{ min-width: 0; \}/, 'the checkbox and actions columns keep their own width'));
check(() => assert.ok(!/white-space/.test(scss), 'figures keep their nowrap rule from interior.scss: money is never cut'));
const manifest = read('__manifest__.py');
for (const file of ['register_fit.js', 'register_fit.scss']) check(() => assert.equal(manifest.split(`'jakh_branding/static/src/${file}'`).length, 2));
check(() => assert.ok(!/env\.isSmall/.test(read('static/src/register_fit.js')), 'the engine removed env.isSmall: the list crashed (sweep, 19 November 2026)'));
check(() => assert.ok(!/odoo/i.test(read('static/src/register_fit.js').replace(/@odoo\/owl|@odoo-module/g, ''))));

console.log(`registers beside a side panel: ${assertions} checks passed`);
