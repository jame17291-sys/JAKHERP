export function freshId(prefix = 'item') {
    return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

export function parseBooleanInput(value) {
    if (typeof value === 'boolean') { return value; }
    if (typeof value !== 'string') { throw new TypeError('Expected true or false.'); }
    const normalized = value.trim().toLowerCase();
    if (normalized === 'true') { return true; }
    if (normalized === 'false') { return false; }
    throw new TypeError('Expected true or false.');
}

export function moveWithin(items, id, delta) {
    const from = items.findIndex(item => item.id === id);
    const to = from + delta;
    if (from < 0 || to < 0 || to >= items.length) { return false; }
    items.splice(to, 0, items.splice(from, 1)[0]);
    return true;
}

export function moveField(layout, fieldId, sectionId, beforeId = null) {
    let source;
    let field;
    let target;
    for (const tab of layout.tabs) {
        for (const section of tab.sections) {
            if (section.id === sectionId) { target = section; }
            const found = section.fields.find(item => item.id === fieldId);
            if (found) { source = section; field = found; }
        }
    }
    if (!source || !target || beforeId === fieldId) { return false; }
    source.fields.splice(source.fields.indexOf(field), 1);
    const index = beforeId ? target.fields.findIndex(item => item.id === beforeId) : -1;
    target.fields.splice(index < 0 ? target.fields.length : index, 0, field);
    return true;
}

// Where a section goes (R44): the Studio tabs (no key), inside an original tab or after an original field.
export function placementKey(place) {
    if (place?.page) { return `page:${place.page}`; }
    if (place?.after) { return `after:${place.after}`; }
    return 'studio';
}

export function placementFromKey(key) {
    const [kind, ...rest] = String(key || '').split(':');
    const name = rest.join(':');
    if (kind === 'page' && name) { return {page: name}; }
    if (kind === 'after' && name) { return {after: name}; }
    return null;
}

// An original field renamed, hidden or shown only to some roles; an entry that changes nothing is dropped.
export function setOriginal(layout, name, key, value) {
    const existing = layout.existing || [];
    let entry = existing.find(item => item.name === name);
    if (!entry) { entry = {name}; existing.push(entry); }
    const before = JSON.stringify(entry);
    if (key === 'roles') {
        if (Array.isArray(value) && value.length) { entry.roles = [...value]; delete entry.hide; } else { delete entry.roles; }
    } else if (key === 'hide') {
        if (value) { entry.hide = true; delete entry.roles; } else { delete entry.hide; }
    } else if (typeof value === 'string' && value.trim()) {
        entry[key] = value;
    } else {
        delete entry[key];
        if (key === 'label') { delete entry.label_ar; }
    }
    const changed = JSON.stringify(entry) !== before;
    const kept = existing.filter(item => Object.keys(item).length > 1);
    if (kept.length) { layout.existing = kept; } else { delete layout.existing; }
    return changed;
}

// A typed default value from what was typed or chosen; undefined means "no default".
export function defaultFor(field, raw) {
    if (raw === '' || raw === null || raw === undefined) { return undefined; }
    if (field.type === 'boolean') { return raw === true || raw === 'true'; }
    if (field.type === 'integer') {
        const number = Number(raw);
        return Number.isInteger(number) && Math.abs(number) < 2 ** 31 ? number : undefined;
    }
    if (['float', 'monetary'].includes(field.type)) {
        const number = Number(raw);
        return Number.isFinite(number) && Math.abs(number) < 1e15 ? number : undefined;
    }
    if (field.type === 'selection') { return field.options.some(option => option.value === raw) ? raw : undefined; }
    if (['char', 'text'].includes(field.type)) { return String(raw).trim() ? String(raw) : undefined; }
    return undefined;
}

// The layout as saved: a detached copy without empty optional parts.
export function cleanLayout(layout) {
    const copy = JSON.parse(JSON.stringify(layout));
    if (copy.existing && !copy.existing.length) { delete copy.existing; }
    return copy;
}

// A new status's stored value: status_<n>, unused in this screen (its label is what people read).
export function nextStageValue(stages) {
    let number = stages.length + 1;
    while (stages.some(stage => stage.value === `status_${number}`)) { number += 1; }
    return `status_${number}`;
}
