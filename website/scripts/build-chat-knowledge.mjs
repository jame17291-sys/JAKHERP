// Public website and approved FAQ context, including the public workflow summaries. The private ERP handbook is never read here.
// Context stays outside dist/client; the optional free AI receives only selected public excerpts.
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const client = new URL('../dist/client/', import.meta.url);
import { FAQ_TOPICS } from '../src/chat-faq.js';
const output = new URL('../dist/chat/', import.meta.url);

const ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', '#39': "'" };
function decode(text) {
  return text.replace(/&(#x[0-9a-f]+|#\d+|[a-z0-9]+);/gi, (whole, name) => {
    if (name[0] === '#') {
      const code = name[1].toLowerCase() === 'x' ? parseInt(name.slice(2), 16) : Number(name.slice(1));
      return Number.isFinite(code) ? String.fromCodePoint(code) : whole;
    }
    return ENTITIES[name.toLowerCase()] ?? whole;
  });
}

/** The visible text of a page's <main>, keeping headings, list items and link targets. */
export function pageText(html) {
  const main = html.match(/<main\b[^>]*>([\s\S]*?)<\/main>/i);
  if (!main) throw new Error('A built page has no <main> element.');
  let body = main[1]
    .replace(/<(script|style|svg|template|noscript)\b[\s\S]*?<\/\1>/gi, ' ')
    .replace(/<(form)\b[\s\S]*?<\/\1>/gi, ' [form] ')
    .replace(/<h([1-4])\b[^>]*>/gi, (_, level) => `\n${'#'.repeat(Number(level))} `)
    .replace(/<\/h[1-4]>/gi, '\n')
    .replace(/<li\b[^>]*>/gi, '\n- ')
    .replace(/<a\b[^>]*href="([^"#]+)[^"]*"[^>]*>([\s\S]*?)<\/a>/gi, (_, href, label) => `${label} (${href})`)
    .replace(/<(?:p|div|section|tr|br|dt|dd|summary|details|article)\b[^>]*>/gi, '\n')
    .replace(/<[^>]+>/g, ' ');
  body = decode(body).replace(/[ \t ]+/g, ' ').replace(/ *\n */g, '\n').replace(/\n{2,}/g, '\n');
  return body.trim();
}

export function buildKnowledge({ routes, readPage }) {
  const pages = routes.pages;
  const parts = ['## Website pages in English and Arabic'];
  for (const page of pages) parts.push(`\n=== PAGE ${page.path} ===\n${pageText(readPage(page.file))}`);
  for (const topic of FAQ_TOPICS) for (const item of topic.questions) parts.push(`\n=== FAQ ${topic.id}/${item.id} ===\n${item.q.join(' / ')}\n${item.a.join('\n')}\nSearch: ${item.k}`);
  // The contact page shows the business email (owner, 15 December 2026); the assistant points to that page instead of
  // repeating an address, so the knowledge holds no email address.
  const EMAIL = '[\\w.+-]+@[\\w-]+(?:\\.[\\w-]+)+';
  const text = parts.join('\n')
    .replace(new RegExp(`${EMAIL} \\(mailto:[^)]*\\)`, 'gi'), 'the email on the contact page (/en/contact/)')
    .replace(new RegExp(`(?:mailto:)?${EMAIL}`, 'gi'), 'the email on the contact page');
  if (new RegExp(['o', 'doo'].join(''), 'i').test(text)) throw new Error('The chat knowledge must not name the platform foundation.');
  return { text: 'PUBLIC_WEBSITE_FAQ_ONLY_V1\n' + text, pages: pages.map(page => page.path) };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const routes = JSON.parse(readFileSync(new URL('site-routes.json', client), 'utf8'));
  const { text, pages } = buildKnowledge({ routes, readPage: file => readFileSync(new URL(file, client), 'utf8') });
  mkdirSync(output, { recursive: true });
  writeFileSync(new URL('knowledge.txt', output), text + '\n');
  console.log(JSON.stringify({ chatKnowledge: { pages: pages.length, characters: text.length } }));
}
