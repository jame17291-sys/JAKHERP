"""Write three synthetic WPS profile-2 sample files (HR-07) into a folder, for showing the layout to a provider.

Made-up identifiers only; nothing is sent anywhere. Usage: python -B scripts/wps_profile2_samples.py --out FOLDER
"""
import argparse
from datetime import date, datetime
import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('wps_export', ROOT / 'addons/jakh_resources/models/wps_export.py')
wps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wps)

EMPLOYER, ROUTING, MONTH = '0000000000047', '000000002', date(2043, 11, 1)
BASE = dict(routing='000000001', start=date(2043, 11, 1), end=date(2043, 11, 30), unpaid=0)
SAMPLES = {
    'overtime': dict(BASE, person='00000000000101', account='000000000101', basic='6000.00', allowances='1200.00',
                     variable='356.25', gross='7556.25', deductions='300.00', net='7256.25'),
    'half-pay-day': dict(BASE, person='00000000000102', account='000000000102', basic='5950.00', allowances='1190.00',
                         gross='7140.00', deductions='0.00', net='7140.00', half_pay=True),
    'unpaid-days': dict(BASE, person='00000000000103', account='000000000103', basic='4800.00', allowances='960.00',
                        gross='5760.00', deductions='0.00', net='5760.00', unpaid=6),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path, help='an existing folder outside the repository')
    folder = parser.parse_args().out.resolve()
    if not folder.is_dir():
        parser.error('the folder must exist')
    if folder == ROOT or ROOT in folder.parents:
        parser.error('write the samples outside the repository')
    for number, (name, employee) in enumerate(SAMPLES.items(), start=1):
        data, filename, total = wps.render(EMPLOYER, ROUTING, MONTH, datetime(2043, 11, 23, 13, number),
                                           'SYNTHETIC%d' % number, [employee], wps.PROFILE_2)
        path = folder / ('TEST_NOT_FOR_PAYMENT_SYNTHETIC_%s_%s' % (name, filename))
        path.write_bytes(data)
        print('%s  %s  total %s' % (hashlib.sha256(data).hexdigest(), path.name, total))


if __name__ == '__main__':
    main()
