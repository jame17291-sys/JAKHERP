"""Count available R47 payroll inputs on a private, isolated database copy."""
import argparse
from calendar import monthrange
from collections import Counter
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


def payroll_inputs(env, company_id, start, end):
    Employees = env['hr.employee']
    Versions = env['hr.version']
    if not env.user.has_group('hr.group_hr_manager') or company_id not in env.user.company_ids.ids:
        raise ValueError('The reviewer needs HR Manager access to the selected company')
    if 'jakh_wps_person_id' not in Employees._fields or not {
        'jakh_total_wage', 'jakh_end_of_service',
    } <= Versions._fields.keys():
        raise ValueError('The required JAKH salary and contract fields are unavailable')
    employees = Employees.with_context(active_test=False).search([('company_id', '=', company_id)])
    versions = employees.with_context(active_test=True)._get_versions_with_contract_overlap_with_period(start, end)
    matching = versions.filtered_domain([('company_id', '=', company_id)])
    version_counts = Counter(version.employee_id.id for version in matching)
    scheduled = employees.browse(sorted(version_counts))
    person_ids = [employee.jakh_wps_person_id for employee in scheduled]
    valid_ids = [value for value in person_ids if value and re.fullmatch(r'[0-9]{14}', value)]
    return {
        'month': start.isoformat()[:7],
        'period_start': start.isoformat(),
        'period_end': end.isoformat(),
        'company_id': company_id,
        'read_only': True,
        'employees_with_contracts_in_period': len(scheduled),
        'active_roster_without_a_contract_in_period': sum(employee.active and employee.id not in version_counts
                                                          for employee in employees),
        'employees_with_multiple_contract_versions_in_period': sum(count > 1 for count in version_counts.values()),
        'contract_versions_in_period': len(matching),
        'version_company_mismatches_excluded': len(versions) - len(matching),
        'versions_without_positive_basic_wage': sum(version.wage <= 0 for version in matching),
        'versions_without_end_of_service_basis': sum(not version.jakh_end_of_service for version in matching),
        'employees_without_wps_person_id': sum(not value for value in person_ids),
        'employees_with_unexpected_wps_person_id_format': sum(bool(value) for value in person_ids) - len(valid_ids),
        'duplicate_wps_person_id_groups': sum(count > 1 for count in Counter(valid_ids).values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--database', required=True)
    parser.add_argument('--company-id', required=True, type=int)
    parser.add_argument('--reviewer-id', required=True, type=int, help='Named HR Manager in the isolated copy')
    parser.add_argument('--month', required=True)
    args = parser.parse_args()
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
    except ValueError as error:
        parser.exit(1, f'{error}\n')
    except AccessError:
        parser.exit(1, 'The reviewer cannot read the required HR records.\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
