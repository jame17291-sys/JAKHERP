import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { WORKFLOW_TOPICS } from '../src/chat-workflows.js';
import { WORKFLOW_GUIDE_STEPS } from '../src/workflow-guide-steps.js';
import { inlineParts } from '../src/chat-format.mjs';
import { pageFile, resolvePage } from '../scripts/site-routes.mjs';

const workflows = WORKFLOW_TOPICS.flatMap(({ questions }) => questions);
const decode = text => text.replace(/&#x27;|&#39;/g, "'").replace(/&amp;/g, '&').replace(/&quot;/g, '"');
const textOf = html => decode(html.replace(/<[^>]*>/g, ''));

test('all ERP answers link directly to matching bilingual procedures present in the built HTML', async () => {
  assert.deepEqual(Object.keys(WORKFLOW_GUIDE_STEPS).sort(),
    workflows.filter(item => item.id !== 'import-workbook').map(item => item.id).sort());
  const pages = new Map();
  for (const workflow of workflows) {
    for (const [language, locale] of ['en', 'ar'].entries()) {
      const links = workflow.a[language].split('\n').flatMap(line => inlineParts(line, locale)).filter(part => part.href);
      assert.equal(links.length, 1, workflow.id);
      const url = new URL(links[0].href, 'https://jakh.net');
      assert.equal(url.pathname, `/${locale}/${workflow.guidePage}/`);
      assert.equal(url.hash, `#guide-${workflow.id}`);
      const route = resolvePage(url.pathname);
      assert.ok(route, url.pathname);
      if (!pages.has(url.pathname)) {
        pages.set(url.pathname, await readFile(new URL(`../dist/client/${pageFile(route)}`, import.meta.url), 'utf8'));
      }
      const html = pages.get(url.pathname);
      const target = `id="${url.hash.slice(1)}"`;
      assert.equal(html.split(target).length - 1, 1, links[0].href);

      if (workflow.id === 'import-workbook') {
        const section = html.split(target)[1].split('</section>')[0];
        assert.equal((section.match(/<li\b/g) || []).length, 6);
        assert.match(textOf(section), language === 1 ? /نزّل المصنف/ : /Download the workbook/);
        continue;
      }

      const panel = html.split(target)[1].split('</details>')[0];
      assert.ok(textOf(panel).includes(workflow.q[language]), links[0].href);
      const steps = WORKFLOW_GUIDE_STEPS[workflow.id][language];
      assert.ok(steps.length >= 3);
      const rendered = [...panel.matchAll(/<li>(.*?)<\/li>/g)].map(match => textOf(match[1]));
      assert.deepEqual(rendered, steps, links[0].href);
    }
  }
});
