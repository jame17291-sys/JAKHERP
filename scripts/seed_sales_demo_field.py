"""Field entry, drawings, project set-up and portals for the JAKH sales demonstration.

Called by seed_sales_demo.py. Images and drawing sheets are generated here
(plainly marked "Demo"); no real photograph, drawing or document is used.
Every record goes through its normal action as the demonstration user whose
job it is, as in the rest of the scenario.
"""
from datetime import timedelta
import io

from uae_calendar import working_day

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # Odoo's requirements provide Pillow
    Image = None

SKY, SAND, CONCRETE, STEEL, INK = (138, 180, 214), (222, 196, 150), (176, 176, 170), (84, 92, 104), (33, 37, 41)
# Snags found on each job, in the trade of that job's subcontractor (who fixes them). The warehouse has no villas.
SNAGS = {
    'Skyline MEP Contracting': ['Leaking pipe joint under kitchen sink, villa 7', 'Socket outlet not working, villa 12 bedroom',
                                       'Ceiling access panel missing, villa 3'],
    'BlueShield Waterproofing': ['Damp patch below roof slab, level 4 corridor', 'Membrane lap not sealed at podium',
                                        'Water ponding on balcony, flat 302'],
    'Apex Facade Systems': ['Cladding panel dented at gridline C', 'Sealant gap at cladding joint, north elevation',
                                   'Flashing loose above roller shutter 2'],
    'warehouse': ['Leaking pipe joint in the sprinkler room', 'Socket outlet not working, loading dock 2',
                  'Ceiling access panel missing, site office'],
    'Greenline Landscaping': ['Paving slab rocking at main entrance', 'Planter drain blocked, courtyard',
                                     'Kerb edge chipped at bus drop-off'],
}
# The application of the tower's piling subcontractor.
APPLICATION = 'Bored piles and cap works for the raft, as measured with your site engineer.'
APPLICATION_PHOTO = ('Measurement photo — piling for the raft', 'Submitted with the payment application · Demo photo', 5, 0.1, 1)


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow before 10.1
        return ImageFont.load_default()


def _plain(text):
    """The built-in image font has no dashes beyond ASCII."""
    return str(text).replace('\u2014', '-').replace('\u2013', '-')


def _bytes(image, kind='JPEG'):
    buffer = io.BytesIO()
    if kind == 'PDF':
        image.save(buffer, format='PDF', resolution=100)
    else:
        image.save(buffer, format='JPEG', quality=72, optimize=True)
    return buffer.getvalue()


