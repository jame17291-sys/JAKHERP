import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const root = new URL('../addons/jakh_designer/static/src/', import.meta.url);
const helpers = fs.readFileSync(new URL('layout.js', root), 'utf8');
const context = vm.createContext({Component:class {},proxy:value=>value,useProps:()=>({}),
    standardActionServiceProps:{},onWillStart(){},registry:{category:()=>({add(){}})},_t:value=>value});
vm.runInContext(helpers.replaceAll('export function', 'function') + '\nglobalThis.api={moveWithin,moveField,parseBooleanInput};', context);
const {moveWithin, moveField, parseBooleanInput} = context.api;
const fields = [{id:'one'}, {id:'two'}, {id:'three'}];
assert.equal(moveWithin(fields,'one',-1),false);
assert.equal(moveWithin(fields,'one',1),true);
assert.deepEqual(fields.map(item=>item.id),['two','one','three']);
const layout = {tabs:[{sections:[{id:'left',fields},{id:'right',fields:[]}]}]};
assert.equal(moveField(layout,'one','right'),true);
assert.equal(fields.length,2);
assert.equal(layout.tabs[0].sections[1].fields[0].id,'one');
assert.equal(moveField(layout,'three','left','two'),true);
assert.deepEqual(fields.map(item=>item.id),['three','two']);
assert.equal(moveField(layout,'absent','right'),false);
assert.equal(moveField(layout,'three','absent'),false);
const xml = fs.readFileSync(new URL('designer.xml', root),'utf8');
assert.ok(!xml.includes('t-raw'));
assert.ok(xml.includes('Move field earlier') && xml.includes('Move to section'));
assert.ok(xml.includes('draggable="true"') && xml.includes('t-on-drop'));
for (const [input, expected] of [['true',true],['false',false],[' TRUE ',true],['\tFaLsE\n',false],[true,true],[false,false]]) {
    assert.equal(parseBooleanInput(input),expected);
}
for (const input of ['', ' ', 'yes', '0', 'falsey', undefined, null, 0, 1, {}]) {
    assert.throws(()=>parseBooleanInput(input));
}
const builders = fs.readFileSync(new URL('builders.js', root),'utf8');
vm.runInContext(builders.replace(/^import .*;\n/gm,'').replaceAll('export class','class') + '\nglobalThis.AutomationBuilder=JakhAutomationBuilder;',context);
const builder = new context.AutomationBuilder();
const catalog = {models:[{model:'jakh.document',label:'Documents',fields:{flag:{type:'boolean',string:'Flag'}},custom_fields:{flag:{type:'boolean',string:'Flag'}}}],companies:[{id:1,name:'Test'}],rules:[]};
let calls = [];
builder.orm = {call:async(model,method,args)=>{calls.push({model,method,args}); return method==='get_automation_catalog' ? catalog : {id:1,enabled:false};}};
Object.assign(builder.state,{catalog,model:'jakh.document',company:'1',name:'Boolean rule',updateField:'flag',actionKind:'custom_field'});
for(const input of ['', ' ', 'yes', '0', 'not false']) {
    calls=[]; builder.state.value=input; builder.state.name='Keep my draft';
    await builder.save();
    assert.equal(calls.length,0,'Invalid input must not call the save RPC.');
    assert.equal(builder.state.name,'Keep my draft');
    assert.equal(builder.state.error,'Enter true or false for a checkbox field.');
    assert.equal(builder.state.busy,false);
}
for(const [input,expected] of [['TRUE',true],[' false ',false]]) {
    calls=[]; builder.state.value=input; builder.state.name='Valid boolean';
    await builder.save();
    assert.equal(calls[0].method,'save_rule');
    assert.equal(calls[0].args[3].value,expected);
    assert.equal(typeof calls[0].args[3].value,'boolean');
}
calls=[]; Object.assign(builder.state,{actionKind:'activity',value:'',name:'To-do',summary:'Review it'});
await builder.save();
assert.equal(calls[0].method,'save_rule','An activity must not validate an unused stale custom-field input.');
assert.equal(calls[0].args[3].action,'activity');
// Dropdown, link and amount fields: offered only where they can work, with safe defaults.
const designerSource = fs.readFileSync(new URL('designer.js', root),'utf8');
vm.runInContext(designerSource.replace(/^import .*;\n/gm,'').replaceAll('export class','class') + '\nglobalThis.FormDesigner=JakhFormDesigner;',context);
const form = new context.FormDesigner();
const section = {id:'section_a', label:'A', fields:[]};
Object.assign(form.state, {catalog:{designs:[], models:[{model:'jakh.wbs',label:'WBS',amounts:false},{model:'jakh.estimate',label:'Tender studies',amounts:true}],
    link_targets:[{model:'res.partner',label:'Contact'}]},
    design:{id:1, model:'jakh.wbs', version:1, registered_fields:{}, layout:{schema:1, tabs:[{id:'tab_a', label:'A', sections:[section]}]}}});
