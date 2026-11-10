"""Owner-run comparison of an existing failed navigation rehearsal; no live mounts."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import uuid

import update_public_form_navigation as M
R=M.R
P=M.P
FAILED_SOURCE='9b381d5f3f9b9ddf4f07b35f7e23991db195faab'


def summarize(before,after):
    """Only source menu/action XMLIDs and aggregate counts leave the private review."""
    groups={}
    for uid in set(before['users'])|set(after['users']):
        old={tuple(row) for row in before['users'].get(uid,[])}
        new={tuple(row) for row in after['users'].get(uid,[])}
        if old==new:continue
        def describe(rows,source):
            return sorted([source['menus'].get(str(row[0]),'<unmapped menu>'),row[1],source['actions'].get(str(row[1])+':'+str(row[2]),'<unmapped action>')] for row in rows)
        change={'removed':describe(old-new,before),'added':describe(new-old,after)}
        key=json.dumps(change,sort_keys=True)
        groups[key]=groups.get(key,0)+1
    return {'users_checked':len(before['users']),'affected_users':sum(groups.values()),
            'differences':[{'users':count,**json.loads(key)} for key,count in sorted(groups.items())],
            'user_identifiers_or_record_values_printed':False}


def require_state(root,state):
    if root.resolve()!=root or root.is_symlink() or root.stat().st_mode & 0o077:
        raise RuntimeError('Ordinary private failed rehearsal folder required')
    if state.get('source')!=FAILED_SOURCE or state.get('committed') or state.get('database_changed') or state.get('original_stopped'):
        raise RuntimeError('Only the recorded preflight failure can be inspected')
    if state.get('parent_app') not in ('jakh-demo-r19-live','jakh-demo-r20-live'):
        raise RuntimeError('Unexpected recorded parent')
    if not re.fullmatch('sha256:[a-f0-9]{64}',state.get('image','')):
        raise RuntimeError('Recorded candidate image required')


def payload():
    tail="print('MENU_SCOPE_JSON:'+json.dumps(result,sort_keys=True))"
    if M.MENU_SNAPSHOT.count(tail)!=1:raise RuntimeError('Reviewed read-only snapshot format differs')
    return M.MENU_SNAPSHOT.replace(tail,r'''
ids=sorted({row[0] for rows in result.values() for row in rows})
menus=env['ir.ui.menu'].browse(ids).get_external_id()
actions={}
for model in sorted({row[1] for rows in result.values() for row in rows}):
    action_ids=sorted({row[2] for rows in result.values() for row in rows if row[1]==model})
    for key,value in env[model].browse(action_ids).get_external_id().items():actions[model+':'+str(key)]=value or '<unmapped action>'
roots=('jakh_core.menu_area_sales','jakh_core.menu_area_people','jakh_core.menu_area_productivity','jakh_core.menu_area_projects','jakh_estimate.menu_estimates')
layout={}
for xmlid in roots:
    menu=env.ref(xmlid,raise_if_not_found=False)
    if not menu:layout[xmlid]={'exists':False};continue
    layout[xmlid]={'exists':True,'active':menu.active,'parent':menu.parent_id.get_external_id().get(menu.parent_id.id,False),
        'action':menu.action.get_external_id().get(menu.action.id,False) if menu.action else False,
        'groups':sorted(menu.group_ids.get_external_id().values())}
visibility={}
for person in people:
    scoped=api.Environment(cr,person.id,{'allowed_company_ids':person.company_ids.ids,'lang':'en_US'},su=False)
    model=scoped['ir.ui.menu'];allowed=set(model._visible_menu_ids());hidden=set(model._load_menus_blacklist())
    flags=[]
    for xmlid in roots:
        menu=scoped.ref(xmlid,raise_if_not_found=False)
        flags.append([xmlid,bool(menu and menu.id in allowed),bool(menu and menu.id in hidden)])
    key=json.dumps(flags,sort_keys=True);visibility[key]=visibility.get(key,0)+1
print('MENU_REVIEW_JSON:'+json.dumps({'users':result,'menus':menus,'actions':actions,'layout':layout,
    'root_visibility':[{'users':count,'roots':json.loads(key)} for key,count in sorted(visibility.items())]},sort_keys=True))
''')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--token',required=True);args=parser.parse_args()
    if os.getuid()!=0 or socket.gethostname()!='instance-20261015-185136' or not re.fullmatch('[a-f0-9]{12}',args.token):
        raise RuntimeError('Exact owner-operated VM/rehearsal token required')
    os.umask(0o077)
    lock=open('/var/lib/jakh-demo-reset/reset.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    root=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'/('public-r21-live-'+args.token)
    state=json.loads((root/'state.private.json').read_text());require_state(root,state)
    # Every host probe logs through R.run; initialize its private destination first.
    R.WORK=root
    old=R.inspect(state['parent_app'])
    if old['Image']!=state['parent_image'] or not old['State']['Running']:raise RuntimeError('Original demo is not running on its recorded image')
    if set(state.get('source_files_sha256',{}))!=set(M.FILES):raise RuntimeError('Exact product overlay inventory required')
    active=R.run('docker','ps','-q').decode().split()
    for container in active:
        for mount in R.inspect(container).get('Mounts',[]):
            if str(mount.get('Source','')).startswith(str(root/'sandbox')+'/'):
                raise RuntimeError('Failed sandbox still has an active container; inspect its existing job first')
    for name,sha in state['source_files_sha256'].items():
        if name not in M.FILES or R.digest(Path(__file__).resolve().parents[2]/name)!=sha:raise RuntimeError('Original reviewed product files differ')
    R.run('docker','image','inspect',state['image']);R.run('docker','image','inspect',state['parent_image'])
    if shutil.disk_usage(root).free<1200*1024**2:raise RuntimeError('At least 1200 MiB free required for disposable comparison copies')
    work=root/('menu-review-'+uuid.uuid4().hex[:12]);work.mkdir(mode=0o700);R.WORK=work;R.IMAGE=state['image']
    protected={name:R.inspect(name)['Image'] for name in (state['parent_app'],R.DB,'jakh-crm-live','jakh-public-website-1','jakh-public-gateway-1')}
    answer={};containers=[]
    try:
        for kind,image in (('before',state['parent_image']),('after',state['image'])):
            folder=work/kind;folder.mkdir(mode=0o700)
            if kind=='before':R.restore_pair(root/'preflight-before',folder)
            else:
                for part in ('pg','data'):
                    (folder/part).mkdir(mode=0o700)
                    R.run('docker','run','--rm','--network','none','--user','0:0',
                          '-v',str(root/'sandbox'/part)+':/from:ro','-v',str(folder/part)+':/copy',
                          '--entrypoint','sh',state['image'],'-eu','-c','tar -C /from -cf - . | tar -C /copy -xf -')
            sockets=folder/'socket';sockets.mkdir();sockets.chmod(0o777)
            name='jakh-menu-review-'+work.name.rsplit('-',1)[-1]+'-'+kind
            containers.append(name)
            R.phase('inspect '+kind+' native menu access on a disposable copy; live services stay running')
            R.run('docker','run','-d','--name',name,'--label','jakh.menu-review='+work.name,'--network','none','--memory','768m',
                  '-e','POSTGRES_USER='+state['bootstrap_user'],'-v',str(folder/'pg')+':/var/lib/postgresql/data',
                  '-v',str(sockets)+':/var/run/postgresql',R.PG_IMAGE)
            M.review.ready(name,state['bootstrap_user'])
            answer[kind]=M.C.marker_json(M.cli(image,root/'sandbox/clone.conf',folder/'data',payload(),socket_dir=sockets),'MENU_REVIEW_JSON:')
            R.run('docker','rm','-f',name);containers.remove(name)
        result={'stage':'failed-navigation-menu-review','release_token':args.token,**summarize(answer['before'],answer['after']),
                'scope':'existing cold checkpoint and failed sandbox copied privately; no live data mounts','public_services_changed':False}
        for name,image in protected.items():
            info=R.inspect(name)
            if info['Image']!=image or not info['State']['Running']:raise RuntimeError('Public service identity/running state differs after private inspection')
        P.save(work/'summary.private.json',result)
        # Compact source-only metadata avoids another truncated terminal tail.
        counts={}
        for group in result['differences']:
            for direction in ('removed','added'):
                for menu,_model,_action in group[direction]:
                    counts[(direction,menu)]=counts.get((direction,menu),0)+group['users']
        concise={'stage':result['stage'],'users_checked':result['users_checked'],'affected_users':result['affected_users'],
                 'menu_counts':[[direction,menu,count] for (direction,menu),count in sorted(counts.items())],
                 'layout_before':answer['before'].get('layout'), 'layout_after':answer['after'].get('layout'),
                 'root_visibility_after':answer['after'].get('root_visibility'),'public_services_changed':False}
        P.save(work/'layout-summary.private.json',concise);print(json.dumps(concise,separators=(',',':')),flush=True)
    finally:
        for name in containers:
            if P.exists(name) and R.inspect(name)['Config'].get('Labels',{}).get('jakh.menu-review')==work.name:R.run('docker','rm','-f',name)
        for kind in ('before','after'):
            if (work/kind).exists():shutil.rmtree(work/kind)


if __name__=='__main__':
    try:main()
    except Exception as error:
        print(json.dumps(R.failure_report(error),indent=2),flush=True)
        raise SystemExit(1)
