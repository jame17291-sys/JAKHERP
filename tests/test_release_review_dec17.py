"""Regression checks for the 17 December demo walkthrough, without a server."""
import ast
import sqlite3
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADDONS = ROOT / 'addons'
OPS = ADDONS / 'jakh_operations'


def method(path, name):
    node = next(n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.FunctionDef) and n.name == name)
    node.decorator_list = []
    ns = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), ns)
    return ns[name]


class ReleaseReview(unittest.TestCase):
    def test_input_vat_reduces_net_and_refunds_reverse(self):
        src = (OPS/'models/report_controls.py').read_text()
        # Finding 2 of the 18 December 2026 demo test: output VAT less recoverable input VAT, by return box.
        formula = src.split('AS input_tax_amount,')[1].split(' AS net_tax_amount')[0].strip()
        boxes = {name: ast.literal_eval(src.split(name + ' = ')[1].split('\n')[0]) for name in ('OUTPUT_BOXES', 'INPUT_BOXES')}
        formula = (formula.replace('%(output)s', repr(boxes['OUTPUT_BOXES'])).replace('%(input)s', repr(boxes['INPUT_BOXES']))
                   .replace('COALESCE(tagged.tax_amount, 0)', "CASE WHEN label = 'tax' THEN amount ELSE 0 END")
                   .replace('box.code', 'box'))
        formula = 'SUM(%s)' % formula
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('create table tags(box, label, amount)')
        db.executemany('insert into tags values (?,?,?)', [('uae_1b','tax',321274543), ('uae_9','tax',308154),
                                                           ('uae_1b','base',6425490849), ('uae_11','tax',308154)])
        net = lambda: db.execute('select '+formula+' from tags').fetchone()[0]
        self.assertEqual(net(), 320966389)
        db.executemany('insert into tags values (?,?,?)', [('uae_10','tax',500), ('uae_9','tax',-25), ('uae_1g','tax',-40)])
        self.assertEqual(net(), 320965874)
        view = ET.parse(OPS/'views/report_dataset_views.xml')
        self.assertEqual([x.get('name') for x in view.findall(".//record[@id='vat_summary_pivot']//field[@type='measure']")],
                         ['base_amount','output_tax_amount','input_tax_amount','net_tax_amount'])

    def test_receipt_uses_only_matching_order_and_picking(self):
        compute = method(OPS/'models/site_receipt.py', '_compute_current_supplier')
        vendor = Obj(name='Current vendor')
        order = Obj(name='P00019', company_id=1, partner_id=vendor)
        row = Obj(supplier_name='Historical name', order_reference='P00019', company_id=1,
                  request_id=Obj(purchase_order_id=order), picking_id=Obj(partner_id=vendor))
        compute([row])
        self.assertEqual(row.current_supplier, vendor.name)
        for field, value in [('order_reference','Other'), ('company_id',2), ('picking_id',Obj(partner_id=None))]:
            other = Obj(**{**vars(row),field:value})
            compute([other])
            self.assertEqual(other.current_supplier, 'Historical name')
        self.assertEqual(row.supplier_name, 'Historical name')

    def test_company_and_currency_scopes(self):
        for file, action in [('jakh_estimate/views/estimate_views.xml','action_estimate'),
                             ('jakh_operations/views/operations_views.xml','action_payment_certificates'),
                             ('jakh_operations/views/analysis_views.xml','action_certificate_register'),
                             ('jakh_operations/views/subcontract_agreement_views.xml','action_subcontract_agreements'),
                             ('jakh_branding/views/sales_presentation.xml','account.open_account_journal_dashboard_kanban'),
                             ('jakh_operations/views/report_dataset_views.xml','action_vat_summary')]:
            expr = ET.parse(ADDONS/file).find(f".//record[@id='{action}']/field[@name='domain']").text
            for ids in ([10,20],[20,10]):
                domain = ast.literal_eval(expr.replace('allowed_company_ids[0]', str(ids[0])))
                self.assertEqual(domain[0], ('company_id','=',ids[0]))
        tree = ET.parse(OPS/'views/subcontract_agreement_views.xml')
        self.assertEqual({x.get('name') for x in tree.findall(".//field[attribute]") if x.find("attribute[@name='sum']") is not None},
                         {'amount_total','amount_untaxed'})

    def test_course_title_depends_on_available_media(self):
        fn = method(ADDONS/'jakh_branding/controllers/training_library.py','_available_title')
        fn.__globals__['_course_title'] = lambda s:s
        course = ('tender-course','Tender to Handover','من المناقصة إلى التسليم',[])
        self.assertEqual(fn(course,False,['confirm-training-crm-quotation']), 'Tender and sales exercises')
        self.assertEqual(fn(course,True,['confirm-training-crm-quotation']), 'تمارين المناقصات والمبيعات')
        self.assertEqual(fn(course,False,['tender-course-complete']),course[1])

    def test_source_versions(self):
        for mod,ver in {'core':'20.0.2.36.3','branding':'20.0.1.22.4','resources':'20.0.1.36.5',
                        'estimate':'20.0.2.9.1','operations':'20.0.6.29.7'}.items():
            # The 17 December release shipped these; later releases only move them on.
            current = ast.literal_eval((ADDONS/('jakh_'+mod)/'__manifest__.py').read_text())['version']
            self.assertGreaterEqual(tuple(map(int, current.split('.'))), tuple(map(int, ver.split('.'))), mod)

    def test_directory_redaction_is_limited_to_linked_demo_presenter(self):
        src = ADDONS/'jakh_resources/models/employee_360.py'
        node = next(n for n in ast.walk(ast.parse(src.read_text())) if isinstance(n, ast.FunctionDef)
                    and n.name == '_compute_work_contact_details')
        node.decorator_list = []
        class Base(list):
            def _compute_work_contact_details(self):
                for row in self:
                    row.work_email = row.contact.email
        scope = {'Base': Base}
        tree = ast.parse('class Employee(Base): pass')
        tree.body[0].body = [node]
        exec(compile(tree, str(src), 'exec'), scope)
        for demo in (True, False):
            contact = Obj(email='owner@example.invalid')
            presenter = 'Fictional demonstration presenter'
            people = scope['Employee']([Obj(name=presenter,user_id=1,contact=contact),
                                        Obj(name='Other',user_id=2,contact=contact),
                                        Obj(name=presenter,user_id=False,contact=contact)])
            people.env = {'ir.config_parameter': Obj(sudo=lambda: Obj(get_bool=lambda key:demo))}
            people._compute_work_contact_details()
            self.assertEqual(people[0].work_email, False if demo else contact.email)
            self.assertEqual(people[1].work_email, contact.email)
            self.assertEqual(people[2].work_email, contact.email)
            self.assertEqual(contact.email, 'owner@example.invalid')
