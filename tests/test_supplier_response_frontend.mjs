import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const context = vm.createContext({ Interaction: class {}, registry: { category: () => ({ add() {} }) } });
const source = fs.readFileSync(new URL('../addons/jakh_portal/static/src/supplier_response.js', import.meta.url), 'utf8');
vm.runInContext(source.replace(/^import .*;\n/gm, '').replace('export class', 'class') + '\nglobalThis.Form = SupplierResponse;', context);
const kind = { value: 'quote' };
const section = value => ({ dataset: { responseKind: value }, hidden: false, input: {}, querySelectorAll() { return [this.input]; } });
const quote = section('quote'), invoice = section('invoice'), rows = section('quote invoice');
const options = [{ value: '' }, { value: '1', dataset: { kind: 'quote' } }, { value: '2', dataset: { kind: 'invoice' } }];
const corrections = { value: '1', options, get selectedOptions() { return [options.find(o => o.value === this.value)]; } };
const correctionSection = {};
const form = new context.Form();
form.el = {
    querySelector(selector) { return selector === "[name='kind']" ? kind : selector === "[name='previous_id']" ? corrections : correctionSection; },
    querySelectorAll() { return [quote, invoice, rows]; },
};
form.start();
assert.equal(quote.hidden, false);
assert.equal(invoice.hidden, true);
assert.equal(invoice.input.disabled, true);
kind.value = 'invoice'; form.updateFields();
assert.equal(quote.hidden, true);
assert.equal(invoice.input.disabled, false);
assert.equal(corrections.value, '', 'changing kind clears an incompatible correction');
assert.equal(options[1].disabled, true);
assert.equal(options[2].disabled, false);
kind.value = 'message'; form.updateFields();
assert.equal(rows.hidden, true);
assert.equal(rows.input.disabled, true, 'a message does not submit stale line quantities');
assert.equal(corrections.disabled, true);
assert.equal(correctionSection.hidden, true);
console.log('Supplier response field and correction behavior passed');
