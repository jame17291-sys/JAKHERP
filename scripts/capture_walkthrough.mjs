/* Takes the pictures of the walkthrough from a private copy of the sample company, never from a live system.

   JAKH_CAPTURE_URL=http://127.0.0.1:18069 JAKH_CAPTURE_PASSWORD=... node scripts/capture_walkthrough.mjs \
       --screens docs/walkthrough/screens.json --out docs/walkthrough/images [--only name,name] [--lang en,ar] [--width 1440,390]

   Every screen is opened by its permanent action name, so the list does not depend on record numbers. The script fails
   when a screen does not open, shows an error, is wider than the window or runs into a script error. */
import {createRequire} from 'node:module';
import {mkdirSync, readFileSync} from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const arg = (name, fallback) => {
    const at = process.argv.indexOf('--' + name);
    return at < 0 ? fallback : process.argv[at + 1];
};
const base = process.env.JAKH_CAPTURE_URL || 'http://127.0.0.1:18069';
if (!['127.0.0.1', 'localhost'].includes(new URL(base).hostname)) {
    throw new Error('Pictures are taken from a private local copy only.');
}
const password = process.env.JAKH_CAPTURE_PASSWORD;
if (!password) throw new Error('Set JAKH_CAPTURE_PASSWORD to the password of the private copy.');
const {chromium} = createRequire(import.meta.url)(process.env.JAKH_PLAYWRIGHT || 'playwright');
const only = arg('only', '').split(',').filter(Boolean);
const screens = JSON.parse(readFileSync(arg('screens', 'docs/walkthrough/screens.json'), 'utf8'))
    .filter(screen => !only.length || only.includes(screen.name));
const out = arg('out', 'docs/walkthrough/images');
const widths = arg('width', '').split(',').filter(Boolean).map(Number);
const languages = {en: 'en_US', ar: 'ar_001'};
const problems = [];

async function shoot(page, screen, language) {
    for (const width of widths.length ? widths : [screen.phone ? 390 : 1440]) {
        const label = `${screen.name} ${language} ${width}`;
        page.jakhLabel = label;
        await page.setViewportSize({width, height: width < 600 ? 844 : 900});
        await page.goto(`${base}/odoo/action-${screen.action}`);
        await page.waitForSelector('.o_action_manager .o_view_controller, .o_action_manager > .o_action > *, .modal .o_form_view', {timeout: 30000});
        if (screen.group) for (const head of await page.locator('.o_group_header').all()) await head.click();
        if (screen.open) {
            if (screen.search) {
                await page.locator('.o_searchview_input').fill(screen.search);
                await page.keyboard.press('Enter');
                await page.waitForTimeout(1500);
            }
            const row = page.locator('.o_data_row, .o_kanban_record:not(.o_kanban_ghost)').filter({hasText: screen.open === true ? '' : screen.open}).first();
            await row.locator('td.o_data_cell:not(.o_handle_cell)').first().or(row).first().click();
            await page.waitForSelector('.o_form_view', {timeout: 20000});
        }
        for (const step of screen.click || []) {
            await page.locator(step).first().click();
            await page.waitForTimeout(700);
        }
        if (screen.scroll) await page.locator(screen.scroll).first().scrollIntoViewIfNeeded();
        await page.waitForTimeout(700);
        await page.waitForSelector('.o_loading_indicator', {state: 'hidden', timeout: 20000}).catch(() => {});
        const seen = await page.evaluate(() => ({
            over: document.documentElement.scrollWidth - window.innerWidth,
            wide: [...document.querySelectorAll('.o_form_view .o_form_sheet_bg, .o_form_view .o_form_sheet')]
                .some(node => node.scrollWidth > node.clientWidth + 2),
            error: document.querySelector('.o_error_dialog, .o_dialog .modal-title.text-danger')?.innerText?.slice(0, 200),
            rtl: getComputedStyle(document.body).direction === 'rtl',
        }));
        if (seen.over > 0 || seen.wide) problems.push(`${label}: wider than the window`);
        if (seen.error) problems.push(`${label}: ${seen.error}`);
        if (seen.rtl !== (language === 'ar')) problems.push(`${label}: wrong direction`);
        const suffix = widths.length > 1 || (widths.length && width < 600) ? `-${width}` : '';
        await page.screenshot({path: path.join(out, `${screen.name}-${language}${suffix}.png`)});
        console.log('taken', label);
    }
}

mkdirSync(out, {recursive: true});
const browser = await chromium.launch();
const people = [...new Set(screens.map(screen => screen.person))];
for (const language of arg('lang', 'en,ar').split(',')) {
    for (const person of people) {
        const context = await browser.newContext({timezoneId: 'Asia/Dubai', deviceScaleFactor: 2});
        const page = await context.newPage();
        page.on('pageerror', error => problems.push(`${page.jakhLabel}: ${error.message.slice(0, 200)}`));
        await page.goto(base + '/web/login');
        await page.fill('input[name=login]', person);
        await page.fill('input[name=password]', password);
        await page.click('form.oe_login_form button[type=submit]');
        await page.waitForSelector('.o_main_navbar, .o_web_client', {timeout: 60000});
        const saved = await page.evaluate(async lang => {
            const uid = odoo.info?.uid ?? (await (await fetch('/web/session/get_session_info', {
                method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{"jsonrpc":"2.0","params":{}}'})).json()).result.uid;
            const answer = await fetch('/web/dataset/call_kw/res.users/write', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({jsonrpc: '2.0', params: {model: 'res.users', method: 'write', args: [[uid], {lang}], kwargs: {}}})});
            return (await answer.json()).result;
        }, languages[language]);
        if (!saved) throw new Error('The language could not be set for ' + person);
        for (const screen of screens.filter(row => row.person === person)) {
            await shoot(page, screen, language).catch(error => problems.push(`${screen.name} ${language}: ${error.message.split('\n')[0]}`));
        }
        await context.close();
    }
}
await browser.close();
if (problems.length) {
    console.error('PROBLEMS\n' + problems.join('\n'));
    process.exit(1);
}
