import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const code=fs.readFileSync(new URL('../addons/jakh_core/static/src/guides.js',import.meta.url),'utf8')
 .replace(/^import .*;\n/gm,'').replace(/export /g,'');
const callbacks=[];
const context=vm.createContext({Component:class{},proxy:x=>x,useProps:()=>({}),standardActionServiceProps:{},
 registry:{category:()=>({add:()=>{}})},_t:x=>x,onWillStart:f=>callbacks.push(f),onWillDestroy:()=>{},useService:()=>{},getFirstActionMenu:x=>x});
vm.runInContext(code+'\nthis.Doc=JakhGuides;this.matches=documentationMatches;this.parts=guideParts;',context);
assert(context.matches('plant rate',['Internal plant rate cards']));
assert(context.matches('اليات',['آلِيّات']));
assert(!context.matches('plant bank',['Plant rates']));
const app=new context.Doc();
app.state.index={articles:[{key:'plant',title:'Plant',purpose:'Booking',steps:[],checks:[],terms:[]},{key:'reference',title:'Reference',steps:[],checks:[],terms:[]}],
 screens:[{id:1,title:'Rates',area_id:4,area:'Plant',article:'plant',keywords:'Standby rate'},{id:2,title:'Bank',area_id:5,area:'Finance',article:'reference',keywords:''}]};
app.state.query='standby';assert.equal(app.screens.length,1);
app.state.area='5';assert.equal(app.screens.length,0);
app.state.query='';app.state.area='all';
let resolvers=[];app.orm={call:()=>new Promise(resolve=>resolvers.push(resolve))};
let first=app.chooseScreen(1),second=app.chooseScreen(2);
resolvers[1]({id:2,tabs:[],children:[]});await second;resolvers[0]({id:1,tabs:[],children:[]});await first;
assert.equal(app.state.screen.id,2,'A late earlier request must not overwrite the selected screen');
let request=app.chooseScreen(1);app.chooseArticle('plant');resolvers[2]({id:1,tabs:[],children:[]});await request;
assert.equal(app.state.screen,null,'Choosing an article invalidates pending screen loads');
app.orm={call:async()=>{throw Error('denied');}};await app.chooseScreen(1);
assert.equal(app.state.screenFailed,true);assert.equal(app.state.loading,false);
let opened=[];app.menu={getAll:()=>[{id:1,actionID:30}],selectMenu:row=>opened.push(row.id)};
app.openScreen(999);assert.equal(opened.length,0,'Never open an unknown or hidden menu');
app.openScreen(1);assert.deepEqual(opened,[1]);
app.state.index.guides=[{key:'pay',mine:false,article:'plant',title:'Pay a supplier',shots:[{steps:[{number:1,text:'Press **Confirm**.'}]}],help:[]},
 {key:'count',mine:true,article:'reference',title:'Count stock',shots:[],help:[{title:'A label is missing',text:'Print it'}]}];
app.state.index.labels={yourGuides:'Your guides',otherGuides:'Other guides'};
assert.deepEqual(Array.from(app.guideGroups,group=>[group.title,group.rows[0].key].join()),['Your guides,count','Other guides,pay'],'The own guides come first');
app.state.query='confirm';assert.deepEqual(Array.from(app.guides,row=>row.key),['pay'],'The steps are searched too');
app.state.query='';app.state.area='4';assert.deepEqual(Array.from(app.guides,row=>row.key),['pay']);app.state.area='all';
app.state.screenId=1;app.chooseGuide('pay');assert.equal(app.state.screenId,null);assert.equal(app.guide.title,'Pay a supplier');assert(app.showsGuides);
app.chooseArticle('plant');assert(!app.showsGuides);assert.deepEqual(Array.from(app.articleGuides,row=>row.key),['pay']);
assert.deepEqual(JSON.parse(JSON.stringify(context.parts('Press **Confirm**.'))),[{text:'Press ',strong:false},{text:'Confirm',strong:true},{text:'.',strong:false}]);
console.log('Documentation search, role-safe navigation, stale requests, cancellation and error recovery passed.');
