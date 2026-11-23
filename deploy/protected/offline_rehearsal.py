"""Bounded, fresh synthetic DB rehearsal. Never starts an ERP web server.

Uses private local test keys, not hardware protection. Only a new workspace
directory and dedicated loopback PostgreSQL port are allowed. Always requests
shutdown of the database cluster this invocation created.
"""
import argparse
import configparser
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from types import SimpleNamespace


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--postgres',type=Path,required=True)
    parser.add_argument('--port',type=int,default=27816)
    args=parser.parse_args()
    os.umask(0o077)
    repository=Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(repository/'scripts'))
    import native_staging as staging
    build=args.build.resolve(strict=True)
    root=args.root.absolute()
    # Reject before entering the cleanup block. An existing marked cluster
    # belongs to another invocation and must never be stopped or rewritten.
    if root.exists() or root.is_symlink():
        raise ValueError('new_synthetic_rehearsal_directory_required')
    if not root.parent.resolve(strict=True).is_relative_to(staging.WORK_ROOT.resolve()):
        raise ValueError('internal_workspace_directory_required')
    if not (build/'build-receipt.json').is_file():
        raise ValueError('completed_internal_build_required')
    framework = json.loads((build/'build-receipt.json').read_text()).get('framework_package', 'odoo')
    if framework not in ('odoo', 'jakh_erp'):
        raise ValueError('unknown_native_package_name')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',args.port))
    # TCP SCRAM only; avoid macOS's 103-byte Unix socket path limit. This
    # override applies solely to this newly marked synthetic test cluster.
    def start(cfg):
        staging.checked([args.postgres/'bin/pg_ctl','-D',root/'pgdata','-l',root/'postgres.log',
            '-o',f"-p {args.port} -h 127.0.0.1 -k ''",'-w','start'])
    staging.pg_start=start
    receipt={'synthetic_only':True,'hardware_key_release_used':False,
             'full_erp_initialized':False,'test_database_stopped':False,
             'customer_distribution_approved':False,'http_server_started':False}
    log=None
    try:
        # Capture PostgreSQL setup output; never print private config values.
        with open(os.devnull,'w') as quiet:
            import contextlib
            with contextlib.redirect_stdout(quiet):
                staging.prepare(SimpleNamespace(root=root,source=build/'public/runtime',
                    postgres=args.postgres,python=Path(sys.executable),pg_port=args.port,http_base_port=28910))
        cfg=staging.settings(root)
        for customer in cfg['customers'].values():
            config=configparser.ConfigParser(interpolation=None);config.read(customer['config'])
            config['options']['addons_path']=','.join(map(str,(
                build/'public/runtime'/framework/'addons', build/'public/addons')))
            output=io.StringIO();config.write(output)
            Path(customer['config']).write_text(output.getvalue())
        log=root/'erp-initialization.log'
        print('Initializing the encrypted ERP in a fresh synthetic database; HTTP remains disabled.',flush=True)
        with log.open('x') as output:
            result=subprocess.run([sys.executable,'-B','-m','deploy.protected.internal_entry',
                '--build',str(build),'--staging',str(root),'--initialize'],
                cwd=repository,stdout=output,stderr=subprocess.STDOUT,timeout=1200,
                env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
        receipt['initialization_exit_code']=result.returncode
        receipt['full_erp_initialized']=result.returncode==0
        if result.returncode==0:
            staging.update_customer_state(root,'a',initialized=True,
                modules=json.loads((build/'distribution.json').read_text())['modules'])
            code=('import json\nfrom deploy.protected.offline_checks import run\n'
                f'result=run(env,{str(build)!r})\n'
                f'open({str(root/"orm-checks.json")!r},"x").write(json.dumps(result,indent=2)+"\\n")\n')
            with (root/'orm-checks.log').open('x') as output:
                check=subprocess.run([sys.executable,'-B','-m','deploy.protected.internal_entry',
                    '--build',str(build),'--staging',str(root)],input=code,text=True,
                    cwd=repository,stdout=output,stderr=subprocess.STDOUT,timeout=300,
                    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
            receipt['orm_check_exit_code']=check.returncode
            if (root/'orm-checks.json').is_file():
                receipt['orm_checks']=json.loads((root/'orm-checks.json').read_text())
            if check.returncode==0:
                code=('import json\nfrom deploy.protected.offline_checks import run_startup\n'
                    'from deploy.protected.attachment_checks import run as check_attachments\n'
                    'result=run_startup(env)\n'
                    f'result["attachment_extraction"]=check_attachments(env,{str(root)!r})\n'
                    'result["all_checks_passed"] &= result["attachment_extraction"]["all_checks_passed"]\n'
                    f'open({str(root/"signed-startup-checks.json")!r},"x").write(json.dumps(result,indent=2)+"\\n")\n')
                with (root/'signed-startup-checks.log').open('x') as output:
                    restart=subprocess.run([sys.executable,'-B','-m','deploy.protected.internal_entry',
                        '--build',str(build),'--staging',str(root),'--policy',str(build/'authority/runtime-policy.json')],
                        input=code,text=True,cwd=repository,stdout=output,stderr=subprocess.STDOUT,timeout=180,
                        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
                receipt['signed_restart_exit_code']=restart.returncode
                if (root/'signed-startup-checks.json').is_file():
                    receipt['signed_restart']=json.loads((root/'signed-startup-checks.json').read_text())
    except Exception as error:
        receipt['failure_type']=type(error).__name__
    finally:
        # Never stop another cluster or target an existing unmarked directory.
        if (root/'staging.json').is_file():
            try:
                staging.settings(root)
                stopped=subprocess.run([str(args.postgres/'bin/pg_ctl'),'-D',str(root/'pgdata'),
                    '-w','-m','fast','stop'],capture_output=True,timeout=40)
                receipt['test_database_stopped']=stopped.returncode==0
            except Exception as error:
                receipt['cleanup_failure_type']=type(error).__name__
        if root.exists():
            (root/'rehearsal-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        print(json.dumps(receipt,indent=2),flush=True)
    return 0 if (receipt.get('full_erp_initialized') and receipt.get('test_database_stopped')
        and receipt.get('orm_check_exit_code')==0 and receipt.get('signed_restart_exit_code')==0
        and receipt.get('orm_checks',{}).get('all_checks_passed')
        and receipt.get('signed_restart',{}).get('all_checks_passed')) else 1


if __name__=='__main__':
    raise SystemExit(main())
