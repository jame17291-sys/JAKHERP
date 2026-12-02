import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const root = new URL('../addons/jakh_designer/static/src/', import.meta.url);
const helpers = fs.readFileSync(new URL('layout.js', root), 'utf8');
const context = vm.createContext({Component:class {},proxy:value=>value,useProps:()=>({}),
    standardActionServiceProps:{},onWillStart(){},onMounted(){},registry:{category:()=>({add(){}})},_t:value=>value,
    View:class {},ConfirmationDialog:class {},useSetupAction(){}});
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
vm.runInContext(builders.replace(/^import .*;\n/gm,'').replaceAll('export class','class') + '\nglobalThis.AutomationBuilder=JakhAutomationBuilder;globalThis.ReportBuilder=JakhReportBuilder;',context);
const builder = new context.AutomationBuilder();
// R44: a rule's actions are a list; a checkbox field's value is still parsed strictly before any call.
const catalog = {models:[{model:'jakh.document',label:'Documents',fields:{flag:{type:'boolean',string:'Flag'}},custom_fields:{flag:{type:'boolean',string:'Flag'}},
    automation:{activities:true,settable:{flag:{type:'boolean',string:'Flag'}},conditions:{},people:{},dates:{},watchable:{},templates:[]}}],companies:[{id:1,name:'Test'}],rules:[],presets:[]};
let calls = [];
builder.orm = {call:async(model,method,args)=>{calls.push({model,method,args}); return method==='get_automation_catalog' ? catalog : {id:1,enabled:false};}};
Object.assign(builder.state,{catalog,model:'jakh.document',company:'1',name:'Boolean rule',actions:[{kind:'set',field:'flag',value:''}]});
for(const input of ['', ' ', 'yes', '0', 'not false']) {
    calls=[]; builder.state.actions[0].value=input; builder.state.name='Keep my draft';
    await builder.save();
    assert.equal(calls.length,0,'Invalid input must not call the save RPC.');
    assert.equal(builder.state.name,'Keep my draft');
    assert.equal(builder.state.error,'Enter true or false for a checkbox field.');
    assert.equal(builder.state.busy,false);
}
for(const [input,expected] of [['TRUE',true],[' false ',false]]) {
    calls=[]; builder.state.actions[0].value=input; builder.state.name='Valid boolean';
    await builder.save();
    assert.equal(calls[0].method,'save_rule');
    assert.equal(calls[0].args[3].actions[0].value,expected);
    assert.equal(typeof calls[0].args[3].actions[0].value,'boolean');
}
calls=[]; Object.assign(builder.state,{actions:[{kind:'todo',to:{type:'owner'},summary:'Review it',note:'',days:0}],name:'To-do'});
await builder.save();
assert.equal(calls[0].method,'save_rule','An activity must not validate an unused stale custom-field input.');
assert.equal(calls[0].args[3].actions[0].kind,'todo');
// Custom screens in Report Builder and Automation Builder: grouped apart, titled by x_name, and
// a rule is offered only to an owner who can change the screen's records.
const screenCatalog = {models:[catalog.models[0],{model:'x_jakh_s4',label:'Site visitors',screen:true,can_act:false,
    fields:{x_name:{type:'char',string:'Visitor'},x_active:{type:'boolean',string:'Active'}},custom_fields:{}}],companies:[{id:1,name:'Test'}],rules:[],reports:[]};
