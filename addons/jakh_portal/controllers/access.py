"""Who may see what in the JAKH portals, and how files come in.

Every client and consultant route first resolves a live project membership of the signed-in
user (jakh.project.party.member) for the tool it serves and answers 404 otherwise, before any
record is read. Records are then read with sudo and turned into plain read models (views.py);
templates never receive a sudo recordset of a JAKH model.
"""
from odoo.http import request
from odoo.tools.mimetypes import guess_mimetype

from ..models.parties import OWNER_ROLES

CERTIFICATE_STATES = ('approved', 'invoiced')
# Finance prices a variation before the client sees it; drafts, submissions and internal rejections stay internal.
VARIATION_STATES = ('priced', 'approved', 'certified')
# Raster formats only: an SVG or HTML upload must never run as a page on the ERP's origin.
PHOTO_TYPES = ('image/jpeg', 'image/png', 'image/webp', 'image/gif')
FILE_TYPES = ('application/pdf',) + PHOTO_TYPES
MAX_FILES, MAX_FILE_BYTES = 10, 20 * 1024 * 1024


class UploadRefused(ValueError):
    pass


def live_members(project=None):
    return request.env['jakh.project.party.member']._jakh_live(project=project)


def member_for(project_id, tool, level='viewer'):
    """The project and the user's membership allowing ``tool`` at ``level``, or 404."""
    project = request.env['project.project'].sudo().browse(int(project_id)).exists()
    if not project:
        raise request.not_found()
    member = live_members(project).filtered(lambda row: row._jakh_can(tool, level))[:1]
    if not member:
        raise request.not_found()
    return project, member


def member_of(record_project, tool, level='viewer'):
    """The membership on an already loaded record's project, or 404."""
    member = live_members(record_project).filtered(lambda row: row._jakh_can(tool, level))[:1] if record_project else None
    if not member:
        raise request.not_found()
    return member


def is_owner(member):
    return member.role in OWNER_ROLES


def safe_name(name):
    name = (name or '').replace('\\', '/').rsplit('/', 1)[-1].strip()
    return ''.join(char for char in name if char.isprintable())[:120] or 'file'


def read_uploads(field='files'):
    """At most 10 PDF or raster image files of 20 MB each, typed by their content, not their name."""
    uploads = [upload for upload in request.httprequest.files.getlist(field) if upload.filename]
    if len(uploads) > MAX_FILES:
        raise UploadRefused('count')
    result = []
    for upload in uploads:
        data = upload.read(MAX_FILE_BYTES + 1)
        if not data:
            continue
        if len(data) > MAX_FILE_BYTES:
            raise UploadRefused('size')
        mimetype = guess_mimetype(data)
        if mimetype not in FILE_TYPES:
            raise UploadRefused('type')
        result.append((safe_name(upload.filename), data, mimetype))
    return result


def in_view_as():
    """An administrator is viewing a demonstration persona (jakh_branding's View as)."""
    return bool(request.session.get('jakh_view_as'))
