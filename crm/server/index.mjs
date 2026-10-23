// JAKH CRM server: node server/index.mjs (settings from the environment).
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';
import { createApp, VERSION } from './app.mjs';
import { openDatabase } from './db.mjs';
import { createMailer } from './mailer.mjs';
import { createNotifier } from './notify.mjs';
import { createPdfRenderer } from './pdf.mjs';

const env = process.env;
const db = openDatabase(env.CRM_DB || fileURLToPath(new URL('../crm-dev.sqlite', import.meta.url)));
const notify = createNotifier(env);
const mailer = createMailer(env);
const renderPdf = createPdfRenderer(env);
const handler = createApp({ db, env, notify, mailer, renderPdf, publicDir: fileURLToPath(new URL('../public', import.meta.url)) });
const server = createServer({ requestTimeout: 30_000, headersTimeout: 15_000 }, handler);
server.keepAliveTimeout = 65_000;
const host = env.HOST || '127.0.0.1';
const port = Number(env.PORT || 8090);

server.listen(port, host, () => {
  console.log(JSON.stringify({ event: 'crm_started', version: VERSION, host, port, notifications: Boolean(notify), email: Boolean(mailer), pdf: Boolean(renderPdf) }));
});

function stop() {
  server.close(() => {
    db.close();
    process.exit(0);
  });
  setTimeout(() => process.exit(0), 5000).unref();
}
process.on('SIGTERM', stop);
process.on('SIGINT', stop);
