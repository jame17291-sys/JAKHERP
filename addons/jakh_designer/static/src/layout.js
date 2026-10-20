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
