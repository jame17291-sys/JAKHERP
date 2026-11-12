import { createLandingServer } from '/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/website/server/index.mjs';
const server=createLandingServer({env:{PUBLIC_ORIGIN:'http://127.0.0.1:10410'}});
server.listen(10410,'127.0.0.1',()=>console.log('JAKH reviewed website build: http://127.0.0.1:10410/en/ — local-only, external enquiry delivery unconfigured.'));
