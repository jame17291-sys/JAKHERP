import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const source = readFileSync(new URL('../addons/jakh_operations/static/src/construction_dashboards.js', import.meta.url), 'utf8');
const Status = { Loading: 'Loading', Loaded: 'Loaded', Error: 'Error' };
class DashboardLoader {
    constructor(call) { this.orm = { call }; this.env = {}; this.dashboard = { status: 'NotLoaded' }; }
    _getDashboard() { return this.dashboard; }
    getModelConfig() { return {}; }
    _createSpreadsheetModel(snapshot) { return { snapshot }; }
    async _loadDashboardData() { this.nativeUsed = true; this.dashboard.status = Status.Loaded; }
}
class DashboardSearchModel { loadFavoritesForDashboard() {} }
const patch = (target, extension) => {
    const previous = Object.create(Object.getPrototypeOf(target), Object.getOwnPropertyDescriptors(target));
    Object.setPrototypeOf(extension, previous);
    Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
};
vm.runInNewContext(source.replace(/^import .*;$/gm, ''), { patch, DashboardLoader, DashboardSearchModel, Status });

let release;
const loader = new DashboardLoader(() => new Promise(resolve => { release = resolve; }));
const loading = loader._loadDashboardData(7);
assert.equal(loader.dashboard.status, Status.Loading, 'The UI must wait while the company-scoped request is pending');
release({ snapshot: { company: 'AED' }, revisions: [], translation_namespace: 'jakh_operations' });
await loading;
assert.equal(loader.dashboard.status, Status.Loaded);
assert.equal(loader.dashboard.model.snapshot.company, 'AED');
assert.equal(loader.dashboard.translationNamespace, 'jakh_operations');
const native = new DashboardLoader(async () => false);
await native._loadDashboardData(1);
assert.equal(native.nativeUsed, true, 'Existing upstream dashboards retain their loader');
const denied = new DashboardLoader(async () => { throw new Error('denied'); });
await assert.rejects(denied._loadDashboardData(9), /denied/);
assert.equal(denied.dashboard.status, Status.Error);
console.log('Construction dashboard loading, native fallback and error handling passed');
