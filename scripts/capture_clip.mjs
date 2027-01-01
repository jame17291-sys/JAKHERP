/* One clip of the manual, made frame by frame for scripts/capture_tasks.mjs: every frame is a sharp picture of the
   screen with a drawn pointer and the numbered caption, so it does not depend on how fast this computer is. A clip
   has no sound. Each step of the source is a list of [kind, control, value]: click, type, drag, choose, key or wait. */
import {spawnSync} from 'node:child_process';
import {mkdirSync, rmSync, writeFileSync} from 'node:fs';
import path from 'node:path';

const RATE = 12, BAR = 64;

/* Runs in the page: the pointer, the ring of a click and the caption bar. */
const stage = ({number, text, rtl, bottom, bar}) => {
    let layer = document.getElementById('jakh-stage');
    if (!layer) {
        layer = document.createElement('div');
        layer.id = 'jakh-stage';
        layer.style.cssText = 'position:fixed;inset:0;z-index:99999;pointer-events:none';
        layer.innerHTML = `<svg id="jakh-pointer" width="30" height="30" viewBox="0 0 24 24" style="position:absolute;left:0;top:0;filter:drop-shadow(0 1px 2px #0006)">
            <path d="M4 2l14 11-6.5 1L15 21l-3 1.3-3.5-7L4 19z" fill="#c2410c" stroke="#fff" stroke-width="1.5"/></svg>
            <div id="jakh-ring" style="position:absolute;width:44px;height:44px;margin:-22px;border:3px solid #c2410c;border-radius:50%;display:none"></div>
            <div id="jakh-caption" style="position:absolute;left:0;right:0;height:${bar}px;display:flex;align-items:center;gap:16px;padding:0 24px;background:#173d39;color:#fff;font:500 21px/1.3 'Noto Sans','Noto Sans Arabic',sans-serif">
            <b style="flex:none;width:36px;height:36px;border-radius:18px;background:#c2410c;text-align:center;font:700 19px/36px Arial,sans-serif"></b><span></span></div>`;
        document.body.append(layer);
    }
    const caption = document.getElementById('jakh-caption');
    caption.style.top = bottom - bar + 'px';
    caption.style.direction = rtl ? 'rtl' : 'ltr';
    caption.firstElementChild.textContent = number;
    caption.lastElementChild.textContent = text;
};

