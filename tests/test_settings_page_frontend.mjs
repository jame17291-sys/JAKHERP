/** Settings in JAKH's style (R44): no empty block or app tab, JAKH app icons on the tabs. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
const read = (relative) => fs.readFileSync(new URL(`../addons/jakh_branding/static/src/${relative}`, import.meta.url), 'utf8');
const source = read('frontend_cleanup.js');
const icons = `data:text/javascript;base64,${Buffer.from(read('app_icons.js')).toString('base64')}`;
const pick = (pattern, name) => { const found = source.match(pattern); assert.ok(found, `${name} is defined`); return found[0]; };
const helpers = [
  `import { DEFAULT_ICON, glyphFor } from ${JSON.stringify(icons)};`,
  pick(/const SETTINGS_ICONS = Object\.freeze\(\{[\s\S]*?\n\}\);\n/, 'SETTINGS_ICONS'),
  pick(/export function jakhSettingsIcon\([\s\S]*?\n}\n/, 'jakhSettingsIcon'),
  pick(/export function jakhSettingsHiddenExpr\([\s\S]*?\n}\n/, 'jakhSettingsHiddenExpr'),
  pick(/export function jakhVisibleSettingsModules\([\s\S]*?\n}\n/, 'jakhVisibleSettingsModules'),
].join('\n');
const { jakhSettingsIcon, jakhSettingsHiddenExpr, jakhVisibleSettingsModules } =
  await import(`data:text/javascript;base64,${Buffer.from(helpers).toString('base64')}`);
let count = 0;
const check = (fn, ...args) => { fn(...args); count += 1; };

// A tiny stand-in for the view's XML nodes: tag, attributes, element children.
const node = (tag, attrs = {}, children = []) => ({ tagName: tag.toUpperCase(), children, getAttribute: (name) => attrs[name] ?? null });
const setting = (attrs) => node('setting', attrs);
// Evaluate a condition the way the page does (bool of a python expression) for these simple cases.
const evaluate = (expr, context) => {
  const js = expr.replace(/\bnot\b/g, '!').replace(/\band\b/g, '&&').replace(/\bor\b/g, '||')
    .replace(/\bTrue\b/g, 'true').replace(/\bFalse\b/g, 'false');
  return Boolean(new Function(...Object.keys(context), `return (${js});`)(...Object.values(context)));
};

// Maintenance before R44: one block whose only setting offers a paid add-on that JAKH hides when it is not installed.
const worksheet = node('block', { title: 'Custom Worksheets' }, [setting({ invisible: 'not module_maintenance_worksheet' })]);
const maintenanceBefore = node('app', { name: 'maintenance' }, [worksheet]);
check(assert.equal, evaluate(jakhSettingsHiddenExpr(worksheet), { module_maintenance_worksheet: false }), true, 'Hidden offer: the block is empty');
check(assert.equal, evaluate(jakhSettingsHiddenExpr(worksheet), { module_maintenance_worksheet: true }), false, 'Installed add-on: the block shows');
check(assert.equal, evaluate(jakhSettingsHiddenExpr(maintenanceBefore), { module_maintenance_worksheet: false }), true, 'And the app tab is not listed');
// Maintenance after R44: the JAKH setup block always has content, so the tab is listed.
const setup = node('block', { title: 'Plant and maintenance setup' }, [setting({}), setting({}), setting({}), setting({})]);
check(assert.equal, jakhSettingsHiddenExpr(setup), 'False', 'Settings without conditions always show');
check(assert.equal, jakhSettingsHiddenExpr(node('app', { name: 'maintenance' }, [worksheet, setup])), 'False', 'One block with content keeps the app');

// Every setting hidden by its own condition: the block shows when any one shows.
const control = node('block', {}, [setting({ invisible: 'not reminder_user_allow' }), setting({ invisible: 'not reminder_allow' })]);
check(assert.equal, jakhSettingsHiddenExpr(control), '((not reminder_user_allow) and (not reminder_allow))');
check(assert.equal, evaluate(jakhSettingsHiddenExpr(control), { reminder_user_allow: false, reminder_allow: true }), false);
check(assert.equal, evaluate(jakhSettingsHiddenExpr(control), { reminder_user_allow: false, reminder_allow: false }), true);
// Literal conditions, empty blocks and nodes the server already removed (another group's settings: no children left).
check(assert.equal, jakhSettingsHiddenExpr(node('block', { title: 'Fiscal Periods' }, [setting({ invisible: '1' })])), 'True');
check(assert.equal, jakhSettingsHiddenExpr(node('block', { title: 'Only for another group' }, [])), 'True', 'No children left: empty');
check(assert.equal, jakhSettingsHiddenExpr(node('block', {}, [setting({ invisible: 'False' })])), 'False');
check(assert.equal, jakhSettingsHiddenExpr(node('block', {}, [setting({ invisible: '0' })])), 'False');
check(assert.equal, jakhSettingsHiddenExpr(node('block', {}, [node('field', { name: 'x', invisible: '1' }), node('field', { name: 'y', invisible: 'True' })])), 'True',
  'Technical fields alone are not content');
check(assert.equal, jakhSettingsHiddenExpr(node('block', {}, [node('field', { name: 'x', invisible: '1' }), setting({})])), 'False');
// The block's own condition still applies on top of its content.
check(assert.equal, jakhSettingsHiddenExpr(node('block', { invisible: 'not is_installed_sale' }, [setting({}), setting({})])), '(not is_installed_sale)');
// Wrappers: a div holding blocks is a container, any other node (a widget, a note) is content.
const wrapped = node('div', { id: 'languages' }, [node('block', {}, [setting({ invisible: 'True' })])]);
check(assert.equal, jakhSettingsHiddenExpr(node('app', {}, [wrapped])), 'True', 'A wrapper of empty blocks is empty');
check(assert.equal, jakhSettingsHiddenExpr(node('app', {}, [wrapped, node('widget', { name: 'res_config_dev_tool' })])), 'False', 'A widget is content');
check(assert.equal, jakhSettingsHiddenExpr(node('block', {}, [node('div', { id: 'account_peppol_install' })])), 'False', 'A note is content');
check(assert.equal, jakhSettingsHiddenExpr(node('app', {}, [])), 'True');
check(assert.equal, evaluate(jakhSettingsHiddenExpr(node('app', {}, [control, worksheet])),
  { reminder_user_allow: false, reminder_allow: false, module_maintenance_worksheet: false }), true, 'Every block empty: no tab');

// The side panel lists only apps with something to show; a condition that cannot be read never hides an app.
const modules = [
  { key: 'general_settings', jakhHidden: 'False' },
  { key: 'maintenance', jakhHidden: '((not module_maintenance_worksheet))' },
  { key: 'crm' },
  { key: 'broken', jakhHidden: 'unknown_field' },
];
const isHidden = (expr) => { if (expr === 'unknown_field') throw new Error('Name not defined'); return evaluate(expr, { module_maintenance_worksheet: false }); };
check(assert.deepEqual, jakhVisibleSettingsModules(modules, isHidden).map((m) => m.key), ['general_settings', 'crm', 'broken']);
check(assert.deepEqual, jakhVisibleSettingsModules(undefined, isHidden), []);

// JAKH app icons: the home screen's set; settings-only tabs keep their own.
check(assert.equal, jakhSettingsIcon('general_settings'), 'settings');
check(assert.equal, jakhSettingsIcon('maintenance'), 'build');
check(assert.equal, jakhSettingsIcon('purchase'), 'receipt_long');
check(assert.equal, jakhSettingsIcon('stock'), 'package_2');
check(assert.equal, jakhSettingsIcon('hr_expense'), 'payments');
check(assert.equal, jakhSettingsIcon('fleet'), 'local_shipping');
check(assert.equal, jakhSettingsIcon('jakh_ai'), 'wand_stars');
check(assert.equal, jakhSettingsIcon('some_unknown_addon'), 'settings', 'No generic puzzle piece on a settings tab');
check(assert.equal, jakhSettingsIcon(undefined), 'settings');

// Wiring: the compiler records each app's condition and removes empty blocks; the page lists visible apps and opens one.
check(assert.match, source, /compileApp\(el, params\) \{[\s\S]*?module\.jakhHidden = jakhSettingsHiddenExpr\(el\);/);
check(assert.match, source, /compileBlock\(el, params\) \{[\s\S]*?return this\.applyInvisible\(jakhSettingsHiddenExpr\(el\), super\.compileBlock\(\.\.\.arguments\), params\);/);
check(assert.match, source, /evaluateBooleanExpr\(condition, record\?\.evalContextWithVirtualIds\)/);
check(assert.doesNotMatch, source, /\bOdoo\b/, 'No vendor name in this presentation code');
console.log(`Settings page: ${count} assertions passed.`);