assert.ok(!form.availableTypes.some(item=>item.type==='monetary'), 'No amount on a form without its own currency.');
form.addField('monetary', section);
assert.equal(section.fields.length,0);
form.addField('selection', section); form.addField('many2one', section);
assert.equal(JSON.stringify(section.fields[0].options),JSON.stringify([{value:'choice_1',label:'Choice 1'}]));
assert.equal(section.fields[1].target,'res.partner');
assert.equal(form.typeLabel('many2one'),'Link');
form.addChoice(section.fields[0]);
assert.equal(section.fields[0].options.map(option=>option.value).join(),'choice_1,choice_2');
form.removeChoice(section.fields[0],0); form.removeChoice(section.fields[0],0);
assert.equal(section.fields[0].options.map(option=>option.value).join(),'choice_2','A dropdown keeps at least one choice.');
form.state.design.registered_fields[section.fields[0].id] = {...section.fields[0]};
form.addChoice(section.fields[0]);
assert.equal(section.fields[0].options.length,1,'Published choices do not change.');
form.state.design.model='jakh.estimate';
assert.ok(form.availableTypes.some(item=>item.type==='monetary'));
form.state.catalog.link_targets=[];
assert.ok(!form.availableTypes.some(item=>item.type==='many2one'),'No link without an available target.');
assert.ok(xml.includes('Add choice') && xml.includes('Links to') && xml.includes('this.availableTypes'));
// Show and require conditions: chosen from suitable fields, never typed.
const conditional = new context.FormDesigner();
const fieldsC = [
    {id:'field_risk', label:'Risk', type:'selection', visibility:'internal', options:[{value:'low',label:'Low'},{value:'high',label:'High'}]},
    {id:'field_reason', label:'Reason', type:'char', visibility:'internal'},
    {id:'field_note', label:'Note', type:'text', visibility:'internal'},
    {id:'field_cost', label:'Cost', type:'float', visibility:'financial'},
    {id:'field_ok', label:'Checked', type:'boolean', visibility:'internal'}];
Object.assign(conditional.state, {catalog:{designs:[], link_targets:[], models:[{model:'jakh.estimate', label:'Tender studies', amounts:true,
    states:[{value:'draft',label:'Draft'},{value:'approved',label:'Approved'}]}]},
    design:{id:2, model:'jakh.estimate', version:1, registered_fields:{}, layout:{schema:1, tabs:[{id:'tab_c', label:'C', sections:[{id:'section_c', label:'C', fields:fieldsC}]}]}}});
const reason = fieldsC[1];
assert.equal(conditional.conditionFields(reason).map(item=>item.key).join(), 'field_risk,field_ok,state',
    'Not itself, not long text, not a financial-only field, and the status when the form shows it.');
assert.ok(conditional.conditionFields(fieldsC[3]).some(item=>item.key==='field_reason'), 'A financial field may depend on any field.');
conditional.setShowMode(reason, 'when');
assert.equal(JSON.stringify(reason.show_if), JSON.stringify({field:'field_risk', operator:'=', value:'low'}));
conditional.setConditionValue(reason, 'show_if', 'high');
assert.equal(reason.show_if.value, 'high');
conditional.setConditionOperator(reason, 'show_if', 'set');
assert.ok(!('value' in reason.show_if), '"is filled in" takes no value.');
conditional.setConditionOperator(reason, 'show_if', '>');
assert.equal(reason.show_if.operator, 'set', 'Only the operators that suit the field.');
conditional.setRequireMode(reason, 'always');
assert.equal(reason.require_if, 'always');
conditional.setRequireMode(reason, 'when'); conditional.setConditionField(reason, 'require_if', 'field_ok');
assert.equal(JSON.stringify(reason.require_if), JSON.stringify({field:'field_ok', operator:'=', value:true}));
conditional.setConditionValue(reason, 'require_if', 'false');
assert.equal(reason.require_if.value, false);
conditional.setConditionField(reason, 'require_if', 'state');
assert.equal(reason.require_if.value, 'draft');
conditional.setRequireMode(reason, 'never'); conditional.setShowMode(reason, 'always');
assert.ok(!('require_if' in reason) && !('show_if' in reason));
assert.equal(conditional.operatorsFor('many2one').join(), 'set,not_set');
assert.ok(xml.includes('jakh_designer.Condition') && xml.includes('Only when'));
console.log('Designer frontend: 85 assertions passed (layout moves, strict Boolean parsing, invalid-input RPC prevention, typed values, activity isolation, dropdown/link/amount fields, show/require conditions).');
