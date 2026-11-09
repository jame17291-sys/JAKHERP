#!/usr/bin/env python3
"""CI only: real native prefork/evented startup, empty data and NO database.

The delayed case adds a sleep to the child entry wrapper only, to reproduce an
HTTP-first readiness race deterministically. Product image/source is unchanged.
This does not test customer authentication, records, browser flows or PDFs.
"""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import time
import uuid

from demo_r19_preview import EVENTED_PROBE, load_rehearsal, wait_for_evented


class Commands:
    @staticmethod
    def command(*args, timeout=600):
        return subprocess.check_output(args, text=True, stderr=subprocess.PIPE, timeout=timeout).strip()


def check(image):
    if os.getuid() != 0 or not re.fullmatch(r'sha256:[a-f0-9]{64}', image):
        raise RuntimeError('Use sudo on a disposable CI runner and an immutable local test image')
    os.umask(0o077)
    root = Path.cwd() / 'work'
    root.mkdir(exist_ok=True)
    base = Commands()
    rehearsal = load_rehearsal()
    results = []
    for case in ('canonical', 'delayed-child'):
        token = uuid.uuid4().hex
        name = 'jakh-r19-native-evented-' + token[:12]
        work = Path(tempfile.mkdtemp(prefix='native-evented-', dir=root))
        try:
            control, data = work / 'control', work / 'empty-data'
            control.mkdir(mode=0o700);data.mkdir(mode=0o700)
            os.chown(control, 101, 101);os.chown(data, 101, 101)
            cfg = control / 'worker.conf'
            # Empty db_name prevents registry preloading; a nonexistent Unix
            # socket plus network-none make any retained database inaccessible.
            values = {'addons_path':'/opt/jakh-runtime/vendor/jakh_erp/addons,/opt/jakh-runtime/addons',
                'data_dir':'/var/lib/jakh-odoo','db_name':'','db_host':'/fixture/no-database',
                'db_user':'jakh_worker_fixture','db_password':secrets.token_urlsafe(48),
                'admin_passwd':secrets.token_urlsafe(48),'dbfilter':'^jakh_worker_fixture$',
                'list_db':False,'http_interface':'0.0.0.0','http_port':8069,'gevent_port':8072,
                'workers':2,'max_cron_threads':0,'proxy_mode':True,'with_demo':False}
            cfg.write_text('[options]\n' + ''.join(str(k)+' = '+str(v)+'\n' for k,v in values.items()))
            os.chown(cfg,101,101);cfg.chmod(0o400)
            entry = '/opt/jakh-runtime/vendor/jakh-erp'
            if case == 'delayed-child':
                wrapper = control / 'delayed.py'
                wrapper.write_text("import sys,time\nif len(sys.argv)>1 and sys.argv[1]=='gevent':time.sleep(8)\nfrom jakh_erp.cli.command import main\nmain()\n")
                os.chown(wrapper,101,101);wrapper.chmod(0o400)
                entry = '/fixture/delayed.py'
            base.command('docker','run','-d','--name',name,'--label','jakh.restore-check='+token,
                '--pull','never','--network','none','--user','101:101','--read-only','--cap-drop','ALL',
                '--security-opt','no-new-privileges','--memory','2g','--pids-limit','256','--cpus','1',
                '--tmpfs','/tmp:rw,noexec,nosuid,mode=1777,size=256m',
                '--mount','type=bind,src=%s,dst=/fixture,readonly'%control,
                '--mount','type=bind,src=%s,dst=/var/lib/jakh-odoo'%data,
                '--entrypoint','python',image,'-B',entry,'-c','/fixture/worker.conf')
            started=time.monotonic()
            for _ in range(90):
                http=json.loads(base.command('docker','exec',name,'python','-c',EVENTED_PROBE.replace('8072','8069'),timeout=10))
                if http=={'ready':True}:break
                time.sleep(.2)
            else:raise RuntimeError('Real native HTTP worker failed to start')
            http_seconds=round(time.monotonic()-started,2)
            early=json.loads(base.command('docker','exec',name,'python','-c',EVENTED_PROBE,timeout=10))
            if case=='delayed-child' and early.get('ready') is not False:
                raise RuntimeError('Delayed real-worker negative control did not reproduce the old failure')
            ready=wait_for_evented(base,name,token,work,timeout=90,interval=.5)
            # Docker sends the app's stderr logs to our stderr stream; capture
            # both privately and only return source-independent booleans.
            logs=subprocess.run(['docker','logs','--tail','200',name],capture_output=True,timeout=30)
            text=(logs.stdout+logs.stderr).decode(errors='replace')
            if 'Evented/WebSocket service running on' not in text or "Unknown command 'gevent'" in text:
                raise RuntimeError('A real native evented service did not announce readiness')
            results.append({'case':case,'http_ready_seconds':http_seconds,
                'old_one_shot_refused':early.get('ready') is False,'evented_readiness':ready,
                'real_native_evented_running':True})
        finally:
            rehearsal.remove_owned(base,name,token)
            shutil.rmtree(work)
    print(json.dumps({'stage':'r19-real-native-worker-readiness','passed':True,'image':image,
        'database_access':'none; empty db_name, nonexistent Unix socket, network none',
        'uid':101,'read_only':True,'workers':2,'cron_threads':0,'cases':results,
        'published_ports':[],'customer_or_vm_access':False},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image',required=True)
    check(parser.parse_args().image)
