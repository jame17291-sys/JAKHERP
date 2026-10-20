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
console.log('Designer frontend: 57 assertions passed (layout moves, strict Boolean parsing, invalid-input RPC prevention, typed values and activity isolation).');