def site_photo(title, caption, storeys=5, progress=0.6, seed=0):
    """A simple site view: sky, sand, a frame rising to `progress`, a tower crane and a caption bar."""
    image = Image.new('RGB', (800, 600), SKY)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 430, 800, 600], fill=SAND)
    left, width, floor = 180 + (seed % 3) * 40, 380, 52
    built = max(1, round(storeys * progress))
    for level in range(built):
        top = 430 - (level + 1) * floor
        draw.rectangle([left, top, left + width, top + floor - 6], fill=CONCRETE, outline=STEEL, width=2)
        for bay in range(6):
            x = left + 18 + bay * 60
            draw.rectangle([x, top + 12, x + 36, top + floor - 16], fill=(96, 110, 124) if level < built - 1 else (150, 150, 146))
    for column in range(7):  # starter bars above the top slab
        x = left + column * (width // 6)
        draw.line([x, 430 - built * floor, x, 430 - built * floor - 22], fill=STEEL, width=3)
    mast = left + width + 70
    draw.line([mast, 430, mast, 70], fill=(230, 170, 30), width=8)
    draw.line([mast - 260, 80, mast + 90, 80], fill=(230, 170, 30), width=6)
    draw.line([mast - 180, 80, mast - 180, 210], fill=INK, width=2)
    draw.rectangle([mast - 196, 210, mast - 164, 230], fill=STEEL)
    draw.rectangle([0, 548, 800, 600], fill=(255, 255, 255))
    draw.text((16, 554), _plain(title), fill=INK, font=_font(20))
    draw.text((16, 578), _plain(caption), fill=(90, 90, 90), font=_font(14))
    return _bytes(image)


def snag_photo(title, caption, fixed=False):
    """A wall panel: a diagonal crack and a marker before, a clean repaired panel after."""
    image = Image.new('RGB', (800, 600), (236, 232, 224))
    draw = ImageDraw.Draw(image)
    for row in range(0, 540, 90):
        for col in range(0, 800, 200):
            draw.rectangle([col + (100 if row % 180 else 0) - 100, row, col + (100 if row % 180 else 0) + 96, row + 86],
                           outline=(210, 204, 194), width=2)
    if not fixed:
        points = [(250, 120), (300, 190), (290, 250), (360, 330), (350, 400), (420, 470)]
        draw.line(points, fill=(70, 60, 50), width=4)
        draw.ellipse([210, 90, 470, 500], outline=(220, 40, 40), width=5)
    else:
        draw.rectangle([230, 110, 450, 480], fill=(242, 239, 233))
    draw.rectangle([0, 548, 800, 600], fill=(255, 255, 255))
    draw.text((16, 554), _plain(title), fill=INK, font=_font(20))
    draw.text((16, 578), _plain(caption), fill=(90, 90, 90), font=_font(14))
    return _bytes(image)


def delivery_note(number, supplier, order, item, quantity, unit, day):
    """A delivery note as photographed on site."""
    image = Image.new('RGB', (700, 900), (250, 249, 245))
    draw = ImageDraw.Draw(image)
    draw.rectangle([30, 30, 670, 870], outline=INK, width=3)
    draw.text((60, 60), _plain(supplier), fill=INK, font=_font(24))
    draw.text((60, 100), _plain('DELIVERY NOTE  ' + number), fill=INK, font=_font(30))
    rows = [('Date', day.strftime('%d %b %Y')), ('Purchase order', order), ('Deliver to', 'Site store')]
    for index, (label, value) in enumerate(rows):
        draw.text((60, 170 + index * 36), _plain(label), fill=(90, 90, 90), font=_font(18))
        draw.text((260, 170 + index * 36), _plain(value), fill=INK, font=_font(18))
    draw.rectangle([60, 300, 640, 340], fill=(230, 230, 226))
    draw.text((70, 310), _plain('Item'), fill=INK, font=_font(18))
    draw.text((470, 310), _plain('Quantity'), fill=INK, font=_font(18))
    draw.text((70, 356), _plain(item[:42]), fill=INK, font=_font(18))
    draw.text((470, 356), _plain('%s %s' % (quantity, unit)), fill=INK, font=_font(18))
    draw.line([60, 760, 300, 760], fill=INK, width=2)
    draw.line([380, 760, 640, 760], fill=INK, width=2)
    draw.text((60, 770), _plain('Driver'), fill=(90, 90, 90), font=_font(16))
    draw.text((380, 770), _plain('Received by (site)'), fill=(90, 90, 90), font=_font(16))
    draw.line([400, 740, 470, 715, 520, 745, 600, 712], fill=(40, 60, 160), width=3)
    draw.text((60, 830), _plain('Demonstration document'), fill=(150, 150, 150), font=_font(14))
    return _bytes(image.rotate(1.5, expand=True, fillcolor=(120, 110, 100)))


def drawing_sheet(code, title, revision, project, discipline='structural'):
    """An A3-proportioned drawing sheet as a one-page PDF: grid, plan outline and a title block."""
    image = Image.new('RGB', (1400, 990), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 20, 1380, 970], outline=INK, width=4)
    for index in range(7):  # structural grid
        x = 120 + index * 150
        draw.line([x, 80, x, 760], fill=(160, 160, 160), width=1)
        draw.ellipse([x - 16, 44, x + 16, 76], outline=INK, width=2)
        draw.text((x - 5, 52), _plain(chr(65 + index)), fill=INK, font=_font(18))
    for index in range(5):
        y = 120 + index * 150
        draw.line([90, y, 1050, y], fill=(160, 160, 160), width=1)
        draw.text((40, y - 10), _plain(str(index + 1)), fill=INK, font=_font(18))
    draw.rectangle([120, 120, 1020, 720], outline=INK, width=6)
    if discipline == 'mep':
        for index in range(6):
            draw.line([150 + index * 150, 150, 150 + index * 150, 690], fill=(30, 110, 200), width=4)
        draw.line([150, 420, 1000, 420], fill=(200, 60, 40), width=4)
    else:
        for index in range(7):
            for row in range(5):
                draw.rectangle([112 + index * 150, 112 + row * 150, 128 + index * 150, 128 + row * 150], fill=INK)
    draw.rectangle([1080, 600, 1380, 970], outline=INK, width=3)
    for label, value, y in (('Project', project[:28], 620), ('Drawing', title[:28], 690), ('Number', code, 760),
                            ('Revision', revision, 830), ('Status', 'Demonstration sheet', 900)):
        draw.text((1095, y), _plain(label), fill=(90, 90, 90), font=_font(16))
        draw.text((1095, y + 22), _plain(value), fill=INK, font=_font(20))
    return _bytes(image, 'PDF')


