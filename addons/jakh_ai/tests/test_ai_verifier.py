"""The server checks the answer against the data before anyone sees it (lib/verifier.py)."""
from odoo.tests import TransactionCase, tagged

from ..lib.verifier import MAX_FINDINGS, VerificationError, correct_verdict, finding_key, unverified, known_tokens, verify

INDEX = {
    'f1': {'label': 'Period gross', 'value': '412,500.00 AED', 'raw': 412500.0, 'currency': 'AED', 'tax': 'tax_exclusive',
           'model': 'jakh.payment.certificate', 'res_id': 7, 'field': 'period_gross'},
    'f2': {'label': 'Notice due', 'value': '2026-11-05', 'model': 'jakh.claim', 'res_id': 3, 'field': 'notice_due'},
    'f3': {'label': 'Responsible', 'value': 'person_1', 'model': 'jakh.claim', 'res_id': 3, 'field': 'user_id'},
}
CHECKS = [
    {'id': 'clm.time_bar', 'result': 'hit', 'severity': 'critical', 'evidence_ids': ['f2'], 'days_left': 5, 'measured': {'days_left': 5}},
    {'id': 'gen.stale_state', 'result': 'clear', 'severity': 'low', 'evidence_ids': []},
]


def finding(**values):
    base = {'severity': 'medium', 'category': 'commercial', 'title': 'Period gross is 412,500.00 AED', 'evidence_ids': ['f1'],
            'check_ids': [], 'why_it_matters': 'It is the amount to invoice.', 'suggested_action': 'Check it.',
            'owner_role': 'quantity_surveyor', 'due_date': None, 'confidence': 'confirmed_by_data'}
    base.update(values)
    return base


def answer(findings, verdict='proceed_with_checks', headline='You can go ahead.'):
    return {'verdict': verdict, 'headline': headline, 'summary': ['One certificate.'], 'findings': findings,
            'more_findings_count': 0, 'unknowns': []}


def describe(check):
    return {'severity': check['severity'], 'category': 'contractual', 'title': 'Claim notice time bar', 'evidence_ids': check['evidence_ids'],
            'check_ids': [check['id']], 'why_it_matters': 'Found by a fixed JAKH check.', 'suggested_action': 'Give the notice.',
            'owner_role': 'commercial_manager', 'due_date': None, 'confidence': 'confirmed_by_data'}


