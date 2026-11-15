import assert from 'node:assert/strict';
import { access, readFile } from 'node:fs/promises';
import test from 'node:test';
import { pageFile, ROUTES, SIGN_IN_HREFS } from '../scripts/site-routes.mjs';

const built=async route=>readFile(new URL(`../dist/client/${pageFile(route)}`,import.meta.url),'utf8');

test('every public page preserves all three sign-in destinations and has no stale software price',async()=>{
  for(const route of ROUTES){
    const html=await built(route);
    for(const url of Object.values(SIGN_IN_HREFS)) assert.ok(html.includes(`href="${url}"`),`${route.id}: ${url}`);
    // The superseded flat $7 offer must not return; $7 is now only the Enterprise pack's per-user rate.
    assert.ok(!/(?:\$7 USD per user|US\$7 per user|٧ دولارات أمريكية لكل مستخدم|7 دولارات أمريكية لكل مستخدم)/.test(html),route.id);
    assert.equal((html.match(/<h1\b/g)||[]).length,1,route.id);
    const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
    assert.equal(ids.length,new Set(ids).size,`${route.id}: duplicate IDs`);
  }
});

test('conversion paths lead to an actual form in both languages, with all internal targets resolvable',async()=>{
  const paths=new Set(ROUTES.map(r=>r.path));
  for(const route of ROUTES){
    const html=await built(route);
    for(const [,href] of html.matchAll(/href="([^"#?]+)(?:[?#][^"]*)?"/g)){
      if(/^\/(en|ar)\//.test(href))assert.ok(paths.has(href),`${route.id}: ${href}`);
    }
    if(['home','demo-form','contact-form'].includes(route.kind)){
      assert.ok(html.includes('id="enquiry-form"'),route.id);
      assert.equal((html.match(/<form\b/g)||[]).length,1,route.id);
      const honeypot=html.match(/<input\b[^>]*name="website"[^>]*>/)?.[0];
      assert.match(honeypot||'',/tabindex="-1"/i,route.id);
    }
  }
});

test('product evidence is versioned, optimized and present in the built site',async()=>{
  for(const name of ['portfolio','portfolio-ar','plant','documentation']){
    await access(new URL(`../dist/client/assets/product-${name}-20261104.webp`,import.meta.url));
  }
  for(const locale of ['en','ar']){
    const html=await built(ROUTES.find(r=>r.id===`${locale}.home`));
    assert.ok(html.includes('role="tablist"'));
    assert.ok(html.includes('id="preview-tab-portfolio"'));
    assert.ok(html.includes(`product-portfolio${locale==='ar'?'-ar':''}-20261104.webp`));
    assert.ok(html.includes(locale==='en'?'Fill in the form':'عبّئ النموذج'));
    assert.ok(html.includes(locale==='en'?'$10 USD':'١٠ دولارات'));
  }
});
