import assert from 'node:assert/strict';
import {test} from 'node:test';
import {startCrm} from './helpers.mjs';
import {exportAll,restoreAll} from '../server/backup.mjs';
import {lifecycle} from '../server/lifecycle.mjs';
import {openDatabase,setSetting} from '../server/db.mjs';
import {join} from 'node:path';

async function setup({accepted=true,price}={}) {
  const c=await startCrm();await c.login();
  const d=(await c.request('POST','/api/deals',{company:{name:'Activation Review Contracting'},title:'ERP subscription',stage:'proposal',source:'referral',users:20,...(price?{price_cents:price}:{})})).data.id;
  const q=(await c.request('POST','/api/quotes',{deal_id:d})).data.id;
  let quote=(await c.request('GET',`/api/quotes/${q}`)).data.quote;
  quote=(await c.request('POST',`/api/quotes/${q}/status`,{version:quote.version,status:'sent'})).data.quote;
  if(accepted) await c.request('POST',`/api/quotes/${q}/status`,{version:quote.version,status:'accepted'});
  const deal=(await c.request('GET',`/api/deals/${d}`)).data.deal;
  const sub=(await c.request('POST',`/api/deals/${d}/won`,{version:deal.version,users:20,quote_id:q})).data.subscriptionId;
  const record=async()=>(await c.request('GET',`/api/customers/${sub}`)).data;
  async function activate(extra={}) {const s=(await record()).subscription;return c.request('POST',`/api/customers/${sub}/activate`,{version:s.version,start_date:'2026-11-05',term_months:12,...extra});}
  async function invoice({linked=true,amount=20000}={}) {
    const s=(await record()).subscription;
    const id=(await c.request('POST','/api/invoices',{company_id:s.company_id,...(linked?{subscription_id:sub}:{}),description:'ERP service',amount_cents:amount,currency:'USD'})).data.id;
    const row=(await c.request('GET',`/api/invoices/${id}`)).data.invoice;
    assert.equal((await c.request('POST',`/api/invoices/${id}/issue`,{version:row.version})).status,200);
    return id;
  }
  async function pay(id,amount=20000) {const s=(await record()).subscription;return c.request('POST','/api/payments',{company_id:s.company_id,amount_cents:amount,currency:'USD',reference:'SYNTHETIC-WIRE',allocations:[{invoice_id:id,amount_cents:amount}]});}
  return {...c,sub,q,d,record,activate,invoice,pay};
}

test('accepted order plus full allocated bank payment activates and leaves immutable API audit evidence',async()=>{
  const c=await setup();try {
    assert.equal((await c.record()).subscription.price_cents,1200,'20 users: Starter pack rate');
    assert.equal((await c.activate()).status,400);
    const id=await c.invoice();await c.pay(id,10000);
    assert.equal((await c.activate()).status,400,'partial payment does not unlock service');
    await c.pay(id,10000);assert.equal((await c.activate()).status,200);
    const r=await c.record();assert.equal(r.subscription.status,'active');
    assert.equal(r.lifecycle.activation_events.length,1);
    assert.equal(r.lifecycle.activation_events[0].invoice_id,id);
    assert.equal(r.lifecycle.activation_events[0].missing_conditions,'[]');
    assert.equal(r.lifecycle.activation_events[0].exception_reason,null);
  }finally{await c.stop();}
});

test('unrelated paid invoice and generic status/implementation edits cannot bypass activation',async()=>{
  const c=await setup();try {
    const id=await c.invoice({linked:false});await c.pay(id);
    assert.equal((await c.activate()).status,400);
    let r=await c.record();
    assert.equal((await c.request('PATCH',`/api/customers/${c.sub}`,{version:r.subscription.version,status:'active'})).status,400);
    await c.request('PATCH',`/api/customers/${c.sub}`,{version:r.subscription.version,implementation_stage:'complete'});
    r=await c.record();assert.equal(r.subscription.status,'onboarding');assert.equal(r.lifecycle.activation_events.length,0);
    assert.equal((await c.request('POST','/api/customers',{company_id:r.subscription.company_id,users:2,status:'active'})).status,400);
  }finally{await c.stop();}
});

