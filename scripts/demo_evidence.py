"""Readable fictional source documents for offline demonstrations, never real evidence.

The caller supplies actual scenario references, quantities and notes. Approval
identity/timestamps remain native ERP records; a generated PDF cannot grant them.
"""
from decimal import Decimal
from pathlib import Path
import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def text(value):
    value = str(value)
    for old, new in (('\u2014', '-'), ('\u2013', '-'), ('\u2011', '-'), ('\u2019', "'"), ('\u00d7', 'x')):
        value = value.replace(old, new)
    return escape(value)


def evidence_pdf(reference, title, *, project, day, metadata=(), items=(), currency='AED', notes=()):
    """Return a self-contained PDF; item tuples are description, quantity, unit, rate."""
    # Embed the fonts distributed with ReportLab so the file renders identically
    # on a prospect's computer and on the isolated export worker.
    font_dir = Path(reportlab.__file__).parent / 'fonts'
    for name, file in (('DemoSans','Vera.ttf'),('DemoSans-Bold','VeraBd.ttf')):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name,str(font_dir/file)))
    output = BytesIO()
    teal, ink, muted = colors.HexColor('#176f67'), colors.HexColor('#20353d'), colors.HexColor('#536b72')
    styles = getSampleStyleSheet()
    body = ParagraphStyle('DemoBody', parent=styles['BodyText'], fontName='DemoSans', fontSize=10,
                          leading=14, textColor=ink, spaceAfter=7)
    small = ParagraphStyle('DemoSmall', parent=body, fontSize=8.5, leading=12, textColor=muted)
    heading = ParagraphStyle('DemoHeading', parent=styles['Heading1'], fontName='DemoSans-Bold',
                             fontSize=22, leading=27, textColor=teal, spaceAfter=12)
    number = ParagraphStyle('DemoNumber', parent=body, alignment=TA_RIGHT)
    width = A4[0] - 36*mm
    paragraph = lambda value, style=body: Paragraph(text(value), style)
    story = [paragraph('JAKH | CONSTRUCTION WORKFLOW DEMONSTRATION', small),
             paragraph(title, heading), paragraph('FICTIONAL SAMPLE - NOT A REAL COMMERCIAL OR TECHNICAL CERTIFICATE', small)]
    values = [('Reference', reference), ('Project', project), ('Document date', day), *metadata]
    table = Table([[paragraph(k, small), paragraph(v)] for k,v in values], colWidths=[37*mm,width-37*mm])
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#edf6f3')),
                              ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),10),
                              ('RIGHTPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),7),
                              ('BOTTOMPADDING',(0,0),(-1,-1),4)]))
    story += [Spacer(1,7*mm), table, Spacer(1,8*mm)]
    if items:
        rows = [[paragraph(v, small) for v in ('Item / scope','Quantity','Unit','Rate','Amount')]]
        total = Decimal('0')
        for description, quantity, unit, rate in items:
            quantity, rate = Decimal(str(quantity)), Decimal(str(rate))
            amount = quantity*rate
            total += amount
            rows.append([paragraph(description), paragraph(f'{quantity.normalize():f}',number), paragraph(unit,small),
                         paragraph(f'{rate:,.2f}',number), paragraph(f'{amount:,.2f}',number)])
        rows.append([paragraph('Scenario subtotal',small),'','','',paragraph(f'{total:,.2f} {currency}',number)])
        table = Table(rows,colWidths=[width*.40,width*.12,width*.10,width*.16,width*.22],repeatRows=1)
        table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),
            ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#f2f5f6')),
            ('BACKGROUND',(0,-1),(-1,-1),colors.HexColor('#edf6f3')),
            ('LINEBELOW',(0,0),(-1,-1),.4,colors.HexColor('#dbe5e8')),
            ('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),
            ('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),8)]))
        story += [table, Spacer(1,7*mm)]
    for note in notes:
        story.append(paragraph(note))
    story += [Spacer(1,5*mm), paragraph('Demonstration data only. Native ERP approval, receipt, inspection and accounting records '
              'are the source of workflow status. This file is not a real invoice, bank confirmation, accredited test report or professional certification.',small)]

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor('#dbe5e8'));canvas.line(18*mm,17*mm,A4[0]-18*mm,17*mm)
        canvas.setFont('DemoSans',8);canvas.setFillColor(muted)
        canvas.drawString(18*mm,12*mm,'FICTIONAL JAKH DEMONSTRATION | '+str(reference))
        canvas.drawRightString(A4[0]-18*mm,12*mm,str(document.page));canvas.restoreState()
    SimpleDocTemplate(output,pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,topMargin=17*mm,
                      bottomMargin=24*mm,title=str(title),author='JAKH fictional demonstration').build(
                          story,onFirstPage=footer,onLaterPages=footer)
    return output.getvalue()
