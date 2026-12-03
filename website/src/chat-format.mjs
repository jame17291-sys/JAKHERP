// Formatting of the website assistant's answers (R23): a small Markdown subset rendered as text,
// with links kept only to pages of this site (checked against the route list) or the demo ERP.
import { resolvePage } from '../scripts/site-routes.mjs';

/** A link the answer may carry: a page of this site (checked against the route list) or the demo ERP. */
export function safeChatHref(href, locale) {
  try {
    const url = new URL(href, 'https://jakh.net');
    if (url.origin === 'https://demo.jakh.net' && url.protocol === 'https:') return url.href;
    if (url.origin !== 'https://jakh.net') return null;
    let path = url.pathname.endsWith('/') ? url.pathname : `${url.pathname}/`;
    if (!resolvePage(path)) return null;
    if (locale === 'ar' && path.startsWith('/en/') && resolvePage(`/ar/${path.slice(4)}`)) path = `/ar/${path.slice(4)}`;
    return path + url.hash;
  } catch {
    return null;
  }
}

/** Inline Markdown subset: **bold** and [label](href). Everything else stays text (no HTML). */
export function inlineParts(text, locale) {
  const parts = [];
  const pattern = /\*\*([^*]+)\*\*|\[([^\]]{1,120})\]\(([^)\s]{1,300})\)/g;
  let last = 0, match;
  while ((match = pattern.exec(text))) {
    if (match.index > last) parts.push({ text: text.slice(last, match.index) });
    if (match[1]) parts.push({ bold: match[1] });
    else {
      const href = safeChatHref(match[3], locale);
      parts.push(href ? { link: match[2], href } : { text: match[2] });
    }
    last = pattern.lastIndex;
  }
  if (last < text.length) parts.push({ text: text.slice(last) });
  return parts;
}

/** Paragraphs and bullet lists from the answer's lines. */
export function answerBlocks(text) {
  const blocks = [];
  for (const raw of text.split('\n')) {
    const line = raw.trim();
    if (!line) { blocks.push(null); continue; }
    const item = line.match(/^(?:[-*•]|\d+[.)])\s+(.*)$/);
    const previous = blocks.at(-1);
    if (item) {
      if (previous?.list) previous.items.push(item[1]);
      else blocks.push({ list: true, ordered: /^\d/.test(line), items: [item[1]] });
    } else if (previous && !previous.list) previous.text += ' ' + line.replace(/^#+\s*/, '');
    else blocks.push({ text: line.replace(/^#+\s*/, '') });
  }
  return blocks.filter(Boolean);
}
