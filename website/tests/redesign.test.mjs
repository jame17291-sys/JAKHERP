import assert from 'node:assert/strict';
import { access, readFile } from 'node:fs/promises';
import test from 'node:test';
import { pageFile, ROUTES, SIGN_IN_HREFS } from '../scripts/site-routes.mjs';
import { SCREEN_HEIGHT, SCREEN_NAMES, SCREEN_WIDTH, screenImage } from '../src/screens.js';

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
    // Website R15: the short homepage sends visitors to the demo form instead of embedding it.
    if(route.kind==='home')assert.ok(html.includes(`href="/${route.locale}/demo/#enquiry-form"`),route.id);
    if(['demo-form','contact-form'].includes(route.kind)){
      assert.ok(html.includes('id="enquiry-form"'),route.id);
      assert.equal((html.match(/<form\b/g)||[]).length,1,route.id);
      const honeypot=html.match(/<input\b[^>]*name="website"[^>]*>/)?.[0];
      assert.match(honeypot||'',/tabindex="-1"/i,route.id);
    }
  }
});

// WebP pixel size from its header (VP8, VP8L or VP8X), so the test needs no image library.
const webpSize=buffer=>{
  const kind=buffer.toString('ascii',12,16);
  if(kind==='VP8 ')return [buffer.readUInt16LE(26)&0x3fff,buffer.readUInt16LE(28)&0x3fff];
  if(kind==='VP8L'){const bits=buffer.readUInt32LE(21);return [(bits&0x3fff)+1,((bits>>14)&0x3fff)+1];}
  if(kind==='VP8X')return [buffer.readUIntLE(24,3)+1,buffer.readUIntLE(27,3)+1];
  throw new Error(`not a WebP: ${kind}`);
};

test('R15 screenshots are sharp: 1x and 2x WebP for every screen in both languages, served with srcset',async()=>{
  for(const name of SCREEN_NAMES)for(const locale of ['en','ar']){
    const {srcSet}=screenImage(name,locale);
    for(const [file,width] of srcSet.split(', ').map(item=>item.split(' ')).map(([file,w])=>[file,Number.parseInt(w)])){
      const bytes=await readFile(new URL(`../dist/client${file}`,import.meta.url));
      assert.deepEqual(webpSize(bytes),[width,width*SCREEN_HEIGHT/SCREEN_WIDTH],file);
      assert.ok(bytes.length<400*1024,`${file}: ${bytes.length} bytes`);
    }
  }
  for(const route of ROUTES){
    const html=await built(route);
    for(const [tag] of html.matchAll(/<img\b[^>]*\/assets\/product-[^>]*>/g)){
      assert.match(tag,/\ssrcset="[^"]+-1280\.webp 1280w, [^"]+-2560\.webp 2560w"/i,`${route.id}: ${tag.slice(0,100)}`);
      assert.match(tag,/\ssizes="[^"]+"/,route.id);
      assert.match(tag,/\swidth="1280" height="800"/,route.id);
      if(route.locale==='ar')assert.match(tag,/product-[a-z-]+-ar-20261115-1280\.webp/,`${route.id}: Arabic twin`);
    }
    // Only the R15 captures are referenced; the R14 and 4 November files are retained, not used.
    assert.doesNotMatch(html,/product-[a-z-]+-(?:20261104|20261115)\.webp/,route.id);
  }
});

test('product evidence is present in the built site',async()=>{
  for(const locale of ['en','ar']){
    // Website R15: the tabbed product preview lives on the Platform page; the homepage keeps one visual.
    const platform=await built(ROUTES.find(r=>r.id===`${locale}.platform`));
    assert.ok(platform.includes('role="tablist"'));
    assert.ok(platform.includes('id="preview-tab-portfolio"'));
    assert.ok(platform.includes('id="documentation"'));
    const html=await built(ROUTES.find(r=>r.id===`${locale}.home`));
    assert.ok(html.includes(`product-portfolio${locale==='ar'?'-ar':''}-20261115-1280.webp`));
    assert.ok(platform.includes('id="companies"'));
    assert.ok(html.includes(`href="/${locale}/platform/#companies"`));
    // 22 November 2026: no pricing on the site; the fourth section is People and payroll, shown as
    // part of the product (owner: no "new" or "next release" category; payroll and WPS listed).
    assert.ok(html.includes('class="people-ladder"'));
    assert.ok(html.includes(`href="/${locale}/people-payroll/"`));
    const people=await built(ROUTES.find(r=>r.id===`${locale}.people`));
    assert.ok(people.includes('id="people"')&&people.includes('(WPS)'));
    // The Platform page is a hub: links to its blocks and pages, and the five workflows in one tabbed block.
    assert.ok(platform.includes('class="container platform-hub"')&&platform.includes(`href="/${locale}/people-payroll/"`));
    assert.equal((platform.match(/class="platform-module"/g)||[]).length,5);
    assert.equal((platform.match(/class="platform-module" hidden=""/g)||[]).length,0);
    assert.equal((platform.match(/class="platform-module"[^>]* hidden=""/g)||[]).length,4);
    for(const key of ['home','platform','people','roles','whats-new','plant-equipment','gcc']){
      const page=await built(ROUTES.find(r=>r.id===`${locale}.${key}`));
      assert.ok(!/release-badge|Next release|next release|الإصدار القادم|not on the demo yet|not included yet/.test(page),`${locale}.${key}`);
    }
  }
});

test('the R15 homepage stays short: seven sections, one product visual, one form link, no embedded form',async()=>{
  for(const locale of ['en','ar']){
    const html=await built(ROUTES.find(r=>r.id===`${locale}.home`));
    const main=html.slice(html.indexOf('<main'),html.indexOf('</main>'));
    assert.equal((main.match(/<section\b/g)||[]).length,7,locale);
    assert.equal((main.match(/<img\b/g)||[]).length,1,locale);
    assert.equal((main.match(/<form\b/g)||[]).length,0,locale);
  }
});

test('AI review is described as released in checks-only mode, never as in preparation',async()=>{
  for(const route of ROUTES){
    const html=await built(route);
    assert.ok(!/In preparation · not yet released|Not yet available in the demo or on customer systems|قيد الإعداد · لم تُطلق بعد|غير متاحة بعد في العرض التجريبي/.test(html),route.id);
  }
  for(const locale of ['en','ar']){
    const platformHtml=await built(ROUTES.find(r=>r.id===`${locale}.platform`));
    assert.ok(platformHtml.includes(locale==='en'?'Released · checks only':'متاحة · فحوص فقط'),`${locale}.platform`);
    // The homepage AI tile (owner wording) links to the Platform page's full AI section.
    const home=await built(ROUTES.find(r=>r.id===`${locale}.home`));
    assert.ok(home.includes(`href="/${locale}/ai/"`)&&home.includes('MCP'),`${locale}.home`);
    const platform=await built(ROUTES.find(r=>r.id===`${locale}.ai`));
    assert.ok(platform.includes(locale==='en'?'no AI model is called':'لا يُستدعى أي نموذج ذكاء اصطناعي'));
  }
});
