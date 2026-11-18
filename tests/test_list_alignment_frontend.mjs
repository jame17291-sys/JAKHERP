/** Figures in a straight line (R44): a text column the view marks o_list_number aligns like a number column; every cell of
 *  a list row starts on the same top line. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
const source = fs.readFileSync(new URL('../addons/jakh_branding/static/src/list_alignment.js', import.meta.url), 'utf8');
const block = source.match(/export function jakhNumberColumn\([\s\S]*?\n}\n/);
assert.ok(block, 'jakhNumberColumn is defined');
const { jakhNumberColumn } = await import(`data:text/javascript;base64,${Buffer.from(block[0]).toString('base64')}`);
assert.equal(jakhNumberColumn({ type: 'field', attrs: { class: 'o_list_number' } }), true, 'CPI and SPI shown as text align as figures');
assert.equal(jakhNumberColumn({ type: 'field', attrs: { class: 'fw-bold o_list_number' } }), true);
assert.equal(jakhNumberColumn({ type: 'field', attrs: { class: 'o_list_number_th' } }), false, 'Only the exact class');
assert.equal(jakhNumberColumn({ type: 'field', attrs: {} }), false, 'Ordinary text columns stay as they are');
assert.equal(jakhNumberColumn({ type: 'button_group', attrs: { class: 'o_list_number' } }), false, 'Only field columns');
assert.equal(jakhNumberColumn(undefined), false);
assert.match(source, /patch\(ListRenderer\.prototype, \{\s*isNumericColumn\(column\) \{\s*return super\.isNumericColumn\(column\) \|\| jakhNumberColumn\(column\);/,
  'The list renderer gives such a column the number header and cell alignment');
const manifest = fs.readFileSync(new URL('../addons/jakh_branding/__manifest__.py', import.meta.url), 'utf8');
assert.ok(manifest.includes("'jakh_branding/static/src/list_alignment.js'"), 'Loaded in the back office');
const interior = fs.readFileSync(new URL('../addons/jakh_branding/static/src/interior.scss', import.meta.url), 'utf8');
assert.ok(interior.includes('.o_list_table tbody > tr.o_data_row > td { vertical-align: top; }'), 'Every row cell starts on the first line');
const readability = fs.readFileSync(new URL('../addons/jakh_branding/static/src/readability.scss', import.meta.url), 'utf8');
assert.ok(!/\.o_data_row td \{[^}]*vertical-align: middle/.test(readability), 'No rule floats row cells to the middle');
const views = fs.readFileSync(new URL('../addons/jakh_operations/views/reporting_workflow_views.xml', import.meta.url), 'utf8');
assert.equal((views.match(/_performance_display" class="o_list_number"/g) || []).length, 4, 'CPI and SPI in the CVR lists are figure columns');
console.log('List alignment: 12 assertions passed.');