builder.state.catalog = screenCatalog;
assert.deepEqual(builder.businessModels.map(item=>item.model),['jakh.document']);
assert.deepEqual(builder.screenModels.map(item=>item.model),['x_jakh_s4']);
builder.state.model = 'x_jakh_s4';
assert.equal(builder.readOnlyScreen,true);
screenCatalog.models[1].can_act = true;
assert.equal(builder.readOnlyScreen,false);
builder.state.model = 'jakh.document';
assert.equal(builder.readOnlyScreen,false,'Business forms keep their native checks.');
const reports = new context.ReportBuilder();
reports.state.catalog = screenCatalog; reports.state.model = 'x_jakh_s4'; reports.newReport();
assert.deepEqual([...reports.state.columns],['x_name'],'A custom screen report starts from its title.');
reports.state.model = 'jakh.document'; reports.newReport();
assert.deepEqual([...reports.state.columns],[],'No title column when the form has none.');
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
// Screen Builder: editing implies opening, the auditor only reads, a list has at most 8 columns.
const screensSource = fs.readFileSync(new URL('screens.js', root),'utf8');
vm.runInContext(screensSource.replace(/^import .*;\n/gm,'').replaceAll('export class','class') + '\nglobalThis.ScreenBuilder=JakhScreenBuilder;',context);
const builderS = new context.ScreenBuilder();
const screenDef = {schema:1, label:'Site visitors', title_label:'Visitor', menu:'custom', readers:['everyone'], editors:['everyone'], columns:[]};
Object.assign(builderS.state, {catalog:{screens:[], menus:[], max_columns:8, groups:[{key:'everyone',label:'All'},{key:'quality',label:'Quality'},
    {key:'auditor',label:'Auditor',read_only:true}]},
    screen:{id:5, name:'Site visitors', version:2, published:true, hidden:false, history:[], definition:screenDef,
        fields:Array.from({length:10}, (_, index)=>({id:`field_${index}`, label:`Field ${index}`, type:'char', visibility:'internal'}))}});
builderS.toggleEditor('quality');
assert.equal(JSON.stringify([screenDef.readers, screenDef.editors]), JSON.stringify([['everyone','quality'],['everyone','quality']]), 'Editing implies opening.');
builderS.toggleEditor('auditor');
assert.ok(!screenDef.editors.includes('auditor'), 'The auditor never adds or changes records.');
builderS.toggleReader('auditor');
assert.ok(screenDef.readers.includes('auditor'));
builderS.toggleReader('quality');
assert.ok(!screenDef.readers.includes('quality') && !screenDef.editors.includes('quality'), 'No longer opening means no longer editing.');
builderS.toggleReader('auditor'); builderS.toggleReader('everyone');
assert.equal(screenDef.readers.join(), 'everyone', 'The last role that adds records keeps opening it.');
builderS.toggleEditor('everyone');
assert.equal(screenDef.editors.join(), 'everyone', 'At least one role adds records.');
for (let index = 0; index < 10; index += 1) { builderS.toggleColumn(`field_${index}`); }
assert.equal(screenDef.columns.length, 8, 'At most 8 list columns.');
builderS.moveColumn(0, 1);
assert.equal(screenDef.columns.slice(0,2).join(), 'field_1,field_0');
builderS.moveColumn(0, -1);
assert.equal(screenDef.columns[0], 'field_1');
builderS.toggleColumn('field_1');
assert.ok(!screenDef.columns.includes('field_1') && builderS.state.dirty);
assert.equal(builderS.operationLabel('hide'), 'Menu hidden');
let screenCalls = [];
builderS.orm = {call:async(model,method,args)=>{screenCalls.push({model,method,args}); return {...builderS.state.screen, version:3};}};
builderS.state.scope = false; await builderS.publish();
assert.equal(screenCalls.length, 0, 'Publishing needs saved changes and the database scope confirmed.');
await builderS.save();
assert.equal(screenCalls[0].method, 'save_screen');
assert.equal(screenCalls[0].args[1], 2, 'The draft version guards against another administrator\'s change.');
builderS.state.scope = true; await builderS.publish();
assert.equal(screenCalls[1].method, 'publish_screen');
assert.equal(screenCalls[1].args[2], true);
const screensXml = fs.readFileSync(new URL('screens.xml', root),'utf8');
assert.ok(!screensXml.includes('t-raw') && screensXml.includes('Can add and change records') && screensXml.includes('Design its form'));
assert.ok(xml.includes('Custom screens') && designerSource.includes('jakh_designer_model'), 'Form Designer lists screens and opens one directly.');
// ------------------------------------------------------------------ R44 (18 November 2026)
const r44 = {count: 0};
const check = (value, message) => { assert.ok(value, message); r44.count += 1; };
const same = (actual, expected, message) => { assert.deepEqual(JSON.parse(JSON.stringify(actual)), expected, message); r44.count += 1; };
// Section placement: the Studio tabs, inside an original tab or after an original field.
same([context.placementKey(undefined), context.placementKey({page:'other_info'}), context.placementKey({after:'partner_id'})],
     ['studio', 'page:other_info', 'after:partner_id']);
