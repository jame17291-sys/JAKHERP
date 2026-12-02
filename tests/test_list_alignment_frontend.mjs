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
assert.ok(/\.o_pivot table thead th \{\s*\/\*rtl:ignore\*\/\s*text-align: right !important;/.test(interior), 'Pivot headings sit over their right-aligned figures');
const portal = fs.readFileSync(new URL('../addons/jakh_portal/static/src/portal.scss', import.meta.url), 'utf8');
assert.ok(portal.includes('\n.o_portal_wrap .table > tbody > tr > * {\n    vertical-align: top !important;'),
  'Portal table rows start on one line on every portal page (the portal wrapper, not one frame)');
const supplier = fs.readFileSync(new URL('../addons/jakh_portal/views/supplier_templates.xml', import.meta.url), 'utf8');
assert.equal((supplier.match(/<th class="text-end">(Total|Outstanding)<\/th>/g) || []).length, 3, 'Supplier amount headings align with their figures');
assert.equal((supplier.match(/<td class="text-end text-nowrap" t-out="\w+\['(total|residual)'\]"\/>/g) || []).length, 3, 'Supplier amounts are right-aligned');
assert.ok(/\.o_action_manager table, \.modal table \{\s*td\.text-end:not\(:has\(\.btn\)\), th\.text-end:not\(:has\(\.btn\)\) \{\s*\/\*rtl:ignore\*\/\s*text-align: right !important;/.test(interior),
  'Figure cells marked text-end stay on the right in Arabic too, action cells keep the end');
assert.ok(/\.o_portal_wrap \.table td\.text-end:not\(:has\(\.btn\)\), \.o_portal_wrap \.table th\.text-end:not\(:has\(\.btn\)\) \{\s*\/\*rtl:ignore\*\/\s*text-align: right !important;/.test(portal),
  'Portal figures stay on the right in Arabic too');
const theme = fs.readFileSync(new URL('../addons/jakh_core/static/src/theme.scss', import.meta.url), 'utf8');
assert.ok(theme.includes('.jakh-project-control-table th, .jakh-project-control-table td { text-align: start; vertical-align: top !important;'),
  'The dashboard project table starts every cell on the first line');
assert.ok(/\.jakh-project-control-table :is\(th, td\):not\(:first-child\):not\(:last-child\) \{\s*\/\*rtl:ignore\*\/\s*text-align: right;/.test(theme),
  'Its figures and their headings share the right edge in both languages');
assert.ok(theme.includes('.jakh-project-control-table td .jakh-problem-number { padding-inline: 0; margin-inline: 0;'),
  'A red problem number keeps its figure on that edge');
console.log('List alignment: 21 assertions passed.');
