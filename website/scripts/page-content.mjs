import { readFile } from 'node:fs/promises';
import { ROUTES, NATIVE_SIGN_IN_HREF, alternateFor } from './site-routes.mjs';

let content;
async function allContent() {
  content ??= Promise.all(['articles', 'workflows'].map(async name => JSON.parse(
    await readFile(new URL(`./content/${name}.json`, import.meta.url), 'utf8'))));
  return content;
}

/** This module is build/dev-server only: never import it in the browser bundle. */
export async function loadPage(route) {
  if (!ROUTES.includes(route)) throw new Error('Select a canonical registry route.');
  const [articles, workflows] = await allContent();
  const article = route.articleSlug
    ? articles.find(item => item.slug === route.articleSlug && item.language === route.locale) : null;
  const found = route.workflowId ? workflows.find(item => item.id === route.workflowId) : null;
  const workflow = found ? {
    id: found.id, title: found.title[route.locale], buyer: found.buyer[route.locale],
    value: found.value[route.locale], capabilities: found.capabilities[route.locale],
    modules: found.modules, articleSlugs: found.articleSlugs, secondaryWorkflows: found.secondaryWorkflows,
  } : null;
  if (route.articleSlug && !article || route.workflowId && !workflow) throw new Error(`Missing content for ${route.id}`);
  return {
    ...route, article, workflow,
    alternatePath: alternateFor(route).path,
    nativeSignInHref: NATIVE_SIGN_IN_HREF,
  };
}
