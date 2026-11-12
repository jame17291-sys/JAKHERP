import { createLandingServer } from '/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/website/server/index.mjs';
let accepted=0;
const server=createLandingServer({env:{PUBLIC_ORIGIN:'http://127.0.0.1:10411'},intake:async payload=>{if(payload.email!=='website-qa@example.invalid')return false;accepted++;console.log(JSON.stringify({localSyntheticIntakeAccepted:accepted,type:payload.type,language:payload.language}));return true;}});
server.listen(10411,'127.0.0.1',()=>console.log('Isolated synthetic form test listener 10411; no external delivery.'));
