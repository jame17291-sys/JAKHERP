from . import access
from . import assets
from . import maintenance
from . import menus
from . import meters
from . import module
from . import parts
from . import plant
from . import plant_categories
from . import operators
from . import plant_rates
from . import diary_plant
from . import resource_charges
from . import transfers
from . import returnables
from . import equipment_requests
from . import hire_orders
from . import reimbursable_plant
from . import fuel
from . import site_closeout
from . import month_end_pack
# The where-is report reads the transfer tables, so its view is created after them; the plant reports read the
# charge, transfer, write-off, asset, repair-part and fuel tables.
from . import whereabouts
from . import plant_reports
from . import role_centre
from . import timesheet
from . import labour_costing

from . import expenses
from . import training
from . import my_team
from . import fleet_history
from . import employee_360
from . import employee_360_fleet
from . import salary_structure
from . import employment_contract
from . import company_localization
from . import time_off
from . import delete_guard
from . import fleet_makes

from . import payroll_settings
from . import payroll
from . import payroll_check

from . import payroll_wps
from . import payroll_payment
from . import payroll_overtime
from . import final_settlement
from . import payroll_provision
from . import payroll_lines
from . import payroll_labour
from . import document_renewal
from . import midday_flags
from . import attendance_timesheet
from . import payroll_trueup
from . import self_service