export async function film({page, base, task, language, out, view, open, press, marked, settle, pick}) {
    const clip = task.clip, name = `clip-${task.key}-${language}`, height = clip.height || 800, frames = path.join(out, name);
    rmSync(frames, {recursive: true, force: true});
    mkdirSync(frames, {recursive: true});
    await open(page, base, task, clip);
    for (const step of clip.click || []) await press(page, step);
    const labels = {}, shown = [], area = {x: 0, y: 0, width: view.width, height};
    let at = [view.width / 2, height / 2];
    const keep = async (seconds = 0) => {
        const file = path.join(frames, `${String(shown.length).padStart(4, '0')}.png`);
        await page.screenshot({path: file, clip: area, animations: 'disabled'});
        shown.push([file, Math.max(1 / RATE, seconds)]);
    };
    const point = spot => page.evaluate(([x, y]) => {
        const node = document.getElementById('jakh-pointer');
        if (node) node.style.transform = `translate(${x - 5}px, ${y - 3}px)`;
    }, spot);
    const glide = async (to, held) => {
        const steps = Math.max(5, Math.min(14, Math.round(Math.hypot(to[0] - at[0], to[1] - at[1]) / 60)));
        for (let step = 1; step <= steps; step++) {
            const share = step / steps, eased = share * share * (3 - 2 * share);
            const spot = [at[0] + (to[0] - at[0]) * eased, at[1] + (to[1] - at[1]) * eased];
            await page.mouse.move(...spot);
            await point(spot);
            if (held) await page.waitForTimeout(30);
            await keep();
        }
        at = to;
    };
    const ring = on => page.evaluate(([on, x, y]) => {
        const node = document.getElementById('jakh-ring');
        if (node) Object.assign(node.style, {display: on ? 'block' : 'none', left: x + 'px', top: y + 'px'});
    }, [on, ...at]);
    const middle = async mark => {
        let spot = await marked(page, mark, true);
        if (spot.top < 0 || spot.bottom > height - BAR) {
            await page.evaluate(by => {
                const node = [...document.querySelectorAll('.o_content, .jakh-scroll-root, .o_form_view_container, .o_list_renderer')].find(one => one.scrollHeight > one.clientHeight + 4);
                if (node) node.scrollTop += by;
            }, spot.top - 250);
            await page.waitForTimeout(200);
            spot = await marked(page, mark);
        }
        return [(spot.left + spot.right) / 2, (spot.top + spot.bottom) / 2];
    };
    for (const [index, step] of clip.steps.entries()) {
        let text = pick(clip.captions[index], language);
        for (const [whole, mark] of [...text.matchAll(/\{([^}]+)\}/g)]) {
            labels[mark] = (await marked(page, mark)).label;
            text = text.replace(whole, labels[mark]);
        }
        await page.evaluate(stage, {number: index + 1, text, rtl: language === 'ar', bottom: height, bar: BAR});
        await point(at);
        await keep(Math.max(1.2, text.length / 22));
        for (const [kind, mark, value, choose] of step) {
            if (kind === 'wait') { await keep(Number(mark)); continue; }
            if (kind === 'key') { await page.keyboard.press(mark); await settle(page); await keep(.6); continue; }
            await glide(await middle(mark));
            await ring(true); await keep(.25); await ring(false);
            if (kind === 'drag') {
                await page.mouse.down();
                await glide(await middle(value), true);
                await page.waitForTimeout(200);
                await page.mouse.up();
            } else if (kind === 'choose') await page.locator(mark.replace(/^css:/, '')).first().selectOption({index: Number(value)});
            else await page.mouse.click(...at);
            await settle(page);
            if (kind === 'type') {
                const input = page.locator(':focus'), letters = String(pick(value, language));
                for (let end = 1; end < letters.length; end += Math.ceil(letters.length / 10)) { await input.fill(letters.slice(0, end)); await keep(); }
                await input.fill(letters);
                if (choose) {
                    await page.waitForTimeout(900);
                    await keep(.5);
                    await page.locator('.o-autocomplete--dropdown-item, .o_select_menu_item').filter({hasText: letters}).first().click();
                } else await page.keyboard.press('Tab');
                await settle(page);
            }
            await page.evaluate(() => { for (const node of document.querySelectorAll('.o-tooltip')) node.style.display = 'none'; });
            const error = await page.evaluate(() => document.querySelector('.o_error_dialog, .o_notification.border-danger')?.innerText?.slice(0, 200));
            if (error) throw new Error(error);
            await keep(.7);
        }
        await keep(1.3);
    }
    const list = path.join(frames, 'frames.txt');
    writeFileSync(list, shown.map(([file, seconds]) => `file '${path.resolve(file)}'\nduration ${seconds.toFixed(3)}\n`).join('') + `file '${path.resolve(shown.at(-1)[0])}'\n`);
    const run = (...options) => {
        const made = spawnSync('ffmpeg', ['-y', '-v', 'error', ...options], {encoding: 'utf8'});
        if (made.status) throw new Error('ffmpeg: ' + made.stderr.slice(0, 300));
    };
    run('-f', 'concat', '-safe', '0', '-i', list, '-vf', `fps=${RATE},scale=1600:-2:flags=lanczos,format=yuv420p`, '-c:v', 'libvpx-vp9', '-crf', '36', '-b:v', '0',
        '-row-mt', '1', '-deadline', 'good', '-cpu-used', '3', '-g', '240', '-an', '-map_metadata', '-1', '-fflags', '+bitexact', path.join(out, name + '.webm'));
    run('-i', shown[Math.min(shown.length - 1, 1)][0], '-frames:v', '1', path.join(out, name + '.png'));
    rmSync(frames, {recursive: true, force: true});
    console.log('filmed', name, shown.reduce((sum, [, seconds]) => sum + seconds, 0).toFixed(1), 'seconds');
    return labels;
}
