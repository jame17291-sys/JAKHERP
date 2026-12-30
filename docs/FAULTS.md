# Faults found while documenting the product

Every fault that is found while a screen is documented is written here, also when it is not the documentation's own.
Small and safe ones are fixed at once with a test. The others stay **open** until they are fixed or the owner decides.
A line is never removed: its status changes.

| No. | Where | What is wrong | How it was found | Status |
|---|---|---|---|---|
| 1 | Manufacturing: work centre stoppages, effectiveness report | Every ended stoppage was stored with a downtime of 0 minutes, so the effectiveness report never showed a stopped machine. A stoppage blocked its own hours in the calendar before they were counted. | The report of the sample company showed no failure although two were recorded (3 and 2 hours). | **Fixed** 30 December 2026: `jakh_manufacturing` 20.0.16.0.4, test `test_downtime_counts_its_own_hours`; older records are counted again by the update. |
| 2 | Sample data: `demo_supporting_examples.py` | Stops in the last ten days of a year: the leave example falls in January, but its balance ends on 31 December. | Building the sample company on 30 December. | **Fixed** 30 December 2026, checked on a sample company; test `tests/test_demo_sample_faults.py`. |
| 3 | Sample data: `complete_demo_report_coverage.py` | Stops when `expand_sales_demo.py` ran before it, because both add the generator with serial number GN-024. | Building the sample company in the documented order. | **Fixed** 30 December 2026, checked on a sample company; test `tests/test_demo_sample_faults.py`. |
| 4 | Sample data: `demo_people_and_contracts.py` | The step for expense claims stops when the chosen person has no employee record. | Building the sample company. | **Fixed** 30 December 2026, checked on a sample company; test `tests/test_demo_sample_faults.py`. |
| 5 | Sample company | Four sample people have no employee record: the production manager, the production operator, the second project manager and the second HR person. They cannot claim an expense, although that guide is for everyone. | Creating a claim as each of them. | Open: new employee records change the payroll examples, so this needs its own check |
| 6 | Every screen | When access is refused, the message begins with "Uh-oh! Looks like you have stumbled upon some top-secret records" and ends with a joke about cookies. It does not tell a user whom to ask. | The refused expense claim above. | Open |
| 7 | Arabic screens | Field and button names that are still English on the Arabic screens, for example Planned Date and Produced Quantity on a work order, and four menu names. | Comparing the names of every screen in both languages: 185 names, some of which (PDF, Excel) are right as they are. | Open, checked module by module. The personal task columns (Inbox, Today, This Week) are English too. |
| 8 | Sample data | Batches of the project Silver Palm use the site consumption place "Crescent Tower / approved material loss" of another project. | Pictures of fabrication release WP-A. | Open |
| 9 | Website and customer server: `deploy/CUSTOMER-SERVER-RUNBOOK.md` | The runbook still names the small server (2 vCPU) although the website now publishes another size, so the check `test_the_customer_server_runbook_creates_the_published_size` fails on `main` too. | Running all checks before publishing the manual. | **Fixed** by pull request 87. |
| 10 | New budget revision, cost forecast, payment certificate, final account, site receipt, training assignment and other records that take their company from a choice | On a new record the choice (WBS line, contract, employee) offered nothing, so the record could not be made from its own screen. It could only be made where another page fills the choice in. The empty company was used to filter the choices. Checked in the browser on the budget revision and the cost forecast; the others use the same rule. | Taking the picture of a new cost forecast. | **Fixed** 30 December 2026: `jakh_core` 20.0.2.37.1, test `test_company_choice.py`. Rights and the company check on saving are unchanged. |
| 11 | Projects: Budget by cost type | The list should open by project and cost type, but opened ungrouped, because another list's search was used. | Comparing the opening filters of all screens with their search. | **Fixed** 30 December 2026: `jakh_operations` 20.0.6.34.1, test `test_screens_open_with_the_filters_they_name` for every JAKH screen. |
| 12 | Projects: Budget by cost type | The totals of a group added up the unit rates, which means nothing. | The picture of that screen. | **Fixed** 30 December 2026: the column has no total. |
| 13 | Project page, tab Construction setup | The label of the buildings list stood to the right of the list, beside another field's value. | The picture of that tab. | **Fixed** 30 December 2026: own heading above the list. |
| 14 | Choosing a WBS line on any new record | The choices show only the name. Two projects can have a line with the same name, and the list does not say which project or code it is. | The picture of a new cost forecast. | Open: it changes how WBS lines read on every screen and report |
| 15 | Sample data: timesheets | Most sample hours have no WBS line and their people no hourly cost, so Charge timesheet labour says that 0 hours are ready. | Opening that window for the guide. The pictures use a private copy in which this was filled in. | Open |
| 16 | Arabic screens: mobilisation | Two different words are used, التعبئة والحشد and التجهيز, on menus of the same group; budget is also written both الميزانية and الموازنة. | The Arabic pictures. | Open: an Arabic speaker should choose the words |
| 17 | Eleven supplied screens, such as Timesheets and Time off | They name an opening filter that does not exist any more. The list simply opens without it. | The same comparison as no. 11. | Open, low: nothing is wrong on the screen |

## Questions for the owner

| No. | Question |
|---|---|
| A | A production manager can write a bill of materials but cannot add a product. Is that intended? The guide says to ask the inventory manager. |
| B | Work orders, work centres and by-products are hidden until an administrator turns them on in the manufacturing settings, although the workshop uses them. Should they be on from the start? |
