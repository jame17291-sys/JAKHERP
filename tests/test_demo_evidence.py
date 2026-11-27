"""Generated scenario documents retain quantities, references and clear fictional scope."""
from datetime import date
from io import BytesIO
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from demo_evidence import evidence_pdf
from pypdf import PdfReader


class DemoEvidence(unittest.TestCase):
    def test_quantity_basis_and_approval_boundary_remain_readable(self):
        raw=evidence_pdf('CT-DRAWING-C','Window schedule / quantity study',
            project='Crescent Tower — 20-floor glazing walkthrough',day=date(2026,11,14),
            metadata=[('Revision','C'),('Review','See native approval history')],
            items=[('Net W01 openings',800,'piece',1200),('5% handling allowance',40,'piece',1200),
                   ('Maintenance spares',10,'piece',1200)],
            notes=['Twenty floors × forty windows = 800 net; 850 including allowance and spares.'])
        doc=PdfReader(BytesIO(raw));text='\n'.join(p.extract_text() for p in doc.pages)
        self.assertEqual(len(doc.pages),1)
        for term in ('CT-DRAWING-C','1,020,000.00 AED','850 including','See native approval history',
                     'FICTIONAL SAMPLE','not a real invoice','14'):
            self.assertIn(term,text)

    def test_wrapping_and_xml_escaping_keep_long_evidence_identifiers(self):
        raw=evidence_pdf('CT-WIR-R1','Installation reinspection <revised> & consultant evidence',
            project='Fictional Crescent Tower',day=date(2026,11,14),
            metadata=[('Serial','CT-W01-0004'),('Opening','Floor 01 / north elevation / opening W01-04')],
            notes=['Test evidence is fictional; final consultant decision remains pending.']*8)
        text='\n'.join(p.extract_text() for p in PdfReader(BytesIO(raw)).pages)
        for term in ('<revised> &','CT-W01-0004','final consultant decision remains pending'):
            self.assertIn(term,text)

if __name__=='__main__':unittest.main()
