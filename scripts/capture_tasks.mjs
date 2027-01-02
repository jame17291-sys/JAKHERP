/* Takes the pictures of the step-by-step guides and of the manual from private copies of the sample company, never
   from a live system.

   JAKH_CAPTURE_PASSWORD=... node scripts/capture_tasks.mjs --out <private folder> \
       --en http://127.0.0.1:18081 --ar http://127.0.0.1:18082 [--manual] [--no-clips] [--only key,key] [--part 0/3]

   docs/walkthrough/tasks/*.json (with --manual: docs/walkthrough/manual/*.json) says for each picture who is signed in, what is open and which control belongs to each
   step. The number of the step is drawn next to that control, and {} in the text of the step becomes the name the
   control really has on the screen, in that language. A guide can therefore not name a button that is not there: the
   script fails instead. scripts/build_tasks.py and scripts/build_manual.py write the result into the application. */
import {createRequire} from 'node:module';
import {mkdirSync, readFileSync, readdirSync, writeFileSync} from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import {film} from './capture_clip.mjs';

const arg = (name, fallback) => {
    const at = process.argv.indexOf('--' + name);
    return at < 0 ? fallback : process.argv[at + 1];
};
const sides = {en: arg('en'), ar: arg('ar')};
for (const url of Object.values(sides).filter(Boolean)) {
    if (!['127.0.0.1', 'localhost'].includes(new URL(url).hostname)) throw new Error('Pictures are taken from a private local copy only.');
}
const password = process.env.JAKH_CAPTURE_PASSWORD;
if (!password) throw new Error('Set JAKH_CAPTURE_PASSWORD to the password of the private copy.');
const {chromium} = createRequire(import.meta.url)(process.env.JAKH_PLAYWRIGHT || 'playwright');
const manual = process.argv.includes('--manual');
const folder = arg('tasks', manual ? 'docs/walkthrough/manual' : 'docs/walkthrough/tasks');
/* The manual is read on large screens: twice the pixels, on a window whose text stays readable. */
const view = manual ? {width: 1280, height: 1500, scale: 2} : {width: 1440, height: 1500, scale: 2};
const only = arg('only', '').split(',').filter(Boolean);
const [part, parts] = arg('part', '0/1').split('/').map(Number);
const out = arg('out');
mkdirSync(out, {recursive: true});
const tasks = readdirSync(folder).filter(name => name.endsWith('.json')).sort()
    .filter(name => !['menus.json', 'screens.json', 'labels.json', 'notes.json', 'left-out.json'].includes(name))
    .flatMap(name => JSON.parse(readFileSync(path.join(folder, name), 'utf8')))
    .filter(task => !only.length || only.includes(task.key));
if (manual) {
    // A page of the manual names its menu only; what the menu opens is known from the inventory.
    const known = new Map(JSON.parse(readFileSync(path.join(folder, 'menus.json'), 'utf8')).map(row => [row.menu, row]));
    for (const task of tasks) Object.assign(task, {action: known.get(task.menu)?.action, model: known.get(task.menu)?.model});
}
const problems = [];
/* Every text in the source is written as [English, Arabic]; a value that is the same in both is written once. */
const pick = (value, language) => Array.isArray(value) ? value[language === 'ar' ? 1 : 0] : value;