class FieldDemo:
    """The r5 additions on top of the year of history: run after the jobs are seeded."""

    def __init__(self, demo):
        self.demo = demo

    def person_env(self, code):
        demo = self.demo
        return demo.env(user=demo.people[code], context=dict(demo.env.context, allowed_company_ids=[demo.company.id]))

    @staticmethod
    def photo(env, record, name, payload, mimetype='image/jpeg'):
        return env['ir.attachment'].create({'name': name, 'raw': payload, 'mimetype': mimetype,
                                            'res_model': record._name, 'res_id': record.id})

    # ------------------------------------------------------------ site receipts

    def site_receipt(self, request, quantity, validate=True):
        """The site engineer confirms the delivery with a photo of the delivery note; stores receive it."""
        from odoo import Command
        demo = self.demo
        engineer = demo.actor_env('technical')
        receipt = engineer['jakh.site.receipt'].create({'request_id': request.id})
        order = request.sudo().purchase_order_id
        line = receipt.line_ids[:1]
        number = 'DN-%05d' % (40000 + receipt.id * 7)
        note = delivery_note(number, order.partner_id.name, order.name, line.product_id.name, quantity, line.uom_id.name, demo.today)
        receipt.write({'delivery_note_ref': number,
                       'photo_ids': [Command.link(self.photo(engineer, receipt, number + '.jpg', note).id)]})
        receipt.line_ids.write({'received_qty': quantity})
        if receipt.line_ids.filtered(lambda line: line.received_qty < line.expected_qty):
            receipt.notes = 'The supplier delivers the rest next week.'
        receipt.action_submit()
        if validate:
            receipt.with_env(self.person_env('storekeeper')).action_validate()
        return receipt

    def waiting_receipt(self, job, product, supplier):
        """This week's delivery, confirmed on site and waiting for the storekeeper."""
        demo = self.demo
        with demo.at(working_day(demo.real_today - timedelta(days=1))):
            request = demo._requisition(job, product, 40, product.standard_price, supplier, 'Site delivery — ' + product.name)
            receipt = self.site_receipt(request, 36, validate=False)
        demo.save(job['prefix'] + 'site_receipt_waiting', receipt)

    # ------------------------------------------------------------ snags

    def snags(self, job):
        from odoo import Command
        demo = self.demo
        engineer, quality = demo.actor_env('technical'), demo.actor_env('quality')
        subcontractor = job['subcontract_order'].partner_id
        lines = job['contract'].line_ids
        titles = SNAGS.get('warehouse' if 'Warehouse' in job['project'].name else subcontractor.name, [
            'Cracked plaster at stair core', 'Door frame out of plumb, level 2', 'Chipped floor tile at lobby'])
        items = list(zip(titles, (32, 12, 3), ('closed', 'started', 'submitted')))
        for index, (title, days_ago, outcome) in enumerate(items):
            line = lines[index % len(lines)]
            with demo.at(working_day(demo.real_today - timedelta(days=days_ago))):
                snag = engineer['jakh.assurance.case'].create({
                    'name': title, 'kind': 'snag', 'project_id': job['project'].id, 'wbs_id': line.wbs_id.id,
                    'contract_line_id': line.id, 'location_id': job['building'].id, 'responsible_partner_id': subcontractor.id,
                    'severity': ['medium', 'low', 'low'][index], 'responsible_id': demo.actors['quality'].id,
                    'due_date': demo.today + timedelta(days=7), 'description': '<p>Found during the snagging walk.</p>'})
                caption = '%s · %s · Demo photo' % (job['spec']['name'], demo.today.strftime('%d %b %Y'))
                snag.write({'photo_before_ids': [Command.link(self.photo(engineer, snag, 'snag-before.jpg', snag_photo(title, caption)).id)]})
                snag.action_submit()
                if outcome == 'submitted':
                    continue
                snag.with_env(quality).action_start()
            if outcome != 'closed':
                continue
            with demo.at(working_day(demo.real_today - timedelta(days=days_ago - 9))):
                snag.write({'resolution': '<p>Subcontractor repaired the defect; checked on site.</p>'})
                snag.action_resolve()
                caption = '%s · %s · Demo photo' % (job['spec']['name'], demo.today.strftime('%d %b %Y'))
                snag.write({'photo_after_ids': [Command.link(self.photo(engineer, snag, 'snag-after.jpg',
                                                                        snag_photo(title + ' — repaired', caption, fixed=True)).id)]})
                snag.with_env(quality).action_close()
        demo.save(job['prefix'] + 'snag_open', snag)

    # ------------------------------------------------------------ project set-up

    def onboarding(self, job):
        """The completed five-step checklist of an awarded project."""
        from odoo import Command
        from demo_walkthrough_fixes import staff_for
        demo = self.demo
        pm = demo.actor_env('project_manager')
        team = [('project_manager', 'project_manager'), ('quantity_surveyor', 'quantity_surveyor'), ('site_engineer', 'site_engineer'),
                ('storekeeper', 'storekeeper'), ('planner', 'planner'), ('quality', 'quality_hse')]
        # The team names the people who do the work, never the View-as accounts (R44 refuses them): each
        # designation's named colleague (login staff.<designation>), made once as R43's walkthrough fixes make it.
        people = {code: staff_for(demo.env, demo.people[code], demo.company)[0] for _role, code in team}
        with demo.at(job['start']):
            action = job['project'].with_env(pm).action_jakh_onboarding()
            onboarding = pm['jakh.project.onboarding'].browse(action['res_id'])
            onboarding.write({'team_line_ids': [Command.create({'role': role, 'user_id': people[code].id}) for role, code in team]})
            onboarding.action_apply_team()
        demo.save(job['prefix'] + 'onboarding', onboarding)

    def new_project(self):
        """A directly awarded project being set up: created by the director, BOQ still to import."""
        demo = self.demo
        director = demo.actor_env('director')
        with demo.at(working_day(demo.real_today - timedelta(days=2))):
            onboarding = director['jakh.project.onboarding'].create({
                'path': 'direct', 'new_project_name': 'Jumeirah Park Villa Renovation (direct award)',
                'client_id': demo.clients[7].id, 'company_id': demo.company.id})
            onboarding.action_step_project()
        demo.save('onboarding_direct', onboarding)

    # ------------------------------------------------------------ portals

    def portals(self, tower):
        """A client, a consultant and a subcontractor who use the portals (View as: Owner (client),
        Consultant and Subcontractor portal). Client and consultant pages follow project memberships."""
        from odoo import Command
        demo = self.demo
        director = demo.actor_env('director')
        demo.env['ir.config_parameter'].sudo().set_bool('jakh_branding.demonstration_database', True)
        client = tower['contract'].partner_id
        client_contact = director['res.partner'].create({'name': 'Rania Saeed', 'parent_id': client.id, 'type': 'contact', 'company_id': demo.company.id,
                                                         'function': "Client's representative"})
        sub_partner = tower['agreement'].partner_id
        sub_contact = director['res.partner'].create({'name': 'Vinod Pillai', 'parent_id': sub_partner.id, 'type': 'contact', 'company_id': demo.company.id,
                                                      'function': 'Commercial manager'})
        ViewAs = demo.env['jakh.view.as']
        client_user = ViewAs._prepare_portal_persona('portal.client', client_contact)
        sub_user = ViewAs._prepare_portal_persona('portal.subcontractor', sub_contact)
        if 'jakh.project.party' in demo.env:
            with demo.at(working_day(demo.real_today - timedelta(days=40))):
                employer = self.appoint(tower, client.commercial_partner_id, 'employer', 'Contract %s' % tower['contract'].name)
                self.grant(employer, client_contact, 'reviewer')
        # The client acknowledged the earlier certificates online; the latest approved one waits for them.
        certificates = demo.env['jakh.payment.certificate'].search(
            [('contract_id', '=', tower['contract'].id), ('state', '=', 'invoiced')], order='date desc', limit=3)
        for certificate in certificates:
            with demo.at(working_day(certificate.date + timedelta(days=4))):
                # Exactly what the portal's respond route records.
                values = {'company_id': certificate.company_id.id, 'partner_id': client.commercial_partner_id.id, 'user_id': client_user.id,
                          'certificate_id': certificate.id, 'decision': 'acknowledged', 'comment': 'Agreed with our quantity surveyor.'}
                if 'project_id' in demo.env['jakh.client.response']._fields:
                    values['project_id'] = tower['project'].id
                demo.env['jakh.client.response'].with_user(client_user).sudo().create(values)
        # This month's payment application from the subcontractor, waiting for the QS.
        line = tower['subcontract_order'].order_line.filtered(lambda row: not row.display_type)[:1]
        with demo.at(working_day(demo.real_today - timedelta(days=1))):
            start = demo.today.replace(day=1)
            application = demo.env['jakh.subcontract.application'].with_user(sub_user).sudo().create({
                'agreement_id': tower['agreement'].id, 'period_start': start, 'period_end': max(start, demo.today),
                'submitted_by': sub_user.id, 'comment': APPLICATION,
                'line_ids': [Command.create({'purchase_line_id': line.id, 'claimed_quantity': 3.5})]})
            sheet = site_photo(*APPLICATION_PHOTO)
            attachment = demo.env['ir.attachment'].with_user(sub_user).sudo().create({
                'name': 'measurement-piling.jpg', 'raw': sheet, 'public': False,
                'res_model': application._name, 'res_id': application.id})
            application.sudo().write({'attachment_ids': [Command.set(attachment.ids)]})
        demo.save('portal_subcontract_application', application.with_env(demo.env))
        summary = {'client': client_user.login, 'subcontractor': sub_user.login}
        if 'jakh.rfi' in demo.env:
            summary['consultant'] = self.consultants(tower)
        return summary

    # ------------------------------------------------------------ consultant portal

    def appoint(self, tower, partner, role, reference):
        party = self.demo.actor_env('director')['jakh.project.party'].create({
            'project_id': tower['project'].id, 'partner_id': partner.id, 'role': role, 'appointment_reference': reference,
            'contract_id': tower['contract'].id if role == 'employer' else False})
        party.action_activate()
        return party

    def grant(self, party, contact, level, disciplines=None, email=None):
        """Portal access through the reviewed wizard, as the director; no invitation email from a demo."""
        director = self.demo.actor_env('director')
        values = {'project_id': party.project_id.id, 'party_id': party.id, 'level': level, 'send_invitation': False,
                  'discipline_ids': [(6, 0, (disciplines.ids if disciplines else []))]}
        values.update({'contact_id': contact.id} if contact.user_ids else {'contact_id': contact.id, 'contact_email': email})
        director['jakh.external.access'].create(values).action_apply()
        return director['jakh.project.party.member'].search([('party_id', '=', party.id), ('partner_id', '=', contact.id)], limit=1)

    def consultants(self, tower):
        """A fictional consulting firm as the Engineer (a Resident Engineer for View as) and an MEP
        sub-consultant, with RFIs and submittals in every state they meet: one overdue, one answered
        with cost impact and its change event, A, C with an R01 resubmission, and pending."""
        demo = self.demo
        director, technical = demo.actor_env('director'), demo.actor_env('technical')
        pm, documents = demo.actor_env('project_manager'), demo.actor_env('documents')
        project = tower['project']
        Partner = director['res.partner']
        firm = Partner.create({'name': 'Al Noor Engineering Consultants', 'is_company': True, 'company_id': demo.company.id})
        mep_firm = Partner.create({'name': 'Coastline MEP Consultants', 'is_company': True, 'company_id': demo.company.id})
        resident = Partner.create({'name': 'Omar Haddad', 'parent_id': firm.id, 'type': 'contact', 'company_id': demo.company.id,
                                   'function': 'Resident Engineer'})
        mep_contact = Partner.create({'name': 'Priya Nair', 'parent_id': mep_firm.id, 'type': 'contact', 'company_id': demo.company.id,
                                      'function': 'MEP sub-consultant', 'email': 'mep.subconsultant@example.com'})
        engineer_user = demo.env['jakh.view.as']._prepare_portal_persona('portal.consultant', resident)
        mep = director['jakh.discipline'].create({'name': 'MEP services', 'code': 'DEMO-MEP', 'company_id': demo.company.id})
        with demo.at(working_day(demo.real_today - timedelta(days=40))):
            engineer = self.appoint(tower, firm, 'engineer', 'Engineer appointment AN-001')
            sub_consultant = self.appoint(tower, mep_firm, 'sub_consultant', 'MEP sub-consultancy CM-014')
            engineer_member = self.grant(engineer, resident, 'reviewer')
            mep_member = self.grant(sub_consultant, mep_contact, 'reviewer', mep, mep_contact.email)
        Response = demo.env['jakh.client.response']
        engineer_says = Response.with_user(engineer_user)
        mep_says = Response.with_user(mep_member.user_id)
        manager = demo.actors['project_manager'].id
        Rfi = technical['jakh.rfi']

        def rfi(days_ago, subject, question, **values):
            with demo.at(working_day(demo.real_today - timedelta(days=days_ago))):
                record = Rfi.create({'subject': subject, 'project_id': project.id, 'question': question, 'manager_id': manager, **values})
                record.action_submit()
            return record

        late = rfi(14, 'Lift pit waterproofing detail', 'Drawing A-310 shows a single membrane at the lift pit; the specification '
                   'asks for two layers. Which applies?', time_impact='possible')
        answered = rfi(24, 'Lobby ceiling height', 'The architectural sections give 3.2 m but the MEP services need 3.0 m. '
                       'Please confirm the finished ceiling level.', cost_impact='yes', time_impact='yes')
        with demo.at(working_day(demo.real_today - timedelta(days=19))):
            engineer_says._jakh_respond(answered.sudo(), 'answer', 'answered', 'Lower the lobby ceiling to 3.0 m and add the '
                                        'bulkhead shown on sketch SK-07. Treat it as a variation.', member=engineer_member.sudo())
        with demo.at(working_day(demo.real_today - timedelta(days=17))):
            answered.with_env(pm).action_raise_change_event()
        mep_rfi = rfi(3, 'Chilled water riser size', 'Drawing M-201 and the schedule disagree on the riser size. Which governs?',
                      discipline_id=mep.id)
        with demo.at(working_day(demo.real_today - timedelta(days=2))):
            mep_says._jakh_respond(mep_rfi.sudo(), 'comment', 'commented', 'Co-review: the schedule size clashes with the cable '
                                   'tray at level 2.', member=mep_member.sudo())

        def submittal(days_ago, code, title, kind, revision='00', previous=None):
            with demo.at(working_day(demo.real_today - timedelta(days=days_ago))):
                document = previous.document_id if previous else technical['jakh.document'].create({
                    'name': title, 'code': code, 'project_id': project.id, 'kind': kind})
                record = technical['jakh.document.revision'].create({
                    'document_id': document.id, 'name': revision, 'summary': title, 'reviewer_id': demo.actors['documents'].id,
                    'due_date': demo.today + timedelta(days=14)})
                technical['ir.attachment'].create({'name': '%s-%s.pdf' % (code, revision), 'mimetype': 'application/pdf',
                                                   'raw': drawing_sheet(code, title, revision, tower['spec']['name'], 'mep'),
                                                   'res_model': record._name, 'res_id': record.id, 'public': False})
                record.action_submit()
                if previous:
                    follow = technical['jakh.submittal'].browse(previous.with_env(technical).action_resubmit()['res_id'])
                    follow.write({'document_revision_id': record.id})
                else:
                    follow = technical['jakh.submittal'].create({'subject': title, 'project_id': project.id, 'manager_id': manager,
                                                                 'document_revision_id': record.id, 'discipline_id': mep.id})
                follow.action_submit()
            return follow

        def review(record, days_ago, code, comment=''):
            with demo.at(working_day(demo.real_today - timedelta(days=days_ago))):
                engineer_says._jakh_respond(record.sudo(), 'review', 'coded', comment, member=engineer_member.sudo(), review_code=code)
                record.with_env(documents).action_apply_code()

        method = submittal(30, 'DEMO-MS-001', 'Method statement: post-tensioned slabs', 'method')
        review(method, 22, 'A')
        method.with_env(pm).action_close()
        pipes = submittal(26, 'DEMO-MAT-001', 'Material submittal: chilled water pipework', 'submittal')
        review(pipes, 15, 'C', 'Submit the pressure rating certificate and the insulation data sheet.')
        resubmitted = submittal(6, 'DEMO-MAT-001', 'Material submittal: chilled water pipework', 'submittal', '01', pipes)
        pending = submittal(2, 'DEMO-MAT-002', 'Material submittal: waterproofing membrane', 'submittal')
        for key, record in (('portal_rfi_overdue', late), ('portal_rfi_answered', answered), ('portal_rfi_mep', mep_rfi),
                            ('portal_submittal_closed', method), ('portal_submittal_resubmitted', resubmitted),
                            ('portal_submittal_pending', pending)):
            demo.save(key, record.with_env(demo.env))
        return engineer_user.login


