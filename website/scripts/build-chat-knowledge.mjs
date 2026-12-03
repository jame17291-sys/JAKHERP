// Builds the website chat assistant's knowledge (owner, 3 December 2026: "answer any question about
// JAKH ERP in details, provide referral link or documentation to the answer").
//
// Two sources, both already reviewed for publication:
// - every English page of this build (the <main> text, with its path), so answers match the site;
// - the ERP's bilingual handbook (addons/jakh_core/data/documentation/handbook.json), English text.
// The result is dist/chat/knowledge.txt, read only by the server (it is outside dist/client, so it is
// never served as a file). Arabic answers are written by the assistant from the same facts.
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const client = new URL('../dist/client/', import.meta.url);
const handbookUrl = new URL('../../addons/jakh_core/data/documentation/handbook.json', import.meta.url);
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

export function handbookText(handbook) {
  const blocks = [];
  for (const article of handbook.articles) {
    const lines = [`### ${article.title.en}`, article.purpose.en];
    for (const [label, key] of [['Steps', 'steps'], ['Checks and troubleshooting', 'checks']]) {
      if (article[key]?.en?.length) lines.push(`${label}:`, ...article[key].en.map(item => `- ${item}`));
    }
    const terms = article.terms?.en;
    if (Array.isArray(terms) && terms.length) {
      lines.push('Terms:', ...terms.map(term => typeof term === 'string' ? `- ${term}` : `- ${term.term ?? term.name}: ${term.definition ?? term.text ?? ''}`));
    }
    blocks.push(lines.join('\n'));
  }
  return blocks.join('\n\n');
}

export function buildKnowledge({ routes, readPage, handbook }) {
  const pages = routes.pages.filter(page => page.locale === 'en');
  const parts = ['## Website pages (English; every page also exists in Arabic at the same path with /ar/ instead of /en/)'];
  for (const page of pages) parts.push(`\n=== PAGE ${page.path} ===\n${pageText(readPage(page.file))}`);
  parts.push('\n## JAKH ERP handbook (the in-product documentation library, signed-in users only)', handbookText(handbook));
  const text = parts.join('\n');
  if (new RegExp(['o', 'doo'].join(''), 'i').test(text)) throw new Error('The chat knowledge must not name the platform foundation.');
  return { text, pages: pages.map(page => page.path) };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const routes = JSON.parse(readFileSync(new URL('site-routes.json', client), 'utf8'));
  const handbook = JSON.parse(readFileSync(handbookUrl, 'utf8'));
  const { text, pages } = buildKnowledge({ routes, handbook, readPage: file => readFileSync(new URL(file, client), 'utf8') });
  mkdirSync(output, { recursive: true });
  writeFileSync(new URL('knowledge.txt', output), text + '\n');
  console.log(JSON.stringify({ chatKnowledge: { pages: pages.length, articles: handbook.articles.length, characters: text.length } }));
}