/* Runs in the page: finds the control a mark names, and the name it shows. */
const find = ({mark, reveal, manual}) => {
    const visible = node => node && node.getClientRects().length && getComputedStyle(node).visibility !== 'hidden';
    const dialogs = [...document.querySelectorAll('.modal .modal-content')].filter(visible);
    const root = dialogs.at(-1) || document.querySelector('.o_action_manager') || document.body;
    const all = selector => [...root.querySelectorAll(selector)].filter(visible);
    const text = node => (node?.innerText || node?.title || node?.getAttribute?.('aria-label') || node?.dataset?.tooltip || node?.placeholder || '')
        .replace(/\s+/g, ' ').replace(/[\s?]*$/, '').trim();
    const [kind, value] = [mark.split(':')[0], mark.slice(mark.indexOf(':') + 1)];
    let box = [], label;
    if (kind === 'new') box = all('.o_list_button_add, .o-kanban-button-new, .o_form_button_create, .o_control_panel_main_buttons button.btn-primary').slice(0, 1);
    else if (kind === 'save') { box = all('.o_form_button_save').slice(0, 1); label = box[0] && (box[0].dataset.tooltip || box[0].getAttribute('aria-label') || text(box[0])); }
    else if (kind === 'button') box = all(`button[name="${value}"], a[name="${value}"]`).slice(0, 1);
    else if (kind === 'tab') box = all(`.o_notebook .nav-link[name="${value}"]`).slice(0, 1);
    else if (kind === 'column') { const [field, column] = value.includes('.') ? value.split('.') : [null, value];
        box = all(`${field ? `.o_field_widget[name="${field}"] ` : ''}th[data-name="${column}"]`).slice(0, 1); }
    else if (kind === 'cell') { const [field, column, row] = value.split('.');
        const rows = all(`.o_field_widget[name="${field}"] .o_data_row`);
        const line = row === undefined ? rows.find(node => node.classList.contains('o_selected_row')) || rows[0] : rows[Number(row)];
        box = [line?.querySelector(`td[name="${column}"]`)].filter(visible);
        label = text(all(`.o_field_widget[name="${field}"] th[data-name="${column}"]`)[0]); }
    else if (kind === 'add') box = all(`.o_field_widget[name="${value}"] .o_field_x2many_list_row_add :is(a, button), .o_field_widget[name="${value}"] .o-kanban-button-new`).slice(0, 1);
    else if (kind === 'row') { box = all('.o_data_row, .o_kanban_record:not(.o_kanban_ghost)').slice(Number(value) || 0, (Number(value) || 0) + 1); label = '-'; }
    else if (kind === 'search') box = all('.o_searchview_input').slice(0, 1);
    else if (kind === 'gear') { box = all('.o_cp_action_menus button').slice(0, 1); label = '-'; }
    else if (kind === 'status') box = all(`.o_statusbar_status button[data-value="${value}"]`).slice(0, 1);
    else if (kind === 'field') {
        const widgets = all(`.o_field_widget[name="${value}"]`);
        const tag = widgets[0] && [...root.querySelectorAll('label')].find(node => visible(node) && node.htmlFor
            && widgets[0].querySelector(`[id="${CSS.escape(node.htmlFor)}"]`)) || all(`label[for^="${value}_"], label[for="${value}"]`)[0];
        // A field can stand twice on a form, in a warning above it too: the one beside the printed name is meant.
        const away = node => Math.abs(node.getBoundingClientRect().top - tag.getBoundingClientRect().top);
        const widget = tag ? widgets.sort((one, other) => away(one) - away(other))[0] : widgets[0];
        box = [tag, widget].filter(Boolean);
        // A field without a printed name, or whose labels are its choices, gets its name from the inventory of the manual.
        label = (manual && widget?.contains(tag) ? '' : text(tag)) || (manual ? '-' : widget?.querySelector('[placeholder]')?.placeholder);
    } else if (kind === 'filter') { box = all('.o_searchview_facet').slice(Number(value) || 0, (Number(value) || 0) + 1); label = '-'; }
    else if (kind === 'view') box = all(`.o_switch_view.o_${value}`).slice(0, 1);
    else if (kind === 'css') { box = all(value).slice(0, 1); if (!box.length) box = [...document.querySelectorAll(value)].filter(visible).slice(0, 1); }
    else throw new Error('Unknown mark ' + mark);
    if (!box.length) return null;
    // Part of a wide table may be beyond the edge of its frame.
    const hidden = () => { const one = box.at(-1).getBoundingClientRect();
        for (let node = box.at(-1).parentElement; node; node = node.parentElement) {
            const edge = node.getBoundingClientRect();
            if (getComputedStyle(node).overflowX !== 'visible' && (one.left < edge.left - 3 || one.right > edge.right + 3)) return true; }
        return false; };
    if (reveal && kind !== 'row' && hidden()) box.at(-1).scrollIntoView({block: 'nearest', inline: 'nearest'});
    const rects = box.map(node => node.getBoundingClientRect());
    if (kind === 'row') {   // The row of a wide table reaches beyond its frame: mark what can be seen of it.
        const frame = (box[0].closest('.o_list_renderer') || root).getBoundingClientRect(), one = rects[0];
        rects[0] = {left: Math.max(one.left, frame.left + 3), right: Math.min(one.right, frame.right - 3), top: one.top, bottom: one.bottom};
        return {label, hidden: false, ...rects[0]};
    }
    return {label: label || text(box[0]), hidden: hidden(), left: Math.min(...rects.map(r => r.left)), top: Math.min(...rects.map(r => r.top)),
            right: Math.max(...rects.map(r => r.right)), bottom: Math.max(...rects.map(r => r.bottom))};
};

