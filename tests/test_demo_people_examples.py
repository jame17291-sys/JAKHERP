"""The people and contract examples may name only employees that the sales demonstration itself created."""
import re
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
SOURCE = (SCRIPTS / 'demo_people_and_contracts.py').read_text(encoding='utf-8')


class TestPeopleExamples(unittest.TestCase):

    def test_named_employees_come_from_the_demonstration(self):
        """On 30 December 2026 the rehearsal stopped because a step named an employee that only an earlier, skipped step
        would have created."""
        seeds = ''.join(path.read_text(encoding='utf-8') for path in sorted(SCRIPTS.glob('seed_sales_demo*.py')))
        names = {name for call in re.findall(r'self\.staff\(([^)]*)\)', SOURCE) for name in re.findall(r"'([^']+)'", call)}
        names |= set(re.findall(r"'([A-Z]\w+ [A-Z][\w ]+)': \('\w+', \d+\)", SOURCE))
        self.assertGreater(len(names), 15)
        self.assertEqual({name for name in names if "'%s'" % name not in seeds}, set())

    def test_the_leaver_is_new(self):
        leaver = re.search(r"^LEAVER = '([^']+)'$", SOURCE, re.M).group(1)
        others = [path.name for path in SCRIPTS.glob('*.py') if leaver in path.read_text(encoding='utf-8')]
        self.assertEqual(others, ['demo_people_and_contracts.py'])

    def test_applicants_are_entered_by_somebody_with_recruitment_rights(self):
        """On 30 December 2026 the live demonstration's HR manager had no recruitment rights and these samples were left out."""
        self.assertIn("self.by(code)['hr.applicant'].has_access('create')", SOURCE)
        self.assertNotIn("self.by('hr_manager')['hr.applicant']", SOURCE)


if __name__ == '__main__':
    unittest.main()