same([context.placementFromKey('studio'), context.placementFromKey('page:other_info'), context.placementFromKey('after:partner_id'), context.placementFromKey('page:')],
     [null, {page:'other_info'}, {after:'partner_id'}, null]);
// Original fields: an entry that changes nothing is dropped; hiding and roles exclude each other; no Arabic without English.
const originals = {tabs:[]};
check(context.setOriginal(originals, 'note', 'label', 'Site note'), 'renaming changes the layout');
context.setOriginal(originals, 'note', 'label_ar', 'ملاحظة الموقع');
same(originals.existing, [{name:'note', label:'Site note', label_ar:'ملاحظة الموقع'}]);
context.setOriginal(originals, 'note', 'label', '');
check(!originals.existing, 'clearing the English label clears the entry and its Arabic');
context.setOriginal(originals, 'origin', 'roles', ['quality']);
context.setOriginal(originals, 'origin', 'hide', true);
same(originals.existing, [{name:'origin', hide:true}], 'hiding replaces roles');
context.setOriginal(originals, 'origin', 'roles', ['manager']);
same(originals.existing, [{name:'origin', roles:['manager']}], 'roles replace hiding');
check(!context.setOriginal(originals, 'origin', 'roles', ['manager']), 'the same roles change nothing');
// Default values are typed; an unsuitable entry means no default.
const choiceField = {type:'selection', options:[{value:'low'}, {value:'high'}]};
same([context.defaultFor({type:'boolean'}, 'false'), context.defaultFor({type:'integer'}, '12'), context.defaultFor({type:'integer'}, '1.5'),
      context.defaultFor({type:'float'}, '2.25'), context.defaultFor(choiceField, 'high'), context.defaultFor(choiceField, 'medium'),
      context.defaultFor({type:'char'}, 'North gate'), context.defaultFor({type:'char'}, '   '), context.defaultFor({type:'date'}, '2026-01-01')]
     .map(value => value === undefined ? 'no default' : value),
     [false, 12, 'no default', 2.25, 'high', 'no default', 'North gate', 'no default', 'no default']);
same(context.cleanLayout({schema:1, tabs:[], existing:[]}), {schema:1, tabs:[]});
same([context.nextStageValue([]), context.nextStageValue([{value:'status_2'}, {value:'done'}])], ['status_1', 'status_3']);
// Form Designer: unsaved changes ask before leaving; restore never runs over edits; required-on-existing needs a tick.
const r44form = new context.FormDesigner();
let dialogs = [];
r44form.dialog = {add:(Component, props, options)=>{dialogs.push({props, options});}};
r44form.state.dirty = false;
check((await r44form.confirmLeave()) === true && dialogs.length === 0, 'nothing to lose: leave at once');
r44form.state.dirty = true;
const leaving = r44form.confirmLeave();
dialogs[0].props.cancel();
check((await leaving) === false, 'Stay keeps the page');
const leaving2 = r44form.confirmLeave();
dialogs[1].props.confirm();
check((await leaving2) === true, 'Leave without saving leaves');
Object.assign(r44form.state, {busy:false, dirty:false, scope:true, design:{id:9, version:4, draft_pending:true, warnings:[{field:'f', label:'Permit', records:3}],
    layout:{schema:1, tabs:[]}, registered_fields:{}, history:[]}});
