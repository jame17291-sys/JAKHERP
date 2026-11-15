// Synthetic managed-onboarding rehearsal. No live OPS, email, payments or cloud APIs.
import assert from 'node:assert/strict';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {writeFileSync,mkdirSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {startCrm,submission} from '../tests/helpers.mjs';

const execFileAsync=promisify(execFile);
export async function runProvisioningProcess(command,args,options) {
 const pending=execFileAsync(command,args,options);
 // The operator-free runner uses generated secret files, never interactive
 // input. Docker's stdin attachment must receive EOF instead of an open pipe.
 pending.child?.stdin?.end();
 pending.child?.stderr?.on('data',chunk=>process.stderr.write(chunk));
 const child=await pending;
 return JSON.parse(child.stdout);
}

export async function rehearseOnboarding(provision) {
assert.equal(typeof provision,'function');
const crm=await startCrm();
const proof={scope:'synthetic managed customer onboarding; not live deployment',stages:[]};
async function call(method,path,body){const answer=await crm.request(method,path,body);assert.equal(answer.status,200,`${method} ${path}: ${JSON.stringify(answer.data)}`);return answer.data;}
try{
 await crm.login();
 await crm.intake(submission({company:'First Customer Rehearsal Contracting',email:'buyer@customer.example'}));
 const entries=await call('GET','/api/enquiries');
 assert.ok(entries.enquiries[0]);
 const enquiry=(await call('GET',`/api/enquiries/${entries.enquiries[0].id}`)).enquiry;proof.stages.push('website enquiry received');
 const wonDeal=await call('POST',`/api/enquiries/${enquiry.id}/convert`,{version:enquiry.version,company:{name:'First Customer Rehearsal Contracting'},contact:{name:'Customer Owner',email:'buyer@customer.example'},deal:{title:'ERP implementation',stage:'proposal',users:20}});
 const dealId=wonDeal.dealId;const q=(await call('POST','/api/quotes',{deal_id:dealId})).id;
 let quote=(await call('GET',`/api/quotes/${q}`)).quote;
 assert.equal((await call('GET',`/api/quotes/${q}`)).lines[0].unit_cents,1200);   // 20 users: the Starter pack, $12 per user
 quote=(await call('POST',`/api/quotes/${q}/status`,{version:quote.version,status:'sent'})).quote;
 await call('POST',`/api/quotes/${q}/status`,{version:quote.version,status:'accepted'});proof.stages.push('quotation issued and accepted as order');
 const deal=(await call('GET',`/api/deals/${dealId}`)).deal;
 const sub=(await call('POST',`/api/deals/${dealId}/won`,{version:deal.version,quote_id:q,users:20})).subscriptionId;
 const record=async()=>call('GET',`/api/customers/${sub}`);
 const inv=(await call('POST',`/api/quotes/${q}/invoice`,{kind:'invoice'})).id;
 let invoice=(await call('GET',`/api/invoices/${inv}`)).invoice;
 await call('POST',`/api/invoices/${inv}/issue`,{version:invoice.version});
 let c=await record();assert.equal((await crm.request('POST',`/api/customers/${sub}/activate`,{version:c.subscription.version})).status,400);
 await call('POST','/api/payments',{company_id:c.subscription.company_id,currency:'USD',amount_cents:invoice.amount_cents,method:'bank_transfer',reference:'SYNTHETIC-TRANSFER',allocations:[{invoice_id:inv,amount_cents:invoice.amount_cents}]});
 c=await record();await call('POST',`/api/customers/${sub}/activate`,{version:c.subscription.version,start_date:'2026-11-05',term_months:12});proof.stages.push('recorded transfer allocated; normal activation passed without exception');
 // This explicit operator action provisions the isolated environment. OPS itself never executes remote shell commands.
 const environment=await provision();
 assert.equal(environment.stage,'passed');
 for(const key of ['fresh_empty','owner_login_passed','database_isolation','restored_rows_and_sequences_match','restored_database_permissions_match','restored_application_files_match','restored_owner_login_passed','source_unchanged'])assert.equal(environment[key],true,key);
 proof.environment=environment;
 proof.stages.push('fresh database and owner enrolled; owner sign-in and isolation passed','matched database/files backup restored and reconciled');
 c=await record();
 for(const item of c.lifecycle.tasks.onboarding){
   if(item.automatic)continue;
   await call('POST',`/api/customers/${sub}/task`,{phase:'onboarding',key:item.key,done:true,note:`Synthetic operator acceptance; environment proof ${environment.dump_sha256}; this is not a real customer sign-off.`});
 }
 c=await record();await call('PATCH',`/api/customers/${sub}`,{version:c.subscription.version,implementation_stage:'complete'});
 c=await record();assert.equal(c.subscription.status,'active');assert.equal(c.subscription.implementation_stage,'complete');
 for(const key of ['tenant_setup','backups','owner_access','acceptance','go_live'])assert.ok(c.lifecycle.tasks.onboarding.find(x=>x.key===key).done);
 proof.stages.push('operator handoff and synthetic implementation acceptance recorded with evidence reference');
 proof.activation_events=c.lifecycle.activation_events.length;assert.equal(proof.activation_events,1);
 proof.status='passed';return proof;
}finally{await crm.stop();}
}

if(process.argv[1]===fileURLToPath(import.meta.url)){
 const image=process.argv[process.argv.indexOf('--image')+1];assert.match(image||'',/^sha256:[a-f0-9]{64}$/);
 const proof=await rehearseOnboarding(async()=>{
  return runProvisioningProcess('python3',['-B','scripts/check_fresh_customer_container.py','--image',image],{cwd:resolve('..'),encoding:'utf8',maxBuffer:8*1024*1024,timeout:35*60*1000});
 });
 mkdirSync('../work',{recursive:true});writeFileSync('../work/customer-onboarding-proof.json',JSON.stringify(proof,null,2)+'\n',{mode:0o600});console.log(JSON.stringify(proof,null,2));
}