test('admin exception needs a deliberate reason and preserves actor, missing conditions and nonremovable history',async()=>{
 const c=await setup({accepted:false});try{
   assert.equal((await c.activate({override:true,override_reason:'short'})).status,400);
   c.db.prepare("UPDATE users SET role='sales' WHERE email='owner@example.com'").run();
   assert.equal((await c.activate({override:true,override_reason:'Approved credit arrangement for this customer.'})).status,403);
   c.db.prepare("UPDATE users SET role='admin' WHERE email='owner@example.com'").run();
   assert.equal((await c.activate({override:true,override_reason:'Approved credit arrangement for this customer.'})).status,200);
   const r=await c.record();const e=r.lifecycle.activation_events[0];assert.equal(e.actor_role,'admin');assert.ok(e.actor_id);
   assert.deepEqual(JSON.parse(e.missing_conditions),['accepted order','fully paid first invoice']);
   assert.match(e.exception_reason,/credit arrangement/);
   const activity=r.activities.find(x=>x.body.startsWith('Activation exception'));
   assert.equal((await c.request('DELETE',`/api/activities/${activity.id}`,{})).status,400);
 }finally{await c.stop();}
});

test('a linked paid invoice still needs its accepted order; a later paid invoice cannot hide an unpaid first one',async()=>{
 const c=await setup({accepted:false});try{
   const first=await c.invoice();await c.pay(first);assert.equal((await c.activate()).status,400);
   let q=(await c.request('GET',`/api/quotes/${c.q}`)).data.quote;
   await c.request('POST',`/api/quotes/${c.q}/status`,{version:q.version,status:'accepted'});
   assert.equal((await c.activate()).status,200);
 }finally{await c.stop();}
 const d=await setup();try{await d.invoice();const second=await d.invoice();await d.pay(second);assert.equal((await d.activate()).status,400);}finally{await d.stop();}
});

test('new prices follow the user packs; negotiated quotations and an old saved default price survive restart',async()=>{
 const c=await setup({price:700});try{
   const settings=(await c.request('GET','/api/settings')).data;
   assert.equal(settings.default_price_cents,undefined,'one flat default price is no longer a setting');
   const quote=(await c.request('GET',`/api/quotes/${c.q}`)).data;
   assert.equal(quote.lines[0].unit_cents,700);
   setSetting(c.db,'default_price_cents','1200');const again=openDatabase(join(c.folder,'crm.sqlite'));again.close();
   assert.equal(c.db.prepare("SELECT value FROM settings WHERE key='default_price_cents'").get().value,'1200');
   assert.equal((await c.request('GET',`/api/quotes/${c.q}`)).data.lines[0].unit_cents,700);
 }finally{await c.stop();}
});

test('activation evidence survives JSON backup restore even when the original staff account is absent',async()=>{
 const c=await setup({accepted:false});let restored;
 try{
   await c.activate({override:true,override_reason:'Approved initial implementation on documented credit terms.'});
   const before=(await c.record()).lifecycle.activation_events[0];
   restored=openDatabase(join(c.folder,'restored.sqlite'));
   restoreAll(restored,exportAll(c.db,Date.now()));
   const sub=restored.prepare('SELECT * FROM subscriptions WHERE id=?').get(c.sub);
   const after=lifecycle({db:restored,now:Date.now()},sub).activation_events[0];
   assert.equal(after.actor_id,before.actor_id);assert.equal(after.actor_name,before.actor_name);
   assert.equal(after.exception_reason,before.exception_reason);
   assert.equal(after.missing_conditions,before.missing_conditions);
   assert.equal(restored.prepare("SELECT user_id FROM activities WHERE body LIKE 'Activation review: %'").get().user_id,null);
   const visible=(await c.record()).activities.find(x=>x.body.startsWith('Activation review:'));
   assert.doesNotMatch(visible.body,/schema|actor_user_id/);
 }finally{restored?.close();await c.stop();}
});
