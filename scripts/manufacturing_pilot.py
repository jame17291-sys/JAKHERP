"""Generate a local, explicit native MRP experiment. Never edit the shipping inventory."""
import argparse
import copy
import json
from pathlib import Path

from build_lean_runtime import dependency_closure, discover_addons, validate_module_exclusions

ROOT = Path(__file__).resolve().parents[1]
BRIDGES = frozenset("""
mrp_account mrp_landed_costs mrp_product_expiry project_mrp project_mrp_account
project_mrp_sale project_mrp_stock_landed_costs purchase_mrp sale_mrp
""".split())


def pilot_profile(baseline, addons):
    base = dependency_closure(baseline['installedModules'], addons)
    validate_module_exclusions(baseline, base)
    if base & (BRIDGES | {'mrp'}) or addons['mrp']['manifest'].get('auto_install'):
        raise ValueError('Expected a manufacturing-free baseline and manual MRP')
    selected = base | {'mrp'}
    while True:
        prior = selected.copy()
        for name, addon in addons.items():
            manifest = addon['manifest']
            trigger = manifest.get('auto_install', False)
            if trigger is False or not manifest.get('installable', True):
                continue
            required = set(manifest.get('depends', []) if trigger is True else trigger)
            if required <= selected and required - base:
                selected.add(name)
        selected = dependency_closure(selected, addons)
        if prior == selected:
            break
    if selected - base != BRIDGES | {'mrp'}:
        raise ValueError('Review changed MRP dependencies and automatic bridges')
    result = copy.deepcopy(baseline)
    for name in ('mrp', 'project_mrp'):
        if not result['excludedOptionalModules'].pop(name, None):
            raise ValueError('Expected explicit manufacturing exclusions')
    validate_module_exclusions(result, selected)
    result['installedModules'] = sorted(selected)
    result['basis'] = 'Synthetic native manufacturing feasibility only. No deployment.'
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Root returned by prepare_source.py')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    inventory = json.loads((ROOT / 'deploy/runtime-modules.json').read_text())
    modules = discover_addons([args.source / 'odoo/addons', ROOT / 'addons'])
    profile = pilot_profile(inventory, modules)
    with args.output.open('x') as stream:
        json.dump(profile, stream, indent=2)
