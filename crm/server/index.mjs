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

// Every ten minutes: changed subscription states to the customer systems' AI connections; and the
// daily round (automatic invoices, reminders) after 07:00 UAE time, once a day.
const UAE = 4 * 3600 * 1000;
let busy = false;
setInterval(async () => {
  if (busy) return;
  busy = true;
  try {
    await handler.reportSubscriptions().catch(error => console.warn(JSON.stringify({ event: 'crm_subscription_report_failure', message: String(error?.message || '').slice(0, 200) })));
    const local = new Date(Date.now() + UAE);
    const day = local.toISOString().slice(0, 10);
    if (local.getUTCHours() < 7 || db.prepare('SELECT 1 FROM automation_runs WHERE day = ?').get(day)) return;
    const result = await handler.runDaily();
    console.log(JSON.stringify({ event: 'crm_daily_round', day, drafted: result.invoices_drafted, sent: result.invoices_sent, reminders: result.reminders }));
  } catch (error) {
    console.warn(JSON.stringify({ event: 'crm_daily_round_failure', message: String(error?.message || '').slice(0, 200) }));
  } finally {
    busy = false;
  }
}, 10 * 60 * 1000).unref();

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
