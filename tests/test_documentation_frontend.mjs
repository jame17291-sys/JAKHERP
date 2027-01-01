import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const code=fs.readFileSync(new URL('../addons/jakh_core/static/src/guides.js',import.meta.url),'utf8')
 .replace(/^import .*;\n/gm,'').replace(/export /g,'');
const context=vm.createContext({Component:class{},proxy:x=>x,useProps:()=>({}),standardActionServiceProps:{},
 registry:{category:()=>({add:()=>{}})},_t:x=>x,onWillStart:()=>{},onWillDestroy:()=>{},useService:()=>{},getFirstActionMenu:x=>x});
vm.runInContext(code+'\nthis.Doc=JakhGuides;this.matches=documentationMatches;this.parts=guideParts;this.contents=documentationContents;',context);
const plain=value=>JSON.parse(JSON.stringify(value));
assert(context.matches('plant rate',['Internal plant rate cards']));
assert(context.matches('اليات',['آلِيّات']));
assert(!context.matches('plant bank',['Plant rates']));
assert.deepEqual(plain(context.parts('Press **Confirm**.')),[{text:'Press ',strong:false},{text:'Confirm',strong:true},{text:'.',strong:false}]);

const index={role:false,labels:{menu:'Menu',screens:'Screens',guides:'Guides',concepts:'How it works'},
 articles:[{key:'plant',title:'Plant',purpose:'Booking',steps:[],checks:[],terms:[]},{key:'reference',title:'Reference',purpose:'',steps:[],checks:[],terms:[]}],
 screens:[{id:9,title:'Plant',names:['Plant'],area:'Plant',article:'plant',has_action:false,keywords:''},
  {id:1,title:'Rates',names:['Plant','Set-up','Rates'],area:'Plant',article:'plant',has_action:true,keywords:'Standby rate'},
  {id:3,title:'Rates again',names:['Plant','Rates again'],area:'Plant',article:'plant',has_action:true,keywords:''},
  {id:2,title:'Bank',names:['Finance','Bank'],area:'Finance',article:'reference',has_action:true,keywords:''}],
 pages:[{key:'rates',title:'Rates',purpose:'What a machine **costs**',path:['Plant','Set-up','Rates'],article:'plant',screens:[1,3]},
  {key:'secret',title:'Payroll',purpose:'Wages',path:['People','Payroll'],article:'reference',screens:[]}],
 guides:[{key:'pay',mine:false,article:'plant',title:'Pay a supplier',when:'Monthly',path:['Finance','Bills'],who:[],result:'',shots:[{picture:'a.webp',steps:[{number:1,text:'Press **Confirm**.'}]},{picture:'b.webp',steps:[]}],help:[]},
  {key:'count',mine:true,article:'reference',title:'Count stock',when:'Yearly',path:['Stores','Count'],who:[],result:'',shots:[],help:[{title:'A label is missing',text:'Print it'}]}]};
const contents=plain(context.contents(index));
assert.deepEqual(contents.map(area=>area.title),['Plant','Finance','People','Stores'],'The areas follow the side menu, then those of other people');
assert.deepEqual(contents[0].groups.map(group=>[group.title,group.rows.map(row=>[row.kind,row.key].join())]),[['Set-up',['page,rates']]],'Two menus of one page give one entry');
assert.equal(contents[1].groups[0].rows[0].kind,'screen','A screen without a page keeps its live reference');
assert.equal(contents[2].groups[0].rows[0].other,true,'A page outside the workspace can still be read');

const place=(screens,home)=>plain(context.contents({...index,articles:[{key:'stores',title:'Stores',home}],screens:screens.map((area,id)=>({id,title:'S'+id,names:[area,'S'+id],area,article:'stores',has_action:true}))})).find(area=>area.articles.length).title;
assert.equal(place(['Manufacturing','Stores','Stores']),'Stores','An article stands where most of its screens are');
assert.equal(place(['Manufacturing','Stores','Stores'],'My work'),'My work','unless it names its area');

const app=new context.Doc();app.props={};app.useIndex(index);
const keys=()=>plain(app.results.map(row=>row.key));
app.state.query='standby';assert.deepEqual(keys(),['rates']);
app.state.query='confirm';assert.deepEqual(keys(),['pay'],'The steps are searched too');
app.state.query='rates';assert.equal(keys()[0],'rates','A title comes before other matches');
app.state.query='';assert.deepEqual(keys(),[]);
assert.deepEqual(plain(app.mine.map(row=>row.key)),['count'],'The own guides come first');

let waiting=[];app.orm={call:(model,method,args)=>new Promise(resolve=>waiting.push({method,args,resolve}))};
const first=app.choose('screen',2),second=app.choose('page','rates');
assert.deepEqual(waiting.map(row=>row.method),['get_screen','get_page']);
waiting[1].resolve({key:'rates',setup:[],shots:[{picture:'x.webp',alt:'Rates'}],clip:null,example:'',after:'',mistakes:[],fields:[{rows:[]}],buttons:[],terms:[],related:[],tasks:[]});await second;
waiting[0].resolve({id:2,tabs:[],children:[]});await first;
assert.equal(app.state.page.key,'rates');assert.equal(app.state.screen,null,'A late earlier request must not replace the chosen page');
assert.equal(app.state.openArea,'Plant','The contents open at the page');
assert.deepEqual(plain(app.outline.map(row=>row.id)),['when','steps','fields'],'The outline lists only what the page has');
assert.deepEqual(plain(app.trail.map(row=>row.title)),['Plant','Set-up']);
assert.equal(app.pageScreen,1);assert.equal(app.beside(1).key,'reference');assert.equal(app.beside(-1).key,'plant');
const pending=app.choose('screen',2);app.choose('article','plant');waiting[2].resolve({id:2,tabs:[],children:[]});await pending;
assert.equal(app.state.screen,null,'Choosing an article cancels a pending screen');assert.equal(app.state.loading,false);
assert.deepEqual(plain(app.articleRows.map(row=>row.key)),['rates']);
app.orm={call:async()=>{throw Error('denied');}};await app.choose('screen',2);
assert.equal(app.state.failed,true);assert.equal(app.state.loading,false);

app.choose('guide','pay');assert.equal(app.guide.title,'Pay a supplier');
let used=0;const key=name=>app.onZoomKey({key:name,preventDefault:()=>used++,stopPropagation:()=>{}});
app.enlarge('a.webp');key('ArrowRight');assert.equal(app.pictures[app.state.zoom.at].src,'b.webp');
key('ArrowRight');assert.equal(app.state.zoom.at,0,'After the last picture comes the first');
key('Tab');key('Escape');assert.equal(app.state.zoom,null);assert.equal(used,3,'Other keys keep their meaning');

let opened=[];app.menu={getAll:()=>[{id:1,actionID:30}],selectMenu:row=>opened.push(row.id)};
app.openScreen(999);assert.equal(opened.length,0,'Never open an unknown or hidden menu');
app.openScreen(1);assert.deepEqual(opened,[1]);
app.props={action:{context:{jakh_article:'plant'}}};app.useIndex(index);assert.equal(app.article.title,'Plant','A screen can open its article directly');
console.log('Documentation contents, search, page outline, stale requests, enlarged pictures and role-safe navigation passed.');
