/** A settings menu naming an app the user cannot see opens the first visible app instead of failing. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
const source = fs.readFileSync(new URL('../addons/jakh_branding/static/src/frontend_cleanup.js', import.meta.url), 'utf8');
const block = source.match(/export function jakhSettingsTab\([\s\S]*?\n}\n/);
assert.ok(block, 'jakhSettingsTab is defined');
const { jakhSettingsTab } = await import(`data:text/javascript;base64,${Buffer.from(block[0]).toString('base64')}`);
const modules = [{ key: 'general_settings' }, { key: 'hr' }, { key: 'project' }];
assert.equal(jakhSettingsTab(modules, 'hr_expense'), 'general_settings', 'Hidden Expenses block: first visible app');
assert.equal(jakhSettingsTab(modules, 'hr_timesheet'), 'general_settings', 'Hidden Timesheets block: first visible app');
assert.equal(jakhSettingsTab(modules, 'project'), 'project', 'A visible app stays selected');
assert.equal(jakhSettingsTab(modules, ''), 'general_settings');
assert.equal(jakhSettingsTab([], 'hr_expense'), 'hr_expense', 'No visible app: nothing to choose');
assert.equal(jakhSettingsTab(undefined, 'crm'), 'crm');
// R44: the fallback chooses among the apps listed for this viewer (an app with nothing to show is not listed).
assert.match(source, /patch\(SettingsPage\.prototype, \{\s*setup\(\) \{\s*super\.setup\(\.\.\.arguments\);\s*this\.state\.selectedTab = jakhSettingsTab\(this\.jakhVisibleModules\(\), this\.state\.selectedTab\);/,
  'The settings page applies the fallback after its own setup');
assert.match(source, /jakhVisibleModules\(modules = this\.props\.modules\) \{/, 'Visible apps are chosen from every app the page received');
console.log('Settings tab: 8 assertions passed.');
