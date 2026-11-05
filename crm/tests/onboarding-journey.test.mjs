import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createServer} from 'node:http';
import {rehearseOnboarding,runProvisioningProcess} from '../scripts/rehearse-onboarding.mjs';

test('noninteractive provisioning closes unused child input',async()=>{
 const child="process.stdin.on('end',()=>console.log(JSON.stringify({input_closed:true})));process.stdin.resume();";
 const proof=await runProvisioningProcess(process.execPath,['-e',child],{encoding:'utf8',timeout:4000});
 assert.equal(proof.input_closed,true);
});

test('external provisioning leaves the local CRM event loop responsive',async()=>{
 const server=createServer((_req,res)=>res.end('available'));
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 try {
  const child="const r=await fetch(process.argv[1],{signal:AbortSignal.timeout(4000)});console.log(JSON.stringify({parent_available:(await r.text())==='available'}));";
  const proof=await runProvisioningProcess(process.execPath,['--input-type=module','-e',child,`http://127.0.0.1:${server.address().port}`],{encoding:'utf8',timeout:8000});
  assert.equal(proof.parent_available,true);
 } finally {await new Promise(resolve=>server.close(resolve));}
});

const fixture=()=>({stage:'passed',scope:'explicit unit fixture; not container acceptance',fresh_empty:true,owner_login_passed:true,database_isolation:true,restored_rows_and_sequences_match:true,restored_database_permissions_match:true,restored_application_files_match:true,restored_owner_login_passed:true,source_unchanged:true,dump_sha256:'a'.repeat(64)});

test('managed sale-to-acceptance orchestration uses real CRM APIs and an explicit provisioning handoff',async()=>{
 let calls=0;const result=await rehearseOnboarding(async()=>{calls++;return fixture();});
 assert.equal(calls,1);assert.equal(result.status,'passed');assert.equal(result.activation_events,1);
 assert.ok(result.stages.includes('website enquiry received'));
 assert.ok(result.stages.some(x=>x.includes('implementation acceptance')));
});

test('failed provisioning or missing owner-access proof cannot produce accepted journey evidence',async()=>{
 await assert.rejects(()=>rehearseOnboarding(async()=>{throw new Error('provisioning failed');}),/provisioning failed/);
 await assert.rejects(()=>rehearseOnboarding(async()=>({...fixture(),owner_login_passed:false})),/owner_login_passed/);
});
