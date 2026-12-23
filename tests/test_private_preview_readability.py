"""Private-copy update must reject live mounts and unsafe recovery archives."""
from pinned_server import checked_hostname
import copy
import importlib.util
import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'deploy/release'))
spec=importlib.util.spec_from_file_location('private_readability',ROOT/'deploy/release/update_private_preview_readability.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)

class TestPrivatePreviewReadability(unittest.TestCase):
    def objects(self):
        work=Path('/private/copy')
        app={'Name':'/'+M.guard.APP,'Image':M.guard.IMAGE,'Config':{'User':'101:101','Labels':{'jakh.restore-check':M.guard.PREVIEW_ID}},'State':{'Running':True},
             'Mounts':[{'Type':'bind','Source':str(work/source),'Destination':dest} for source,dest in [('data','/var/lib/jakh-odoo'),('socket','/run/postgresql'),('control','/rehearsal')]],
             'HostConfig':{'PortBindings':{}},'NetworkSettings':{'Networks':{M.NETWORK:{'IPAddress':'10.81.19.2'}}}}
        db={'Name':'/'+M.DB,'Config':{'Labels':{'jakh.restore-check':M.guard.PREVIEW_ID}},'HostConfig':{'NetworkMode':'none'},'State':{'Running':True},
            'Mounts':[{'Type':'bind','Destination':dest,'Source':str(work/source)} for source,dest in [('pg','/var/lib/postgresql/data'),('socket','/var/run/postgresql')]]}
        return work,app,db,{'Name':M.NETWORK,'Internal':True}

    def test_accepts_only_recorded_private_copy(self):
        work,app,db,net=self.objects()
        self.assertEqual(M.validate_targets(app,db,net,work),'10.81.19.2')
        changes=[('app_mount',None),('db_mount',None),('public_port',None),('external_net',None),('wrong_label',None)]
        for change,_ in changes:
            with self.subTest(change=change):
                a,d,n=copy.deepcopy(app),copy.deepcopy(db),copy.deepcopy(net)
                if change=='app_mount':a['Mounts'][0]['Source']='/live/data'
                if change=='db_mount':d['Mounts'][0]['Source']='/live/pg'
                if change=='public_port':a['HostConfig']['PortBindings']={'8069/tcp':[{'HostPort':'8069'}]}
                if change=='external_net':n['Internal']=False
                if change=='wrong_label':d['Config']['Labels']['jakh.restore-check']='different'
                with self.assertRaises(RuntimeError):M.validate_targets(a,d,n,work)

    def archive(self,path,extra=None):
        with tarfile.open(path,'w') as out:
            for name in ('pg','data','control'):
                info=tarfile.TarInfo(name);info.type=tarfile.DIRTYPE;out.addfile(info)
            if extra:out.addfile(extra)

    def test_checkpoint_rejects_links_traversal_and_missing_roots(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'before.tar';self.archive(path);M.check_archive(path)
            for name,kind in [('../outside',tarfile.REGTYPE),('/outside',tarfile.REGTYPE),('pg/link',tarfile.SYMTYPE),('pg/hard',tarfile.LNKTYPE)]:
                info=tarfile.TarInfo(name);info.type=kind;info.linkname='/outside'
                self.archive(path,info)
                with self.assertRaises(RuntimeError):M.check_archive(path)
            with tarfile.open(path,'w'):pass
            with self.assertRaises(RuntimeError):M.check_archive(path)

    def test_offline_upgrade_has_no_network_and_serving_keeps_private_ip(self):
        offline=M.app_command('image',Path('/private/copy'),M.OP)
        self.assertEqual(offline[offline.index('--network')+1],'none')
        serving=M.app_command('image',Path('/private/copy'),ip='10.81.19.2')
        self.assertEqual(serving[serving.index('--network')+1],M.NETWORK)
        self.assertEqual(serving[serving.index('--ip')+1],'10.81.19.2')
        self.assertNotIn('-p',serving)
        self.assertIn('--read-only',serving)
        compile(M.SAMPLES,'<offline-samples>','exec')


class TestCheckpointRollback(unittest.TestCase):
    def test_upgrade_or_startup_failure_restores_matched_private_files_and_original_app(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        import json
        import subprocess
        for failure in ('upgrade','startup'):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);work=root/'r19-rehearsal-test';work.mkdir()
                for name in ('pg','data','control'):
                    (work/name).mkdir();(work/name/'marker').write_text('before-'+name)
                (work/'socket').mkdir()
                (work/'control/control.json').write_text('{"update":["old"],"install":["old"]}')
                _,app,db,net=TestPrivatePreviewReadability().objects()
                for info in (app,db):
                    for mount in info['Mounts']:mount['Source']=mount['Source'].replace('/private/copy',str(work))
                names={M.guard.APP,M.DB};connected={M.guard.APP};calls=[]
                def fake_inspect(name):
                    if name==M.DB:return db
                    result=copy.deepcopy(app)
                    if name not in connected:result['NetworkSettings']['Networks']={}
                    return result
                def fake_command(*args,**kwargs):
                    calls.append(args)
                    if args[:3]==('docker','network','inspect'):return json.dumps([net])
                    if args[:3]==('docker','ps','-a'):return '\n'.join(sorted(names))
                    if args[:3]==('docker','image','inspect'):return 'sha256:'+'a'*64
                    if args[:2]==('docker','rename'):
                        names.remove(args[2]);names.add(args[3])
                        if args[2] in connected:connected.remove(args[2]);connected.add(args[3])
                    if args[:3]==('docker','network','disconnect'):connected.discard(args[-1])
                    if args[:3]==('docker','network','connect'):connected.add(args[-1])
                    if args[:2]==('docker','rm'):names.discard(args[-1]);connected.discard(args[-1])
                    if args[:2]==('docker','run'):
                        name=args[args.index('--name')+1];names.add(name)
                        if name==M.OP and args[-1]=='upgrade':
                            (work/'data/marker').write_text('modified')
                            if failure=='upgrade':raise RuntimeError('synthetic upgrade failure')
                        if name==M.OP and args[-1]=='samples':return 'READABILITY_JSON:'+json.dumps({'accounting_posted':False})
                        if name==M.guard.APP:connected.add(name)
                    if args[:2]==('tar','--numeric-owner'):
                        archive=Path(args[3])
                        if args[2]=='-cpf':
                            with tarfile.open(archive,'w') as out:
                                for name in ('pg','data','control'):out.add(work/name,arcname=name)
                        else:
                            with tarfile.open(archive) as saved:saved.extractall(work)
                    return ''
                def fake_run(args,**kwargs):
                    if args[:3]==['docker','image','inspect']:return subprocess.CompletedProcess(args,1,'','')
                    failed=failure=='startup' and args[:3]==['docker','exec',M.guard.APP]
                    return subprocess.CompletedProcess(args,1 if failed else 0,b'',b'')
                with patch.object(M.os,'getuid',return_value=0),patch.object(M.socket,'gethostname',return_value=checked_hostname(M)), \
                     patch.object(M.guard,'private_receipt',return_value=(root,work)),patch.object(M,'inspect',side_effect=fake_inspect), \
                     patch.object(M,'command',side_effect=fake_command),patch.object(M.subprocess,'run',side_effect=fake_run), \
                     patch.object(M.shutil,'disk_usage',return_value=SimpleNamespace(free=5*1024**3)),patch.object(M.time,'sleep'),patch('builtins.print'):
                    with self.assertRaisesRegex(RuntimeError,'matched checkpoint restored'):
                        M.main(ROOT,'a'*40)
                for name in ('pg','data','control'):self.assertEqual((work/name/'marker').read_text(),'before-'+name)
                self.assertIn(M.guard.APP,names);self.assertIn(M.guard.APP,connected)
                self.assertNotIn(M.OLD,names);self.assertNotIn(M.OP,names)
                self.assertFalse(any('jakh-maintenance-r14-live' in str(call) or 'jakh-crm-live' in str(call) for call in calls))


class TestReadabilityManifest(unittest.TestCase):
    def test_derived_image_keeps_verified_file_closure_and_patch_provenance(self):
        import hashlib,json
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'runtime';root.mkdir()
            entries=[]
            for name in M.FILES:
                if not name.startswith('addons/'):continue
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'before')
                entries.append({'path':name,'bytes':6,'sha256':hashlib.sha256(b'before').hexdigest()})
            (root/'runtime-manifest.json').write_text(json.dumps({'files':entries}))
            code=M.manifest_script('a'*40).replace("'/opt/jakh/scripts'",repr(str(ROOT/'scripts'))).replace("'/opt/jakh-runtime'",repr(str(root))).replace("'/opt/jakh/readability-parent-runtime-manifest.json'",repr(str(root.parent/'parent.json')))
            with patch.object(sys,'argv',['manifest.py','check']):exec(compile(code,'<manifest-check>','exec'),{})
            (root/entries[0]['path']).write_bytes(b'after')
            with patch.object(sys,'argv',['manifest.py','apply']):exec(compile(code,'<manifest-apply>','exec'),{})
            saved=json.loads((root/'runtime-manifest.json').read_text())
            self.assertEqual(saved['sourceOverlays'][-1]['source_commit'],'a'*40)
            self.assertEqual(saved['files'][0]['sha256'],hashlib.sha256(b'after').hexdigest())
            self.assertTrue((root.parent/'parent.json').is_file())
            (root/'unreviewed.py').write_text('unexpected')
            with patch.object(sys,'argv',['manifest.py','check']),self.assertRaisesRegex(ValueError,'closure mismatch'):
                exec(compile(code,'<manifest-check>','exec'),{})

if __name__=='__main__':unittest.main()
