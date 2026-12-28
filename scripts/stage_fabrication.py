"""Register optional fabrication in the private, single-profile work/pilot build only."""
import json
import shutil
import tempfile
import argparse
from build_lean_runtime import build_runtime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Documents with a tracked status, and why none of them is a bulk spreadsheet import.
HISTORY = ('release', 'replacement', 'rework', 'scrap', 'waste', 'adjustment', 'loss', 'reversal', 'transfer', 'relabel', 'notice', 'custody')
REASONS = {
    'demand': 'an approved allocation', 'release': 'controlled engineering', 'inspection': 'independent lot evidence',
    'installation': 'verified site issue', 'replacement': 'an authorised rejection or scrap',
    'scrap': 'a second person and a posted stock movement', 'waste': 'a carrier, a transfer note and evidence',
    'alternate': 'an approved bill of materials', 'substitution': 'an approved alternate and an open order',
    'part': 'an approved recipe level', 'share': 'an approved location quantity', 'revision': 'an approved change',
    'lot': 'an independent inspector', 'criterion': 'a drawing or specification clause',
    'measurement': 'an inspector and a test record', 'stoppage': 'a report from the workshop',
    'rework': 'an inspector, a repair method and an approval', 'rework.material': 'its rework request',
    'rework.step': 'its rework request',
    'cost': 'posted stock and journals', 'adjustment': 'a price change found in posted records',
    'adjustment.line': 'its posted correction',
    'loss': 'a finished repair or a reversed order', 'reversal': 'a completed order and a second person',
    'transfer': 'another batch and a second manager',
    'relabel': 'an undecided lot and its label record', 'relabel.line': 'its relabelling record',
    'notice': 'a supplier notice and the stock history', 'notice.line': 'the stock history of a recalled lot',
    'custody': 'a delivery note and a posted transfer', 'custody.receipt': 'a posted transfer',
}


def stage(target):
    if target.resolve() == (ROOT / "addons").resolve() or not target.is_absolute():
        raise ValueError("Expected a disposable copy")
    changes = {
        'jakh_core/chatter_history.py': [("HISTORY_MODELS = (", "    " + ' '.join(
            f"'jakh.fabrication.{key}'," for key in HISTORY))],
        'jakh_branding/app_icons.py': [("MODULE_ICONS = {", "    'jakh_manufacturing': 'manufacturing',")],
        # The addon supplies this dashboard and its translated name. Without the addon nobody sees it.
        'jakh_core/models/dashboard.py': [
            ("ROLE_FAMILIES = {", "    'production_manager': 'production', 'production_operator': 'production',"),
            ("'finance_exec': _('Finance executive'),", "            'production': 'Fabrication workshop',")],
        'jakh_core/excel_registry.py': [("EXCLUDED = {", "\n".join(
            f"    'jakh.fabrication.{key}': 'Fabrication requires {reason}',"
            for key, reason in REASONS.items()))],
    }
    pending = {}
    for name, additions in changes.items():
        source = ROOT / 'addons' / name
        dest = target / name
        original = source.read_text()
        updated = original
        for anchor, addition in additions:
            updated = updated.replace(anchor, anchor + '\n' + addition)
        if (dest.resolve() != dest or dest.stat().st_nlink != 1 or any(original.count(anchor) != 1 for anchor, _addition in additions)
                or dest.read_text() not in (original, updated)):
            raise ValueError(f'Unexpected local registry {name}')
        pending[dest] = updated
    for dest, updated in pending.items():
        if dest.read_text() != updated:
            dest.write_text(updated)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('profile', type=Path)
    parser.add_argument('--build-name', default='pilot', help='New local folder under work/')
    args = parser.parse_args()
    if not args.build_name.isidentifier():
        parser.error('Use a single local build name')
    work = ROOT / 'work'
    work.mkdir(exist_ok=True)
    if work.resolve() != work:
        parser.error('The build must use a local work directory')
    profile = json.loads(args.profile.read_text())
    if not {'mrp', 'project_mrp_account', 'jakh_operations'} <= set(profile['installedModules']):
        raise ValueError('Build the opt-in profile first')
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as directory:
        staged = Path(directory) / 'addons'
        shutil.copytree(ROOT / 'addons', staged, ignore=shutil.ignore_patterns('__pycache__'))
        stage(staged)
        build_runtime(args.source, staged, profile, work / args.build_name)