async function signIn(browser, base, person, language) {
    const context = await browser.newContext({timezoneId: 'Asia/Dubai', viewport: {width: view.width, height: view.height}, deviceScaleFactor: view.scale});
    // Leaving a form with unsaved values would save them, and a picture must not add a record to the copy.
    await context.addInitScript(() => { navigator.sendBeacon = () => true; });
    // Live notifications are not needed, and each one keeps a connection of the small copy busy until it stops answering.
    await context.routeWebSocket(/websocket/, () => {});
    // Lists get the width of the side bar too.
    if (manual) await context.addInitScript(() => { try { localStorage.setItem('jakh.sidebar.collapsed.v1', 'true'); } catch { /* a page without storage */ } });
    const page = await context.newPage();
    await page.goto(base + '/web/login');
    await page.fill('input[name=login]', person === 'admin' ? person : 'view-as.' + person);
    await page.fill('input[name=password]', password);
    await page.click('form.oe_login_form button[type=submit]');
    await page.waitForSelector('.o_main_navbar, .o_web_client', {timeout: 60000});
    // The screen for the gate signs the person out; keep the way back in for the next picture.
    page.again = async () => {
        await page.goto(base + '/web/login');
        await page.fill('input[name=login]', person === 'admin' ? person : 'view-as.' + person);
        await page.fill('input[name=password]', password);
        await page.click('form.oe_login_form button[type=submit]');
        await page.waitForSelector('.o_main_navbar, .o_web_client', {timeout: 60000});
    };
    const menus = await page.evaluate(async () => (await fetch('/web/webclient/load_menus')).json());
    const paths = {};
    const walk = (id, names) => { const row = menus[id]; if (!row) return;
        const here = id === 'root' ? [] : [...names, row.name];
        if (row.xmlid) paths[row.xmlid] = here;
        for (const child of row.children || []) walk(child, here); };
    walk('root', []);
    if ((await page.evaluate(() => getComputedStyle(document.body).direction === 'rtl')) !== (language === 'ar')) throw new Error('The copy for ' + language + ' has another language');
    return {context, page, paths};
}

async function settle(page) {
    await page.waitForTimeout(500);
    await page.waitForSelector('.o_loading_indicator', {state: 'hidden', timeout: 15000}).catch(() => {});
}

const marked = async (page, mark, reveal) => {
    for (let round = 0; round < 12; round++) {
        const found = await page.evaluate(find, {mark, reveal, manual});
        if (found) return found;
        await page.waitForTimeout(250);
    }
    throw new Error('nothing on the screen for ' + mark);
};

async function press(page, mark) {
    const spot = await marked(page, mark, true);
    await page.mouse.click((spot.left + spot.right) / 2, (spot.top + spot.bottom) / 2);
    await settle(page);
}

/* Opens what a picture or a clip starts from: a list, a new record or the first record of a search. */
async function open(page, base, task, shot) {
    if (page.signedOut) { await page.again(); page.signedOut = false; }
    let record = '';
    if (shot.domain) {
        const ids = await page.evaluate(async ([model, domain, order]) => {
            const answer = await (await fetch(`/web/dataset/call_kw/${model}/search`, {method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({jsonrpc: '2.0', params: {model, method: 'search', args: [domain], kwargs: {limit: 1, order}}})})).json();
            if (answer.error) throw new Error(answer.error.data.message); return answer.result;
        }, [shot.model || task.model, shot.domain, shot.order || 'id']);
        if (!ids.length) throw new Error('no sample record for ' + JSON.stringify(shot.domain));
        record = '/' + ids[0];
    }
    // A list has many columns: a wider window shows them without scrolling sideways.
    if (manual) await page.setViewportSize({width: shot.width || (shot.domain || shot.new || shot.captions ? view.width : 1500), height: shot.height || view.height});
    await page.goto(`${base}/odoo/action-${shot.action || task.action}${shot.new ? '/new' : record}`);
    await page.waitForSelector('.o_action_manager .o_view_controller, .o_action_manager > .o_action > *, .modal .o_form_view, .o_dashboard, .o-mail-Discuss, [class*=SettingsClientAction], .o_hr_attendance_kiosk_mode, .o_hr_attendance_kiosk_mode_container', {timeout: 30000});
    page.signedOut = await page.locator('.o_hr_attendance_kiosk_mode, .o_hr_attendance_kiosk_mode_container').count() > 0;
    await settle(page);
}

