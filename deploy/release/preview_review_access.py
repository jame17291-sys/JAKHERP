#!/usr/bin/env python3
"""Owner-operated account access for ONE retained disposable R19 preview only.

Never read/reset existing passwords or modify the public ERP/OPS. A new private
review user receives the retained owner's groups/companies. The supplied secret
arrives only on stdin and is never printed, written to disk, or put in argv.
"""
import json
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import subprocess

PREVIEW_ID = '11930ae619fb4154ae0a75420ac10bcd'
IMAGE = 'sha256:45271849babf30fbf8a954c083628068b5b9c14f138f438ebfd738b3f2620140'
LOGIN = 'review.owner@jakh.test'
APP = 'jakh-r19-rehearsal-app-' + PREVIEW_ID[:12]

ACCOUNT_PAYLOAD = r'''
import json,logging,sys
logging.disable(logging.CRITICAL)
secret=json.loads(sys.stdin.read(4096))['password']
try:
    import jakh_erp
    from jakh_erp import api,SUPERUSER_ID,fields
    from jakh_erp.modules.registry import Registry
    jakh_erp.tools.config.parse_config(['-c','/tmp/rehearsal.conf','--no-http'])
    registry=Registry('jakh_prod')
    with registry.cursor() as cr:
        env=api.Environment(cr,SUPERUSER_ID,{})
        owner=env.ref('base.user_admin')
        if owner.id<=1 or not owner.active or owner.share:
            raise RuntimeError('Owner identity guard')
        original_ids=env['res.users'].with_context(active_test=False).search([]).ids
        def originals():
            cr.execute("SELECT md5(coalesce(string_agg((to_jsonb(u)-'write_date'-'write_uid')::text,',' ORDER BY id),'')) FROM res_users u WHERE id=ANY(%s)",[original_ids])
            rows=cr.fetchone()[0]
            cr.execute("SELECT md5(coalesce(string_agg(uid::text||':'||gid::text,',' ORDER BY uid,gid),'')) FROM res_groups_users_rel WHERE uid=ANY(%s)",[original_ids])
            return rows,cr.fetchone()[0]
        marker_name='review_owner_11930ae619fb4154ae0a75420ac10bcd'
        marker=env['ir.model.data'].search([('module','=','jakh_private_preview'),('name','=',marker_name)])
        existing=env['res.users'].with_context(active_test=False).search([('login','=','review.owner@jakh.test')])
        created=not bool(existing)
        if existing:
            if len(existing)!=1 or not marker or marker.model!='res.users' or marker.res_id!=existing.id or existing.id==owner.id:
                raise RuntimeError('Review identity collision')
            original_ids.remove(existing.id)
        elif marker:
            raise RuntimeError('Review marker mismatch')
        before=originals()
        queued=env['mail.mail'].search_count([])
        context={'no_reset_password':True,'mail_create_nolog':True,'mail_create_nosubscribe':True,'tracking_disable':True}
        values={'name':'Private preview review owner','login':'review.owner@jakh.test','email':False,
            'password':secret,'active':True,'company_id':owner.company_id.id,
            'company_ids':[fields.Command.set(owner.company_ids.ids)],
            'group_ids':[fields.Command.set(owner.group_ids.ids)],'lang':owner.lang,'tz':owner.tz}
        if created:
            user=env['res.users'].with_context(**context).create(values)
            env['ir.model.data'].create({'module':'jakh_private_preview','name':marker_name,
                'model':'res.users','res_id':user.id,'noupdate':True})
        else:
            user=existing
            if not user.active:raise RuntimeError('Review permission guard')
            # Idempotent verification only. Never rotate even the review
            # password implicitly or trigger native password-change mail.
        env.flush_all()
        actor=api.Environment(cr,user.id,{'allowed_company_ids':owner.company_ids.ids})
        if user.share or not actor.user.has_group('base.group_system') or not actor.user.has_group('jakh_core.group_platform_owner'):
            raise RuntimeError('Review permission guard')
        auth=actor.user._check_credentials({'type':'password','password':secret},{'interactive':True})
        if auth['uid']!=user.id:raise RuntimeError('Review password guard')
        after=originals()
        if after[0]!=before[0]:raise RuntimeError('Existing user row guard')
        if after[1]!=before[1]:raise RuntimeError('Existing user groups guard')
        if env['mail.mail'].search_count([])!=queued:raise RuntimeError('Mail isolation guard')
        cr.commit()
    result={'stage':'private-preview-review-access','passed':True,'login':'review.owner@jakh.test',
        'created':created,'owner_permissions':True,'password_verified':True,'existing_accounts_unchanged':True,
        'mail_queued':False,'original_owner_password_tested':False,'live_services_changed':False}
    print('JAKH_REVIEW_ACCESS_JSON:'+json.dumps(result))
except Exception as error:
    codes={'Owner identity guard':'owner_identity','Review identity collision':'review_collision',
        'Review marker mismatch':'review_marker','Review permission guard':'review_permissions',
        'Review password guard':'password_verification','Existing user row guard':'existing_user_rows',
        'Existing user groups guard':'existing_user_groups','Mail isolation guard':'mail_isolation'}
    result={'passed':False,'error_class':type(error).__name__}
    if str(error) in codes:result['error_code']=codes[str(error)]
    print('JAKH_REVIEW_ACCESS_JSON:'+json.dumps(result))
    raise SystemExit(1)
'''