@tagged('post_install', '-at_install', 'jakh')
class TestAiVerifier(TransactionCase):
    def run_verify(self, data, checks=CHECKS, names=None):
        return verify(data, INDEX, checks, describe, names=names or {'person_1': 'Huda Saleh'})

    def test_unknown_or_missing_evidence_drops_the_finding(self):
        result, stats = self.run_verify(answer([finding(evidence_ids=['f99']), finding(evidence_ids=[], check_ids=[]),
                                                finding(check_ids=['no.such_check'], evidence_ids=['f1']), finding()]))
        self.assertEqual(stats['dropped_findings'], 3)
        kept = [item for item in result['findings'] if item['origin'] == 'ai']
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]['evidence'][0]['value'], '412,500.00 AED', 'Values come from the pack, never from the model')

    def test_a_number_not_in_the_pack_needs_verification(self):
        result, stats = self.run_verify(answer([finding(title='Period gross is 415,000.00 AED')]))
        item = next(item for item in result['findings'] if item['origin'] == 'ai')
        self.assertEqual(item['confidence'], 'needs_verification')
        self.assertGreaterEqual(stats['unverified_numbers'], 1)

    def test_arabic_indic_digits_and_separators_match(self):
        numbers, dates = known_tokens(list(INDEX.values()))
        self.assertEqual(unverified('إجمالي الفترة ٤١٢٬٥٠٠٫٠٠ درهم', numbers, dates), [])
        self.assertEqual(unverified('موعد الإشعار 2026-11-05', numbers, dates), [])
        self.assertTrue(unverified('موعد الإشعار 2026-11-09', numbers, dates))

    def test_a_critical_hit_left_out_is_added_and_the_verdict_corrected(self):
        result, stats = self.run_verify(answer([finding()], verdict='no_issues_found'))
        self.assertEqual(stats['added_findings'], 1)
        self.assertEqual(result['verdict'], 'hold', 'A critical hit stands: hold')
        self.assertEqual(result['findings'][0]['check_ids'], ['clm.time_bar'], 'Critical first')
        self.assertEqual(result['findings'][0]['origin'], 'check')

    def test_seven_findings_at_most_and_finding_keys(self):
        many = [finding(title='Item %d' % number) for number in range(10)]
        result, _stats = self.run_verify(answer(many))
        self.assertEqual(len(result['findings']), MAX_FINDINGS)
        self.assertEqual(result['more_findings_count'], 10 + 1 - MAX_FINDINGS)
        for item in result['findings']:
            self.assertEqual(item['finding_key'], finding_key(item['category'], item['check_ids'], [e['id'] for e in item['evidence']]))

    def test_malformed_answers_raise(self):
        for broken in ({}, {**answer([]), 'verdict': 'maybe'}, {**answer([]), 'extra': 1},
                       answer([finding(due_date='next week')]), answer([finding(severity='urgent')])):
            with self.subTest(broken=broken), self.assertRaises(VerificationError):
                self.run_verify(broken)

    def test_due_date_must_come_from_the_data_and_people_are_mapped_back(self):
        result, _stats = self.run_verify(answer([finding(due_date='2026-11-05', check_ids=['clm.time_bar'], evidence_ids=['f2'],
                                                         title='person_1 must give notice by 2026-11-05')]))
        item = result['findings'][0]
        self.assertEqual(item['due_date'], '2026-11-05')
        self.assertEqual(item['title'], 'Huda Saleh must give notice by 2026-11-05')
        result, _stats = self.run_verify(answer([finding(evidence_ids=['f3'], title='Responsible')]))
        self.assertEqual(next(item for item in result['findings'] if item['origin'] == 'ai')['evidence'][0]['value'], 'Huda Saleh')
        result, _stats = self.run_verify(answer([finding(due_date='2026-12-25')]))
        self.assertIsNone(next(item for item in result['findings'] if item['origin'] == 'ai')['due_date'])

    # ------------------------------------------------------------ review findings of 31 October 2026

    def test_a_cited_critical_hit_is_never_ranked_out_and_takes_the_hits_severity(self):
        """Seven high findings and one low finding citing the critical time bar: the time bar stays,
        as critical, and is first."""
        many = [finding(severity='high', title='Item %d' % number) for number in range(7)]
        low = finding(severity='low', title='Notice', check_ids=['clm.time_bar'], evidence_ids=['f2'])
        result, stats = self.run_verify(answer(many + [low]))
        self.assertEqual(result['findings'][0]['check_ids'], ['clm.time_bar'])
        self.assertEqual(result['findings'][0]['severity'], 'critical')
        self.assertEqual(stats['severity_raised'], 1)
        self.assertEqual(len(result['findings']), MAX_FINDINGS)
        self.assertEqual(result['more_findings_count'], 1)

    def test_every_high_or_critical_check_hit_survives_the_cap(self):
        checks = CHECKS + [{'id': 'bg.expiry', 'result': 'hit', 'severity': 'high', 'evidence_ids': ['f1'], 'days_left': 20}]
        many = [finding(severity='critical', title='Item %d' % number) for number in range(7)]
        result, _stats = self.run_verify(answer(many), checks=checks)
        cited = {cid for item in result['findings'] for cid in item['check_ids']}
        self.assertLessEqual({'clm.time_bar', 'bg.expiry'}, cited, 'Both deterministic findings are kept')
        self.assertEqual(len(result['findings']), MAX_FINDINGS, 'They take their slots from the AI\'s own findings')
        self.assertEqual(result['more_findings_count'], 2)

    def test_decimals_amounts_with_units_the_next_step_and_unknowns_are_checked(self):
        numbers, dates = known_tokens([{'value': '0.9712', 'raw': 0.9712}, {'value': '3,412,500.00 AED', 'raw': 3412500.0}])
        self.assertEqual(unverified('CPI is 0.72', numbers, dates), ['0.72'], 'A small decimal is checked')
        self.assertEqual(unverified('CPI is 0.97', numbers, dates), [], 'At the precision the text uses')
        self.assertEqual(unverified('an overrun of AED 3.4 million', numbers, dates), [])
        self.assertEqual(unverified('AED 3.4m', numbers, dates), [])
        self.assertEqual(unverified('مبلغ ٣٫٤ مليون درهم', numbers, dates), [])
        self.assertTrue(unverified('an overrun of AED 7.9 million', numbers, dates))
        self.assertTrue(unverified('5% over', numbers, dates), 'A percentage has a unit: it is checked')
        self.assertEqual(unverified('3 lines and 2 steps', numbers, dates), [], 'Small bare counts are not')
        result, stats = self.run_verify(answer([finding(title='Period gross', suggested_action='Cut the order by 987,654.00 AED')],
                                               headline='CPI is 0.72, hold.') | {'unknowns': ['About 45,000 AED is not visible.']})
        item = next(item for item in result['findings'] if item['origin'] == 'ai')
        self.assertEqual(item['confidence'], 'needs_verification', 'The next step is checked')
        self.assertTrue(result['headline_unverified'])
        self.assertTrue(result['unknowns_unverified'])
        self.assertGreaterEqual(stats['unverified_numbers'], 3)
        result, _stats = self.run_verify(answer([finding()], headline='Period gross is 412,500.00 AED.'))
        self.assertFalse(result['headline_unverified'] or result['unknowns_unverified'])

    def test_the_verdict_follows_the_checks_and_the_screen(self):
        critical = [{'id': 'clm.time_bar', 'result': 'hit', 'severity': 'critical'}]
        high = [{'id': 'bg.expiry', 'result': 'hit', 'severity': 'high'}]
        refusing = [{'id': 'ipc.dry_run', 'result': 'hit', 'severity': 'high'}]
        for verdict in ('for_information', 'proceed_with_checks', 'no_issues_found', 'hold'):
            self.assertEqual(correct_verdict(verdict, critical, [], 'form'), 'hold', verdict)
            self.assertEqual(correct_verdict(verdict, critical, [], 'list'), 'hold', verdict)
            self.assertEqual(correct_verdict(verdict, refusing, [], 'form'), 'hold', 'Approval will refuse: hold')
        self.assertEqual(correct_verdict('for_information', high, [], 'list'), 'proceed_with_checks')
        self.assertEqual(correct_verdict('no_issues_found', high, [], 'form'), 'proceed_with_checks')
        self.assertEqual(correct_verdict('for_information', [], [], 'list'), 'for_information', 'Lists and dashboards')
        self.assertEqual(correct_verdict('for_information', [], [], 'form'), 'no_issues_found', 'Never on one record')
        self.assertEqual(correct_verdict('for_information', [], [{'severity': 'medium'}], 'form'), 'proceed_with_checks')
        result, stats = self.run_verify(answer([finding()], verdict='for_information'))
        self.assertEqual(result['verdict'], 'hold')
        self.assertTrue(stats['verdict_corrected'])