async function shoot(page, base, task, number, shot, language, first, results) {
    if (!shot.stay) {
        await open(page, base, task, shot);
    }
    if (!shot.fillFirst) for (const step of shot.click || []) await press(page, step);
    for (const [mark, value, choose] of shot.fill || []) {
        if (mark === 'key') { await page.keyboard.press(value); await settle(page); continue; }
        await press(page, mark);
        const input = page.locator(':focus');
        const text = pick(value, language);
        if (await input.evaluate(node => node.matches('input:not([type=radio], [type=checkbox]), textarea'))) await input.fill(text);
        if (choose) { await page.waitForTimeout(900); await page.locator('.o-autocomplete--dropdown-item, .o_select_menu_item').filter({hasText: text}).first().click(); }
        else await page.keyboard.press('Tab');
        await settle(page);
    }
    if (shot.fillFirst) for (const step of shot.click || []) await press(page, step);
    if (shot.scroll) {
        const spot = await marked(page, shot.scroll);
        await page.mouse.move((spot.left + spot.right) / 2, 700);
        await page.mouse.wheel(0, spot.top - 250);
        await settle(page);
    }
    if (manual && !shot.width) {
        const more = await page.evaluate(() => { const list = document.querySelector('.o_action_manager > .o_action .o_list_renderer'); return list && !document.querySelector('.o_form_view') ? list.scrollWidth - list.clientWidth : 0; });
        if (more > 2) { await page.setViewportSize({width: Math.min(2100, page.viewportSize().width + more + 20), height: page.viewportSize().height}); await settle(page); }
    }
    const labels = {}, spots = [];
    for (const [mark] of shot.steps) if (mark) await marked(page, mark, true);
    for (const [at, step] of shot.steps.entries()) {
        const mark = step[0], text = step[language === 'ar' ? 2 : 1];
        if (mark) {
            const spot = await marked(page, mark);
            if (spot.hidden || spot.top < 0 || spot.bottom > (shot.height || view.height)) throw new Error('outside the picture: ' + mark);
            spots.push({...spot, number: first + at, row: mark.startsWith('row')});
            labels[mark] = spot.label;
        }
        for (const [, other] of text.matchAll(/\{([^}]+)\}/g)) labels[other] ??= (await marked(page, other)).label;
        if (text.includes('{}') && !mark) throw new Error('step without a control: ' + text);
    }
    const error = await page.evaluate(() => document.querySelector('.o_error_dialog, .o_notification.border-danger')?.innerText?.slice(0, 200));
    if (error) throw new Error(error);
    await page.mouse.move(0, view.height - 1);
    await page.waitForTimeout(250);
    const clip = await page.evaluate(({spots, keep, full}) => {
        document.activeElement?.blur();
        for (const node of document.querySelectorAll('.o_notification, .o-tooltip, .o-overlay-item:has(.o-tooltip)')) node.style.display = 'none';
        const rtl = getComputedStyle(document.body).direction === 'rtl';
        const layer = document.createElement('div');
        layer.id = 'jakh-marks';
        layer.style.cssText = 'position:fixed;inset:0;z-index:99999;pointer-events:none;direction:ltr';
        const dialog = [...document.querySelectorAll('.modal .modal-content')].filter(node => node.getClientRects().length).at(-1);
        const area = (dialog || document.querySelector(full ? 'body' : '.o_action_manager') || document.body).getBoundingClientRect();
        const used = [];
        for (const spot of spots) {
            const frame = document.createElement('div');
            frame.style.cssText = `position:absolute;left:${spot.left - 4}px;top:${spot.top - 3}px;width:${spot.right - spot.left + 8}px;height:${spot.bottom - spot.top + 6}px;border:2px solid #c2410c;border-radius:6px`;
            let x = rtl ? spot.right + 2 : spot.left - 26, y = spot.top - 14;
            while (used.some(([a, b]) => Math.abs(a - x) < 25 && Math.abs(b - y) < 25)) x += rtl ? -26 : 26;
            used.push([x, y]);
            const badge = document.createElement('div');
            badge.textContent = spot.number;
            badge.style.cssText = `position:absolute;left:${Math.max(area.left + 1, Math.min(area.right - 26, x))}px;top:${Math.max(1, y)}px;width:24px;height:24px;border-radius:12px;background:#c2410c;color:#fff;font:700 14px/24px Arial,sans-serif;text-align:center;box-shadow:0 0 0 2px #fff`;
            layer.append(frame, badge);
        }
        document.body.append(layer);
        const last = spots.length ? Math.max(area.top + 240, ...spots.map(spot => spot.bottom + (keep || (spot.row ? 220 : 60)))) : innerHeight;
        const pad = dialog ? 16 : 0;
        return {x: Math.max(0, area.left - pad), y: Math.max(0, area.top - pad), width: Math.min(innerWidth, area.width + 2 * pad),
                height: Math.min(innerHeight, area.bottom + pad, last) - Math.max(0, area.top - pad)};
    }, {spots, keep: shot.keep, full: shot.full});
    const name = `${task.key}-${number}-${language}`;
    await page.screenshot({path: path.join(out, name + '.png'), clip});
    if (process.env.JAKH_CAPTURE_DEBUG && language === 'ar') {
        const english = await page.evaluate(() => {
            const found = new Set(), walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
            while (walk.nextNode()) {
                const text = walk.currentNode.textContent.trim(), box = walk.currentNode.parentElement.getBoundingClientRect();
                if (/[A-Za-z]{3}/.test(text) && box.width && box.top < innerHeight) found.add(text);
            }
            for (const node of document.querySelectorAll('[placeholder]')) if (/[A-Za-z]{3}/.test(node.placeholder) && !node.value) found.add(node.placeholder);
            return [...found];
        });
        writeFileSync(path.join(out, `english-${name}.json`), JSON.stringify(english));
    }
    await page.evaluate(() => document.getElementById('jakh-marks')?.remove());
    for (const step of shot.then || []) await press(page, step);
    results.push({task: task.key, shot: number, language, labels});
    console.log('taken', name);
}