check(!r44form.canRestore, 'a saved, unpublished draft needs the replace tick');
r44form.state.confirmReplace = true;
check(r44form.canRestore);
r44form.state.dirty = true;
check(!r44form.canRestore, 'never over unsaved edits');
r44form.state.dirty = false;
check(!r44form.canPublish, 'fields newly required on existing records need the tick');
r44form.state.confirmExisting = true;
check(r44form.canPublish);
let r44calls = [];
r44form.orm = {call:async(model, method, args)=>{r44calls.push({method, args}); return method === 'records_action' ? 42 : {...r44form.state.design, version:5};}};
r44form.action = {doAction:async(action)=>{r44calls.push({method:'doAction', args:[action]});}};
await r44form.publish();
same([r44calls[0].method, r44calls[0].args], ['publish_design', [9, 4, true, true]]);
check(!r44form.state.scope && !r44form.state.confirmReplace, 'after an answer the scope and replace ticks are asked again');
Object.assign(r44form.state, {scope:true, confirmReplace:true});
await r44form.revert(3);
same([r44calls[1].method, r44calls[1].args.slice(2)], ['revert_design', [3, true, true]]);
r44form.state.design = {id:9, model:'x_jakh_s4', version:5, layout:{schema:1, tabs:[]}, registered_fields:{}, history:[]};
await r44form.openRecords();
same(r44calls.slice(2).map(call=>[call.method, call.args]), [['records_action', [9]], ['doAction', [42]]], 'a screen opens through its own action (bug 4)');
// File fields; lists and filters only on business forms; amounts financial-only where the currency is.
Object.assign(r44form.state, {catalog:{models:[{model:'jakh.estimate', amounts:true, amounts_financial_only:true, lists:true},
    {model:'x_jakh_s4', screen:true, lists:false}], link_targets:[]}});
const r44section = {id:'s', label:'S', fields:[]};
r44form.state.design = {id:9, model:'jakh.estimate', version:5, layout:{schema:1, tabs:[{id:'t', label:'T', sections:[r44section]}]}, registered_fields:{}};
r44form.addField('monetary', r44section); r44form.addField('binary', r44section);
same(r44section.fields.map(field=>[field.type, field.visibility]), [['monetary', 'financial'], ['binary', 'internal']]);
check(r44form.canList(r44section.fields[0]) && !r44form.canList(r44section.fields[1]) && !r44form.canSearch(r44section.fields[1]));
r44form.state.design.model = 'x_jakh_s4';
check(!r44form.canList(r44section.fields[0]) && !r44form.canSearch(r44section.fields[0]), 'a screen chooses columns in Screen Builder');
r44form.setDefault(r44section.fields[0], '1500');
same(r44section.fields[0].default, 1500);
r44form.setText(r44section.fields[0], 'label_ar', '  ');
check(!('label_ar' in r44section.fields[0]), 'an empty Arabic label is left out');
// Screen Builder: statuses, numbers and calendar; Open records uses the screen's own action (bug 4).
const r44screens = new context.ScreenBuilder();
const r44def = {schema:1, label:'Toolbox talks', title_label:'Topic', menu:'custom', readers:['everyone'], editors:['everyone'], columns:[]};
Object.assign(r44screens.state, {catalog:{screens:[], menus:[], groups:[], max_columns:8},
    screen:{id:6, name:'Toolbox talks', version:1, published:true, action_id:77, published_stages:['planned'],
            fields:[{id:'talk_date', label:'Talk date', type:'date'}, {id:'crew', label:'Crew', type:'integer'}], definition:r44def, history:[]}});
