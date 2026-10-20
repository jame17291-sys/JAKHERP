"""Private website intake and the administrator page at jakh.net/enquiries."""
import json
from urllib.parse import urlencode

from odoo import SUPERUSER_ID, fields, http
from odoo.exceptions import ValidationError
from odoo.http import request

from ..models.website_enquiry import KINDS, STATES

MAX_INTAKE_BYTES = 8192
PAGE_SIZE = 50
OPEN_STATES = ('new', 'contacted', 'demo_booked')


def _json(status, payload):
    return request.make_json_response(payload, status=status, headers=[
        ('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex, nofollow')])


class JakhEnquiries(http.Controller):

    @http.route('/jakh-intake/enquiry', type='http', auth='none', methods=['POST'], csrf=False, readonly=False,
                save_session=False)
    def intake(self, **_kwargs):
        # Reached only through the gateway's internal listener; the key is the
        # second, independent control. Never log or echo the submitted body.
        env = request.env(user=SUPERUSER_ID)
        Enquiry = env['jakh.website.enquiry']
        authorization = request.httprequest.headers.get('Authorization', '')
        if not authorization.startswith('Bearer ') or not Enquiry._intake_key_matches(authorization[7:]):
            return _json(401, {'ok': False})
        body = request.httprequest.get_data(cache=False)
        if len(body) > MAX_INTAKE_BYTES:
            return _json(413, {'ok': False})
        try:
            payload = json.loads(body.decode('utf-8'))
            enquiry = Enquiry._intake(payload)
        except (ValueError, UnicodeDecodeError, ValidationError):
            return _json(400, {'ok': False})
        return _json(200, {'ok': True, 'id': enquiry.id})

    def _administrator(self):
        if not request.env.user.has_group('base.group_system'):
            return request.render('jakh_branding.enquiries_forbidden', status=403)
        return None

    @http.route('/enquiries', type='http', auth='user', methods=['GET'], readonly=True)
    def enquiries(self, status='open', form='', q='', page='1', **_kwargs):
        if (denied := self._administrator()):
            return denied
        Enquiry = request.env['jakh.website.enquiry']
        domain = []
        if status == 'open':
            domain.append(('state', 'in', OPEN_STATES))
        elif status in dict(STATES):
            domain.append(('state', '=', status))
        else:
            status = 'all'
        if form in dict(KINDS):
            domain.append(('kind', '=', form))
        else:
            form = ''
        q = (q or '').strip()[:100]
        if q:
            domain += ['|', '|', ('name', 'ilike', q), ('email', 'ilike', q), ('company', 'ilike', q)]
        page = int(page) if str(page).isdigit() and int(page) > 0 else 1
        total = Enquiry.search_count(domain)
        records = Enquiry.search(domain, limit=PAGE_SIZE, offset=(page - 1) * PAGE_SIZE)
        counts = dict(Enquiry._read_group([], ['state'], ['__count']))

        def link(**changes):
            query = {'status': status, 'form': form, 'q': q, 'page': page, **changes}
            return '/enquiries?' + urlencode({key: value for key, value in query.items() if value not in ('', None)})

        return request.render('jakh_branding.enquiries_list', {
            'enquiries': records, 'status': status, 'form': form, 'q': q, 'page': page, 'total': total,
            'pages': max(1, -(-total // PAGE_SIZE)), 'counts': counts, 'link': link,
            'open_count': sum(counts.get(state, 0) for state in OPEN_STATES),
            'states': Enquiry._fields['state']._description_selection(request.env),
            'kinds': Enquiry._fields['kind']._description_selection(request.env),
            'today': fields.Date.context_today(Enquiry),
        }, headers=[('Cache-Control', 'no-store')])

    @http.route('/enquiries/<int:enquiry_id>', type='http', auth='user', methods=['GET', 'POST'])
    def enquiry(self, enquiry_id, **post):
        if (denied := self._administrator()):
            return denied
        enquiry = request.env['jakh.website.enquiry'].browse(enquiry_id).exists()
        if not enquiry:
            return request.not_found()
        saved = False
        if request.httprequest.method == 'POST':
            values = {}
            if post.get('state') in dict(STATES):
                values['state'] = post['state']
            follow_up = (post.get('follow_up_date') or '').strip()
            try:
                values['follow_up_date'] = fields.Date.to_date(follow_up) if follow_up else False
            except ValueError:
                pass
            values['notes'] = (post.get('notes') or '')[:5000]
            enquiry.write(values)
            saved = True
        return request.render('jakh_branding.enquiry_detail', {
            'enquiry': enquiry, 'saved': saved,
            'states': enquiry._fields['state']._description_selection(request.env),
            'reply': 'mailto:%s?%s' % (enquiry.email, urlencode(
                {'subject': request.env._('Your JAKH enquiry')}).replace('+', '%20')),
        }, headers=[('Cache-Control', 'no-store')])