def validate_secret(value):
    if not isinstance(value,str) or not 16<=len(value)<=256 or any(c in value for c in '\r\n\x00'):
        raise RuntimeError('Choose a password between 16 and 256 characters, without line breaks')


def validate_answer(answer):
    boolean_keys={'passed','created','owner_permissions','password_verified','existing_accounts_unchanged',
                  'mail_queued','original_owner_password_tested','live_services_changed'}
    if (not isinstance(answer,dict) or set(answer)!={'stage','login',*boolean_keys}
            or answer['stage']!='private-preview-review-access' or answer['login']!=LOGIN
            or any(type(answer[key]) is not bool for key in boolean_keys)
            or any(answer[key] is not True for key in ('passed','owner_permissions','password_verified','existing_accounts_unchanged'))
            or any(answer[key] is not False for key in ('mail_queued','original_owner_password_tested','live_services_changed'))):
        raise RuntimeError('Private review setup receipt differs; no raw result printed')


def private_receipt():
    home=Path(pwd.getpwnam('jame17291').pw_dir)
    root=home/'.jakh-releases/demo-20261109-r19-preparation'
    path=root/('private-preview-'+PREVIEW_ID+'.private.json')
    info=path.lstat()
    if (root.is_symlink() or not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode&0o077):
        raise RuntimeError('Expected the root-owned private preview receipt')
    receipt=json.loads(path.read_text())
    if (receipt.get('image')!=IMAGE or receipt.get('passed') is not True
            or receipt.get('cutover_performed') is not False or receipt.get('sandbox_removed') is not False
            or receipt.get('private_preview',{}).get('token')!=PREVIEW_ID):
        raise RuntimeError('This is not the running disposable preview')
    work=Path(receipt['private_preview']['work'])
    if work.parent!=root or work.is_symlink() or not work.is_dir() or not work.name.startswith('r19-rehearsal-'):
        raise RuntimeError('Private preview directory differs')
    return root,work


def validate_container(info, work):
    expected={'/var/lib/jakh-odoo':str(work/'data'),'/run/postgresql':str(work/'socket'),'/rehearsal':str(work/'control')}
    mounts=info.get('Mounts',[])
    actual={item['Destination']:item['Source'] for item in mounts if item.get('Type')=='bind'}
    if (info.get('Name')!='/'+APP or info.get('Image')!=IMAGE
            or info.get('Config',{}).get('User')!='101:101'
            or info.get('Config',{}).get('Labels',{}).get('jakh.restore-check')!=PREVIEW_ID
            or info.get('State',{}).get('Running') is not True or actual!=expected
            or any(item.get('Type')!='bind' and not (item.get('Type')=='tmpfs' and item.get('Destination')=='/tmp') for item in mounts)):
        raise RuntimeError('Refusing account changes outside the exact private preview container')


def run(password):
    validate_secret(password)
    if os.getuid()!=0 or socket.gethostname().split('.')[0]!='instance-20261015-185136':
        raise RuntimeError('Run as root only on the recorded VM')
    os.umask(0o077)
    root,work=private_receipt()
    inspected=subprocess.run(['docker','inspect',APP],capture_output=True,text=True,timeout=30)
    if inspected.returncode:
        raise RuntimeError('Private preview container is unavailable')
    validate_container(json.loads(inspected.stdout)[0],work)
    child=subprocess.run(['docker','exec','-i','--user','101:101',APP,'python','-B','-c',ACCOUNT_PAYLOAD],
        input=json.dumps({'password':password}),capture_output=True,text=True,timeout=300)
    lines=[line for line in child.stdout.splitlines() if line.startswith('JAKH_REVIEW_ACCESS_JSON:')]
    # Never echo native output/error messages: a future dependency could include
    # record values or the supplied credential in an exception argument.
    if len(lines)!=1:
        raise RuntimeError('Private review setup failed without a safe result; no raw logs printed')
    answer=json.loads(lines[0].split(':',1)[1])
    if child.returncode or answer.get('passed') is not True:
        code=answer.get('error_class','UnknownError')
        code=code if isinstance(code,str) and re.fullmatch('[A-Za-z]+',code) else 'UnknownError'
        detail=answer.get('error_code','unspecified_guard')
        detail=detail if isinstance(detail,str) and re.fullmatch('[a-z_]+',detail) else 'unspecified_guard'
        raise RuntimeError('Private review setup stopped: '+code+'/'+detail+'; no credential output')
    validate_answer(answer)
    path=root/('review-access-'+PREVIEW_ID+'.private.json')
    path.write_text(json.dumps(answer,indent=2)+'\n');path.chmod(0o600)
    print(json.dumps(answer,indent=2))
