import unittest
from scripts.uae_invoice_readiness import screen


def example():
    party = dict(name='Synthetic', endpoint='TEST',scheme='TEST',tax_scheme='VAT',street='Test',
                 city='Dubai',subdivision='Dubai',country='AE')
    line = dict(id='1',qty='3',unit='C62',net='376.50',price='125.50',gross_price='125.50',
                base_qty='1',category='S',rate='5',vat_aed='18.83',total_aed='395.33',
                name='Survey',description='Example only')
    return dict(number='TEST1',issued='2026-12-17',due='2027-01-01',type='380',currency='AED',
                flags='00000000',process='TEST',specification='TEST',payment='30',
                seller=dict(party, tax_id='100000000000001',registration='TEST',registration_type='TEST'),
                buyer=dict(party,tax_id='100000000000002',endpoint='TEST2'),
                lines=[line],line_sum='376.50',net='376.50',tax='18.83',total='395.33',due_amount='395.33',
                breakdown=dict(taxable='376.50',tax='18.83',category='S',rate='5'))


class Readiness(unittest.TestCase):
    def test_round_half_up_and_replay(self):
        d = example()
        result = screen(d)
        self.assertEqual(result['issues'],[])
        previous = {result['key']:result['digest']}
        self.assertEqual(screen(d,previous)['issues'],['duplicate'])
        d['lines'][0]['description'] = 'Changed'
        self.assertEqual(screen(d,previous)['issues'],['conflicting_revision'])

    def test_credit_needs_distinct_source_and_reason(self):
        d = dict(example(),type='381')
        self.assertEqual(screen(d)['issues'],['original_number','reason'])
        d.update(original_number='TEST1',reason='Return')
        self.assertEqual(screen(d)['issues'],['original_number'])
        d['number']='C1'
        self.assertFalse(screen(d)['issues'])

    def test_no_guessing(self):
        for key,value in [('flags','00000001'),('currency','USD'),('tax','18.82'),('type','other'),
                          ('due','invalid'),('lines',[]),('seller',None),('net',376.50),('tax','NaN')]:
            with self.subTest(key=key):
                self.assertTrue(screen(dict(example(),**{key:value}))['issues'])

    def test_lines_and_endpoint(self):
        d = example()
        del d['buyer']['endpoint']
        d['lines'] *= 2
        d['lines'][0]['base_qty']='0'
        result = screen(d)['issues']
        for key in ('buyer.endpoint','lines[1].id','lines[0].scope.quantity_or_discount'):
            self.assertIn(key,result)