const browser = await chromium.launch();
await Promise.all(Object.entries(sides).filter(([, base]) => base).map(async ([language, base]) => {
    const people = new Map(), results = [], menus = {};
    try {
        for (const [index, task] of tasks.entries()) {
            if (index % parts !== part) continue;
            let first = 1;
            const shots = task.clip && !process.argv.includes('--no-clips') ? [...task.shots, {...task.clip, film: true, steps: []}] : task.shots;
            for (const [number, shot] of shots.entries()) {
                shot.person ??= task.person;
                try {
                    if (!people.has(shot.person)) {
                        // An open screen takes memory: keep the last few people signed in, not all of them.
                        if (people.size === 3) {
                            const [first] = people.keys();
                            await people.get(first).page.context().close();
                            people.delete(first);
                        }
                        people.set(shot.person, await signIn(browser, base, shot.person, language));
                    }
                    const {page, paths} = people.get(shot.person);
                    page.setDefaultTimeout(20000);
                    if (paths[task.menu]) menus[task.key] = paths[task.menu];
                    if (shot.film) results.push({task: task.key, shot: 'clip', language, labels: await film({page, base, task, language, out, view, open, press, marked, settle, pick})});
                    else await shoot(page, base, task, number + 1, shot, language, first, results);
                } catch (error) {
                    problems.push(`${task.key} ${number + 1} ${language}: ${error.message.split('\n')[0].slice(0, 220)}`);
                    if (process.env.JAKH_CAPTURE_DEBUG) await people.get(shot.person)?.page.screenshot({path: path.join(out, `FAILED-${task.key}-${number + 1}-${language}.png`)}).catch(() => {});
                }
                first += shot.steps.length;
            }
            const labels = Object.fromEntries(results.filter(row => row.task === task.key).map(row => [row.shot, row.labels]));
            writeFileSync(path.join(out, `labels-${language}-${task.key}.json`), JSON.stringify({menu: menus[task.key], labels}));
            if (!menus[task.key]) problems.push(`${task.key} ${language}: the menu ${task.menu} is not there for ${shots.map(shot => shot.person)}`);
        }
    } catch (error) { problems.push(`${language}: ${error.message.split('\n')[0]}`); }
}));
await browser.close();
if (problems.length) {
    console.error('PROBLEMS\n' + problems.join('\n'));
    process.exit(1);
}
