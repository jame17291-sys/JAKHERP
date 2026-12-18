/** Shared native-menu projection: no synthetic permissions or business actions. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
const source = fs.readFileSync(new URL('../addons/jakh_core/static/src/navigation.js', import.meta.url), 'utf8');
const { filterCatalogue, getAreaLinkHints, getAreaLinks, getModuleEntries, getSectionEntries, getFirstActionMenu, hasUniqueBranchAction, iconForMenu, normalizeSearch, searchMenus, withAppIcons } = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`);
const leaf = (id, actionID, name = `Menu ${id}`, xmlid = '') => ({ id, actionID, name, xmlid, childrenTree: [] });
// Since 30 October 2026 every area is an app (root menu) of its own.
const dashboard = leaf(2, 604, 'Dashboard', 'jakh_core.menu_dashboard');
const work = { id: 1, actionID: 604, name: 'My Work', xmlid: 'jakh_core.menu_construction', childrenTree: [dashboard] };
const orders = leaf(5, 800, 'Purchase Orders');
const requisitions = leaf(6, 801, 'Project requisitions');
const ordersGroup = { id: 4, name: 'Orders', childrenTree: [orders] };
const purchasing = { id: 3, actionID: 800, name: 'Purchasing', xmlid: 'jakh_core.menu_area_procurement', childrenTree: [requisitions, ordersGroup] };
const quality = leaf(8, 900, 'تقارير الجودة');
const noAction = { id: 7, name: 'Custom Screens', xmlid: 'jakh_designer.menu_custom_screens', childrenTree: [quality] };
const empty = { id: 9, name: 'Empty', childrenTree: [] };
const menus = new Map([work, dashboard, purchasing, requisitions, ordersGroup, orders, noAction, quality, empty].map((menu) => [menu.id, menu]));
let roots = [work, purchasing, noAction, empty];
const service = { getApps: () => roots, getMenuAsTree: (id) => menus.get(id) };
assert.deepEqual(getModuleEntries(service).map(({ id }) => id), [1, 3, 7], 'Every app with something to open, in order');
assert.equal(getModuleEntries(service)[1], purchasing, 'Original native objects/actions are preserved');
assert.deepEqual(getSectionEntries(service, 3).map(({ id }) => id), [6, 4], 'The sidebar shows the current app sections');
assert.deepEqual(getSectionEntries(service, null).map(({ id }) => id), [1, 3, 7], 'Without an app the sidebar lists the apps');
assert.equal(getFirstActionMenu(noAction), quality);
assert.equal(getFirstActionMenu({ childrenTree: [{ childrenTree: [orders] }] }), orders);
assert.equal(getFirstActionMenu({ childrenTree: [] }), null);
roots = [work, work];
assert.deepEqual(getModuleEntries(service).map(({ id }) => id), [1], 'Duplicate roots are listed once');
roots = [];
assert.deepEqual(getModuleEntries(service), []);
roots = [work, purchasing, noAction];
assert.equal(iconForMenu(purchasing), 'shopping_cart');
assert.equal(iconForMenu(work), 'home');
assert.equal(iconForMenu(ordersGroup), 'folder');
assert.equal(iconForMenu(orders), 'description');
// Native menus of one module no longer all share its icon: configuration, reports, vendors and products differ.
assert.equal(iconForMenu({ xmlid: 'purchase.menu_purchase_config', childrenTree: [{}] }), 'settings');
assert.equal(iconForMenu({ xmlid: 'purchase.purchase_report_main', childrenTree: [{}] }), 'bar_chart');
assert.equal(iconForMenu({ xmlid: 'purchase.menu_procurement_management_supplier_name' }), 'group');
assert.equal(iconForMenu({ xmlid: 'purchase.menu_purchase_products', childrenTree: [{}] }), 'widgets');
assert.equal(iconForMenu({ xmlid: 'purchase.menu_purchase_form_action' }), 'shopping_cart', 'orders keep the module icon');
// Menu search (Ctrl+K, "/") app rows get the home screen icons instead of one placeholder image.
const placeholder = { webIconData: '/web/static/img/default_icon_app.png' };
const commands = [
    { category: 'menu_items', name: 'Purchasing / Project requisitions', href: '/odoo/action-801' },
    { category: 'apps', name: 'My Work', className: '', href: '/odoo/action-604', props: placeholder },
    { category: 'apps', name: 'Purchasing', className: 'o_disabled_offline', href: '/odoo/action-800', props: placeholder },
    { category: 'apps', name: 'Unknown app', href: '/odoo/action-1', props: placeholder },
];
const iconRows = withAppIcons(commands, [work, purchasing, noAction]);
assert.equal(iconRows[0], commands[0], 'Menu entry rows stay native');
assert.deepEqual(iconRows[1].props, { webIcon: { icon: 'home', color: 'inherit' } }, 'Same icon as the home screen');
assert.equal(iconRows[1].className, 'jakh-command-app');
assert.equal(iconRows[1].href, '/odoo/action-604', 'Navigation is unchanged');
assert.deepEqual(iconRows[2].props, { webIcon: { icon: 'shopping_cart', color: 'inherit' } });
assert.equal(iconRows[2].className, 'o_disabled_offline jakh-command-app', 'Native offline state is kept');
assert.equal(iconRows[3], commands[3], 'An unmatched app keeps its native image');
assert.equal(commands[1].props, placeholder, 'Native commands are not mutated');
const twin = { ...purchasing, id: 30, xmlid: 'stock.menu_stock_root' };
assert.equal(withAppIcons(commands, [purchasing, twin])[2], commands[2], 'A label two apps share keeps its native image');
assert.equal(normalizeSearch('  أحمد   ٠١٢٣ '), 'احمد 0123', 'Arabic letter variants and digits fold');
assert.equal(normalizeSearch('مدرسةٌ'), 'مدرسه');
assert.deepEqual(searchMenus(service, 'purch orders').map(({ path }) => path), ['Purchasing / Orders / Purchase Orders']);
assert.deepEqual(searchMenus(service, 'requisitions').map(({ path }) => path), ['Purchasing / Project requisitions']);
assert.equal(searchMenus(service, 'purchasing')[0].path, 'Purchasing', 'The app itself ranks first');
assert.deepEqual(searchMenus(service, 'الجوده').map(({ path }) => path), ['Custom Screens / تقارير الجودة'], 'Arabic matches across variants');
assert.deepEqual(searchMenus(service, ''), []);

const savedDashboards = { id: 8, actionID: 42, name: 'Saved Dashboards', childrenTree: [leaf(9, 42)] };
assert.equal(hasUniqueBranchAction(savedDashboards), false, 'Do not add Open Saved Dashboards beside Dashboards');
assert.equal(hasUniqueBranchAction({ ...savedDashboards, actionID: '42' }), false, 'Native string and numeric IDs match');
assert.equal(hasUniqueBranchAction({ ...savedDashboards, childrenTree: [{ childrenTree: [leaf(10, 42)] }] }), false, 'Nested duplicates are reachable without an extra parent shortcut');
assert.equal(hasUniqueBranchAction({ ...savedDashboards, name: 'لوحات المعلومات المحفوظة' }), false, 'Independent of displayed language');
assert.equal(hasUniqueBranchAction({ ...savedDashboards, childrenTree: [leaf(11, 43)] }), true, 'Keep different actions even if they target the same model');
assert.equal(hasUniqueBranchAction({ ...savedDashboards, childrenTree: [{ ...leaf(11, 43), name: 'Saved Dashboards', actionPath: 'dashboards' }], actionPath: 'dashboards' }), true, 'Do not merge by name or path');
assert.equal(hasUniqueBranchAction({ ...savedDashboards, actionID: false }), false, 'Groups with no action have no shortcut');
assert.equal(hasUniqueBranchAction(leaf(12, 42)), false, 'Leaves use their regular link');
assert.equal(hasUniqueBranchAction({ id: 13 }), false, 'Empty menus have no shortcut');
const restricted = { ...savedDashboards, childrenTree: [leaf(14, 99)] };
assert.equal(hasUniqueBranchAction(restricted), true, 'Retain parent action when the matching child is permission-filtered out');
const originalTree = JSON.stringify(savedDashboards);
hasUniqueBranchAction(savedDashboards);
assert.equal(JSON.stringify(savedDashboards), originalTree, 'Native tree/actions remain unchanged');
const nested = { id: 15, actionID: 42, childrenTree: [savedDashboards] };
assert.equal(hasUniqueBranchAction(nested), false, 'Repeated actions through multiple branch levels still leave the leaf');
const uniqueNested = { id: 16, actionID: 50, childrenTree: [savedDashboards] };
assert.equal(hasUniqueBranchAction(uniqueNested), true, 'Unrelated parent action remains reachable');
const calendarSettings = { id: 17, actionID: 180, childrenTree: [leaf(18, 181)] };
assert.equal(hasUniqueBranchAction(calendarSettings, [leaf(19, 180), calendarSettings]), false, 'Calendar leaf replaces duplicate Open Configuration shortcut');
assert.equal(hasUniqueBranchAction(calendarSettings, [calendarSettings]), true, 'An inaccessible sibling must not suppress the only remaining action');
const otherBranch = { id: 20, actionID: 180, childrenTree: [leaf(21, 182)] };
assert.equal(hasUniqueBranchAction(calendarSettings, [calendarSettings, otherBranch]), true, 'Two non-leaf shortcuts cannot mutually suppress each other');
assert.equal(hasUniqueBranchAction(otherBranch, [calendarSettings, otherBranch]), true, 'Every unique branch remains reachable without a corresponding leaf');
const sidebarTemplate = fs.readFileSync(new URL('../addons/jakh_branding/static/src/sidebar.xml', import.meta.url), 'utf8');
assert.match(sidebarTemplate, /<li t-if="this\.hasUniqueBranchAction\(menu\)"/, 'Recursive sidebar template uses the duplicate guard');
// Reports hub search (R2, 31 October 2026): every word must appear in the entry or its subject.
const catalogue = [
    { key: 'project_cost', label: 'Project cost and forecast', entries: [
        { code: 'C01', name: 'Project cost & forecast (CVR)', purpose: 'Budget, commitments and margin', audience: 'Project managers', where: 'Reports › Project cost & forecast' },
        { code: 'C02', name: 'Budget vs committed vs actual by cost type', purpose: 'Revised budget by cost type', audience: 'Finance', where: 'Reports' }] },
    { key: 'commercial', label: 'Commercial', entries: [
        { code: 'K01', name: 'التغييرات', purpose: 'سجل التغييرات المعتمدة', audience: 'مهندسو حصر الكميات', where: 'التجاري' }] },
];
assert.equal(filterCatalogue(catalogue, ''), catalogue, 'An empty search keeps every section');
assert.deepEqual(filterCatalogue(catalogue, 'cost type').map((section) => section.entries.map(({ code }) => code)), [['C02']]);
assert.deepEqual(filterCatalogue(catalogue, 'c01').map(({ key }) => key), ['project_cost'], 'Codes match');
assert.deepEqual(filterCatalogue(catalogue, 'commercial')[0].entries.map(({ code }) => code), ['K01'], 'The subject matches its entries');
assert.deepEqual(filterCatalogue(catalogue, 'المعتمده').map(({ key }) => key), ['commercial'], 'Arabic letter variants fold');
assert.deepEqual(filterCatalogue(catalogue, 'finance margin'), [], 'Every word must match the same entry');
assert.equal(catalogue[0].entries.length, 2, 'Filtering does not change the loaded catalogue');
console.log('Area navigation: 59 assertions passed.');

// Area landing pages flatten sub-headings (demo walkthrough, 17 November 2026): one page reached under two
// sub-headings is listed once; two different pages with one name keep their sub-heading as a hint.
{
    const customers = leaf(101, 7001, 'Customers');
    const customersAgain = leaf(102, 7001, 'Customers');
    const products = leaf(103, 7002, 'Products');
    const productsAgain = leaf(104, 7002, 'Products');
    const salesSettings = leaf(105, 7003, 'Settings');
    const crmSettings = leaf(106, 7004, 'Settings');
    const quotations = leaf(107, 7005, 'Quotations');
    const orders = { id: 110, name: 'Orders', childrenTree: [quotations, customers] };
    const catalogue = { id: 111, name: 'Products', childrenTree: [products, customersAgain] };
    const salesConfig = { id: 112, name: 'Sales', childrenTree: [salesSettings, productsAgain] };
    const crmConfig = { id: 113, name: 'CRM', childrenTree: [crmSettings] };
    const section = { id: 100, name: 'Sales & Quotations', childrenTree: [orders, catalogue, salesConfig, crmConfig] };
    const links = getAreaLinks(section);
    assert.deepEqual(links.map(({ id }) => id), [107, 101, 103, 105, 106], 'each page once, in menu order');
    assert.deepEqual(links.map(({ name }) => name), ['Quotations', 'Customers', 'Products', 'Settings', 'Settings']);
    assert.deepEqual([...getAreaLinkHints(section, links)], [[106, 'CRM']], 'same name, different pages: the later one shows its sub-heading');
    assert.deepEqual(getAreaLinks({ id: 1, name: 'Empty', childrenTree: [] }), []);
    assert.deepEqual(getAreaLinks({ id: 2, name: 'Flat', childrenTree: [leaf(3, 9, 'Only'), { id: 4, name: 'No action', childrenTree: [] }] }).map(({ id }) => id), [3]);
}
console.log('Area page links passed');

