/** @odoo-module **/
/** Promote the already-visible employee record/directory leaves one level.
 * Native objects/actions, workspace filtering and administration branches stay intact.
 */
export function employeeShortcuts(entries) {
    return entries.flatMap(menu => {
        if (menu.xmlid !== "hr.menu_hr_root") return [menu];
        const direct = new Set(["hr.menu_hr_employee", "hr.menu_hr_employee_payroll"]);
        const children = menu.childrenTree || [];
        const promoted = children.filter(child => direct.has(child.xmlid) && child.actionID && !child.childrenTree?.length);
        if (!promoted.length) return [menu];
        const ids = new Set(promoted.map(child => child.id));
        const remaining = children.filter(child => !ids.has(child.id));
        // Keep the parent's own action; deduplication uses native action IDs.
        return [...promoted, ...(remaining.length || menu.actionID ? [{ ...menu, childrenTree: remaining }] : [])];
    });
}
