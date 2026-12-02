/** R45 demo pictures: the Directory and My team show each person's picture, fall back to initials only when the
 * picture cannot load, and never mirror a picture on Arabic (right-to-left) pages. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = (path) => fs.readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');
const widget = read('addons/jakh_resources/static/src/employee_avatar.js');
const widgetTemplate = read('addons/jakh_resources/static/src/employee_avatar.xml');
const teamTemplate = read('addons/jakh_resources/static/src/my_team.xml');
const teamScript = read('addons/jakh_resources/static/src/my_team.js');
const teamStyle = read('addons/jakh_resources/static/src/my_team.scss');
const interiorStyle = read('addons/jakh_branding/static/src/interior.scss');
const directoryViews = read('addons/jakh_resources/views/interior_views.xml');
const teamModel = read('addons/jakh_resources/models/my_team.py');

// The Directory (employee and public employee kanbans) shows the stored picture through the JAKH avatar widget.
for (const model of ['hr.employee', 'hr.employee.public']) {
    assert.match(directoryViews, new RegExp(`<field name="model">${model.replace('.', '\\.')}</field>`));
}
assert.equal((directoryViews.match(/<field name="image_256" widget="jakh_employee_avatar"\/>/g) || []).length, 2);

// The widget, run with stand-ins for the web client: a picture is shown when the record has one.
let registered;
const context = vm.createContext({
    Component: class { constructor() { this.props = { record: { resId: 7, resModel: 'hr.employee.public', data: {} }, name: 'image_256' }; } },
    proxy: (value) => value, useProps: (shape) => undefined, standardFieldProps: {},
    registry: { category: (name) => ({ add(key, value) { registered = [name, key, value]; } }) },
    imageUrl: (model, id, field) => `/web/image/${model}/${id}/${field}`, _t: (text) => text,
});
vm.runInContext(widget.replace(/^import .*;\n/gm, '').replace('export class', 'class') + '\nglobalThis.Avatar = EmployeeAvatar;', context);
assert.deepEqual(registered.slice(0, 2), ['fields', 'jakh_employee_avatar']);
assert.equal(JSON.stringify(registered[2].supportedTypes), '["binary"]');
const avatar = new context.Avatar();
avatar.props = { record: { resId: 7, resModel: 'hr.employee.public', data: { name: 'Layla Hassan', image_256: 'stored' } }, name: 'image_256' };
avatar.state = { failedURL: null };
assert.equal(avatar.url, '/web/image/hr.employee.public/7/image_256');
assert.equal(avatar.showPhoto, true, 'a stored picture is shown');
assert.equal(avatar.label, 'Layla Hassan', 'the picture is announced by the person\'s name');
avatar.imageFailed();
assert.equal(avatar.showPhoto, false, 'a picture that cannot load falls back to initials once');
assert.equal(avatar.initials, 'LH');
const empty = new context.Avatar();
empty.props = { record: { resId: 8, resModel: 'hr.employee.public', data: { name: 'خالد المنصوري', image_256: false } }, name: 'image_256' };
empty.state = { failedURL: null };
assert.equal(empty.url, null);
assert.equal(empty.showPhoto, null, 'no picture: no request, initials');
assert.equal(empty.initials, 'خا', 'Arabic initials');
assert.match(widgetTemplate, /<img t-if="this\.showPhoto" t-att-src="this\.url" t-att-alt="this\.label" t-on-error="this\.imageFailed" loading="lazy"\/>/);
assert.match(widgetTemplate, /<span t-else="" role="img" t-att-aria-label="this\.label">/);

// My team: every person links to their picture, read with the reader's own access (public employee avatar).
assert.match(teamModel, /'avatar': '\/web\/image\/hr\.employee\.public\/%s\/avatar_128' % person\.id/);
assert.match(teamTemplate, /<span class="jakh-team-avatar" aria-hidden="true"><img t-att-src="person\.avatar" alt="" loading="lazy" t-on-error="\(ev\) => this\.imageFailed\(ev\)"\/>/);
assert.match(teamScript, /classList\.add\("jakh-team-avatar-initials"\)/, 'a broken picture shows the initials, never retried');

// Pictures fill their frame and are never mirrored on right-to-left pages.
assert.match(interiorStyle, /\.jakh-employee-avatar img \{ width: 100%; height: 100%; object-fit: cover; \}/);
assert.match(teamStyle, /\.jakh-team-avatar \{[^}]*border-radius: 50%;[^}]*overflow: hidden;/s);
for (const [name, style] of [['my_team.scss', teamStyle], ['interior.scss', interiorStyle]]) {
    assert.doesNotMatch(style, /scaleX\(\s*-1\s*\)|rotateY\(\s*180deg\s*\)/, `${name} must not mirror pictures`);
}
console.log('demo pictures frontend: ok');