def diary_photos(demo, diary, job, weeks_ago):
    """Recent diaries carry a site photo; the client sees approved ones in the portal."""
    from odoo import Command
    if Image is None or weeks_ago > 6:
        return
    engineer = diary.env
    progress = 0.55 + 0.07 * (6 - weeks_ago)  # the frame rises week by week
    payload = site_photo('%s — site progress' % job['spec']['name'],
                         '%s · Demo photo' % diary.date.strftime('%d %b %Y'), 5, progress, weeks_ago)
    values = {'photo_ids': [Command.link(FieldDemo.photo(engineer, diary, 'site-%s.jpg' % diary.date, payload).id)]}
    if 'share_with_client' in diary._fields:
        values['share_with_client'] = True
    diary.write(values)


def drawing_file(demo, document, revision, job):
    """The revision's drawing sheet (PDF) instead of a text placeholder."""
    discipline = 'mep' if 'MEP' in document.name else 'structural'
    payload = drawing_sheet(document.code, document.name, revision.name, job['spec']['name'], discipline)
    return revision.env['ir.attachment'].create({'name': '%s-rev-%s.pdf' % (document.code, revision.name), 'raw': payload,
                                                 'mimetype': 'application/pdf', 'res_model': revision._name,
                                                 'res_id': revision.id, 'public': False})


def seed_field(demo):
    """Snags, a waiting site receipt, project set-up and portals for the open jobs."""
    if Image is None:
        return {}
    field, summary = FieldDemo(demo), {}
    open_jobs = [job for job in demo.jobs if not job['spec'].get('closed')]
    for index, job in enumerate(open_jobs):
        field.snags(job)
        if index < 2:
            field.waiting_receipt(job, demo.materials[index], demo.suppliers[index])
    tower = next(job for job in demo.jobs if job['spec']['key'] == 'tower')
    if 'jakh.project.onboarding' in demo.env:
        field.onboarding(tower)
        field.new_project()
    if 'jakh.client.response' in demo.env:
        summary['portal'] = field.portals(tower)
    return summary
