"""Count available R47 payroll inputs on a private, isolated database copy."""
import argparse
from calendar import monthrange
from datetime import date
import json
from pathlib import Path
import re

from runtime_config import identifier


def monthly_period(value):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}', value):
        raise ValueError('Use a payroll month in YYYY-MM format')
    start = date.fromisoformat(value + '-01')
    return start, start.replace(day=monthrange(start.year, start.month)[1])


def payroll_inputs(*args, **kwargs):
    from odoo.addons.jakh_resources.models.payroll_inputs import payroll_inputs as review
    return review(*args, **kwargs)


def fixed_pay_rehearsal(*args, **kwargs):
    from odoo.addons.jakh_resources.models.payroll_inputs import fixed_pay_rehearsal as review
    return review(*args, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--database', required=True)
    parser.add_argument('--company-id', required=True, type=int)
    parser.add_argument('--reviewer-id', required=True, type=int, help='Named HR Manager in the isolated copy')
    parser.add_argument('--month', required=True)
    parser.add_argument('--rehearse-fixed-pay', action='store_true', help='Calculate fixed pay only on the isolated copy')
    parser.add_argument('--include-approved-leave', action='store_true',
                        help='Apply supported full-day UAE leave to the fixed-pay rehearsal')
    parser.add_argument('--include-approved-recharges', action='store_true',
                        help='Preview eligible first instalments on approved, audited UAE recharges')
    args = parser.parse_args()
    if (args.include_approved_leave or args.include_approved_recharges) and not args.rehearse_fixed_pay:
        parser.error('Leave and recharge options require --rehearse-fixed-pay')
    try:
        identifier(args.database)
        start, end = monthly_period(args.month)
        if min(args.company_id, args.reviewer_id) < 1:
            raise ValueError('Enter a valid company and reviewer')
    except ValueError as error:
        parser.error(str(error))

    import odoo
    from odoo import api
    from odoo.exceptions import AccessError
    from odoo.orm.registry import Registry
    from odoo.tools import config

    if args.reviewer_id == odoo.SUPERUSER_ID:
        parser.error('Use a named HR Manager account')
    config.parse_config(['-c', str(args.config), '-d', args.database, '--no-http'], setup_logging=True)
    try:
        with Registry(args.database).cursor() as cursor:
            cursor.execute('SET TRANSACTION READ ONLY')
            env = api.Environment(cursor, args.reviewer_id, {'allowed_company_ids': [args.company_id]})
            if not env.user.exists() or not env.user.active or env.user.share:
                raise ValueError('Use an active internal HR Manager from the copy')
            result = payroll_inputs(env, args.company_id, start, end)
            if args.rehearse_fixed_pay:
                result['fixed_pay_rehearsal'] = fixed_pay_rehearsal(
                    env, args.company_id, start, end, include_approved_leave=args.include_approved_leave,
                    include_approved_recharges=args.include_approved_recharges)
    except ValueError as error:
        parser.exit(1, f'{error}\n')
    except AccessError:
        parser.exit(1, 'The reviewer cannot read the required HR records.\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