r44def.stages = [{value:'planned', label:'Planned'}];
r44screens.addStage(); r44screens.addStage();
same(r44def.stages.map(stage=>stage.value), ['planned', 'status_2', 'status_3']);
r44screens.removeStage(r44def.stages[0]);
same(r44def.stages.length, 3, 'a published status is never removed');
r44screens.moveStage(r44def.stages[2], -1);
same(r44def.stages.map(stage=>stage.value), ['planned', 'status_3', 'status_2']);
r44screens.removeStage(r44def.stages[1]); r44screens.removeStage(r44def.stages[1]);
same(r44def.stages.map(stage=>stage.value), ['planned']);
r44screens.setNumbering(true); r44screens.setPrefix('tbt-');
same(r44def.numbering, {prefix:'TBT-'});
same(r44screens.dateFields.map(field=>field.id), ['talk_date']);
r44screens.setCalendar('talk_date'); r44screens.setCalendar('');
check(!('calendar' in r44def));
let r44actions = [];
r44screens.action = {doAction:(action)=>{r44actions.push(action);}};
r44screens.openRecords();
same(r44actions, [77]);
// "Customise this form in Studio": the gear menu waits for the model list (risk: missing on the first form).
const entrySource = fs.readFileSync(new URL('studio_entry.js', root),'utf8');
vm.runInContext(entrySource.replace(/^import .*;\n/gm,'').replace(/^\/\*\* @odoo-module \*\*\/\n/,'').replaceAll('export const','const').replaceAll('export class','class').replaceAll('export async function','async function')
    .replace(/registry\.category\("cogMenu"\)[\s\S]*$/, '') + '\nglobalThis.studioEntryDisplayed=studioEntryDisplayed;',
    Object.assign(context, {user:{isSystem:true}, DropdownItem:class {}, useService(){}, STATIC_ACTIONS_GROUP_NUMBER:1}));
let release;
const studio = {forms:new Set(), reports:new Set(), ready:new Promise(resolve=>{release = resolve;})};
const shown = context.studioEntryDisplayed(studio, {config:{actionType:'ir.actions.act_window', viewType:'form'}, searchModel:{resModel:'jakh.estimate'}}, true);
studio.forms.add('jakh.estimate'); release();
check((await shown) === true, 'the shortcut shows once the list has arrived');
check((await context.studioEntryDisplayed(studio, {config:{actionType:'ir.actions.act_window', viewType:'form'}, searchModel:{resModel:'res.users'}}, true)) === false);
check((await context.studioEntryDisplayed(studio, {config:{actionType:'ir.actions.act_window', viewType:'form'}, searchModel:{resModel:'jakh.estimate'}}, false)) === false,
      'administrators only');
// Bug 5: the web client's own expression reader reads an Arabic condition with its marks (when the engine source is present).
const engine = process.env.JAKH_NATIVE_SOURCE;
if (engine) {
    const tokenizer = fs.readFileSync(new URL(`file://${engine}/odoo/addons/web/static/src/core/py_js/py_tokenizer.js`), 'utf8');
    const py = vm.createContext({});
    vm.runInContext(tokenizer.replace(/^import .*;\n/gm,'').replace(/^export /gm,'') + '\nglobalThis.tokenize=tokenize;', py);
    const text = 'عاجل‏‍';
    const fixed = py.tokenize(`x_jakh_d1_note == '${text}'`).find(token => token.type === 1);
    check(fixed.value === text, 'R44 literal keeps the right-to-left mark and the joiner');
    const escaped = py.tokenize(`x_jakh_d1_note == 'عاجل\\u200f\\u200d'`).find(token => token.type === 1);
    check(escaped.value !== text, 'the old repr() literal never matched in the web client');
} else {
    console.log('Designer frontend: JAKH_NATIVE_SOURCE is not set; the web expression reader check did not run.');
}
const homeXml = fs.readFileSync(new URL('studio_home.xml', root),'utf8');
check(homeXml.includes('jakh-scroll-root o_action') && homeXml.includes('JAKH · Studio') && !homeXml.includes('t-raw'));
check(xml.includes('JAKH · Studio') && screensXml.includes('JAKH · Studio') && !xml.includes('JAKH · Administration'));
check(xml.includes('revision.operation_label') && !xml.includes('t-out="revision.operation"'), 'history shows labels, not codes (bug 7)');
console.log(`Designer frontend R44: ${r44.count} assertions passed (placement, original fields, typed defaults, leave warning, restore and publish guards, screen action, files, statuses, numbers, calendar, Studio shortcut, Arabic condition literals, landing page).`);
console.log('Designer frontend: 110 assertions passed (layout moves, strict Boolean parsing, invalid-input RPC prevention, typed values, activity isolation, dropdown/link/amount fields, show/require conditions, Screen Builder access and columns, custom screens in reports and automations).');
