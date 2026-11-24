"""Publish exact OCI blobs via verified HTTPS to this private test registry only.

Normal Docker Registry API; never disables TLS verification or changes Docker's
network configuration. OAuth and registry bearer tokens are never logged. This
contains no ERP business source or author source-decryption/signing key.
"""
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import urllib.error
import urllib.parse
import urllib.request

HOST='us-central1-docker.pkg.dev'
REPOSITORY='jakh-protection-test-261119/jakh-hardware-261124/erp'
PREFIX='https://'+HOST+'/v2/'+REPOSITORY+'/'
UPLOAD_PREFIX='https://'+HOST+'/artifacts-uploads/namespaces/'+REPOSITORY.split('/')[0]+'/repositories/'+REPOSITORY.split('/')[1]+'/uploads/'
MANIFEST_TYPE='application/vnd.oci.image.manifest.v1+json'


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def digest(raw):return 'sha256:'+hashlib.sha256(raw).hexdigest()


def approved_url(url,*,token=False):
    parts=urllib.parse.urlsplit(url)
    if (parts.scheme!='https' or parts.netloc!=HOST or parts.fragment
        or any(p in ('.','..') for p in urllib.parse.unquote(parts.path).split('/'))
        or not (parts.path=='/v2/token' if token else url.startswith((PREFIX,UPLOAD_PREFIX)))):
        # Never include query strings, userinfo or a complete upload-session path
        # in diagnostics. This identifies only an unexpected endpoint family.
        raise ValueError('unapproved_registry_endpoint:'+json.dumps({'host':parts.hostname,
            'scheme':parts.scheme,'path_family':'/'.join(parts.path.split('/')[:4]),'auth_endpoint':token}))
    return url


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('registry_redirect_refused')


class Registry:
    def __init__(self,gcloud=('gcloud',)):
        self.gcloud=list(gcloud);self.bearer=None
        self.opener=urllib.request.build_opener(NoRedirect())
        token=subprocess.run(self.gcloud+['auth','print-access-token','--project=jakh-protection-test-261119'],capture_output=True,text=True,check=True,timeout=40).stdout.strip()
        if not token or any(c.isspace() for c in token):raise ValueError('invalid_registry_credential_response')
        self.basic='Basic '+base64.b64encode(('oauth2accesstoken:'+token).encode()).decode()

    def authorize(self,challenge):
        if not challenge.startswith('Bearer '):raise ValueError('unexpected_registry_auth_challenge')
        values=dict(re.findall(r'(\w+)="([^"]*)"',challenge))
        realm=approved_url(values.get('realm',''),token=True)
        if values.get('service')!=HOST:raise ValueError('unexpected_registry_auth_service')
        url=realm+'?'+urllib.parse.urlencode({'service':HOST,'scope':'repository:'+REPOSITORY+':pull,push'})
        req=urllib.request.Request(url,headers={'Authorization':self.basic})
        with self.opener.open(req,timeout=30) as response:value=json.load(response)
        self.bearer=value.get('token') or value.get('access_token')
        if not isinstance(self.bearer,str) or not self.bearer:raise ValueError('registry_token_missing')

    def request(self,method,url,body=None,size=None,content_type=None):
        approved_url(url)
        position=body.tell() if hasattr(body,'tell') else None
        for attempt in range(2):
            if position is not None:body.seek(position)
            headers={'Authorization':('Bearer '+self.bearer) if self.bearer else self.basic,
                     'Accept':MANIFEST_TYPE+', application/vnd.docker.distribution.manifest.v2+json'}
            if size is not None:headers['Content-Length']=str(size)
            if content_type:headers['Content-Type']=content_type
            req=urllib.request.Request(url,data=body,headers=headers,method=method)
            try:
                with self.opener.open(req,timeout=240) as response:
                    return response.status,dict(response.headers),response.read(2*1024*1024)
            except urllib.error.HTTPError as error:
                if error.code==401 and attempt==0:
                    self.authorize(error.headers.get('WWW-Authenticate',''));continue
                if error.code==404 and method=='HEAD':return 404,{},b''
                raise RuntimeError('registry_http_'+method+'_'+str(error.code)) from None
        raise RuntimeError('registry_authentication_failed')

    def blob(self,sha,stream,size):
        if not re.fullmatch('sha256:[0-9a-f]{64}',sha):raise ValueError('invalid_registry_blob_digest')
        status,_,_=self.request('HEAD',PREFIX+'blobs/'+sha)
        if status==200:return False
        status,headers,_=self.request('POST',PREFIX+'blobs/uploads/',b'',0)
        if status!=202:raise RuntimeError('registry_upload_not_started')
        location=headers.get('Location') or headers.get('location')
        location=approved_url(urllib.parse.urljoin(PREFIX,location or ''))
        separator='&' if urllib.parse.urlsplit(location).query else '?'
        status,headers,_=self.request('PUT',location+separator+urllib.parse.urlencode({'digest':sha}),stream,size,'application/octet-stream')
        if status!=201:raise RuntimeError('registry_blob_not_accepted')
        actual=headers.get('Docker-Content-Digest') or headers.get('docker-content-digest')
        if actual and actual!=sha:raise RuntimeError('registry_blob_digest_mismatch')
        return True

    def manifest(self,tag,raw,media=MANIFEST_TYPE):
        if tag not in ('current','changed'):raise ValueError('unapproved_registry_tag')
        status,_,_=self.request('PUT',PREFIX+'manifests/'+tag,raw,len(raw),media)
        if status!=201:raise RuntimeError('registry_manifest_not_accepted')
        status,_,readback=self.request('GET',PREFIX+'manifests/'+tag)
        if status!=200 or readback!=raw:raise RuntimeError('registry_manifest_readback_mismatch')
        return digest(raw)


def publish(root,archive):
    root=Path(root);client=Registry();inspect=json.loads((root/'image-inspect.json').read_text())
    with tarfile.open(archive,'r:gz') as exported:
        entries={m.name:m for m in exported.getmembers() if m.isfile()}
        def read(name):
            member=entries[name]
            if member.size>2*1024*1024:raise ValueError('registry_metadata_too_large')
            return exported.extractfile(member).read()
        index=json.loads(read('index.json'));selected=index['manifests'][0]['digest']
        raw=read('blobs/sha256/'+selected.split(':')[1]);manifest=json.loads(raw)
        if 'manifests' in manifest:
            choices=[m for m in manifest['manifests'] if m.get('platform',{}).get('architecture')=='amd64' and m.get('platform',{}).get('os')=='linux']
            if len(choices)!=1:raise ValueError('single_linux_amd64_manifest_required')
            selected=choices[0]['digest'];raw=read('blobs/sha256/'+selected.split(':')[1]);manifest=json.loads(raw)
        if digest(raw)!=selected:raise ValueError('export_manifest_digest_mismatch')
        blobs=[manifest['config']]+manifest['layers'];uploaded=0
        for number,blob in enumerate(blobs):
            sha=blob['digest'];member=entries['blobs/sha256/'+sha.split(':')[1]]
            with exported.extractfile(member) as stream:
                if hashlib.file_digest(stream,'sha256').hexdigest()!=sha.split(':')[1]:raise ValueError('export_blob_content_mismatch')
            with exported.extractfile(member) as stream:uploaded+=client.blob(sha,stream,member.size)
            print(json.dumps({'registry_blob_verified':number+1,'total':len(blobs),'uploaded':uploaded}),flush=True)
        accepted=client.manifest('current',raw,manifest.get('mediaType',MANIFEST_TYPE))
        if accepted!=selected:raise ValueError('selected_registry_digest_changed')
        (root/'registry-manifest.json').write_bytes(raw)
        image={'reference':HOST+'/'+REPOSITORY+'@'+selected,'digest':selected,'id':manifest['config']['digest'],
               'docker_inspect_id':inspect['Id'],'config':inspect['Config'],'registry_https_readback_verified':True}
        (root/'image.json').write_text(json.dumps(image,indent=2)+'\n')
        config=json.loads(read('blobs/sha256/'+manifest['config']['digest'].split(':')[1]))
        config['config'].setdefault('Labels',{})['jakh.internal.attack']='changed-image'
        changed_config=canonical(config);changed_sha=digest(changed_config)
        client.blob(changed_sha,io.BytesIO(changed_config),len(changed_config))
        changed=json.loads(raw);changed['config']=dict(changed['config'],digest=changed_sha,size=len(changed_config))
        changed_raw=canonical(changed);altered=client.manifest('changed',changed_raw,changed.get('mediaType',MANIFEST_TYPE))
        if altered==selected:raise ValueError('altered_image_must_differ')
        (root/'changed-image.json').write_text(json.dumps({'reference':HOST+'/'+REPOSITORY+'@'+altered,'digest':altered},indent=2)+'\n')
        expected={}
        context=root/'context'
        for path in context.rglob('*'):
            relative=path.relative_to(context)
            if path.is_file() and (relative.parts[0] in ('release','jakh_eval') or str(relative) in {
                    'launcher.py','spec.json','wrapped-key.json','expected-manifest.json','release-public-key.bin','runtime-policy.json','build-receipt.json'}):
                if path.is_symlink():raise ValueError('context_symlink_refused')
                expected['opt/jakh-eval/'+str(relative)]=hashlib.sha256(path.read_bytes()).hexdigest()
        (root/'expected-image-files.json').write_text(json.dumps(expected,sort_keys=True))
        print(json.dumps({'published_exact_encrypted_image':selected,'altered_image':altered,'VM_started':False}),flush=True)


if __name__=='__main__':
    try:publish(Path.home()/'jakh-hardware-261124b','/tmp/jakh-hw242-image.tar.gz')
    except Exception as error:
        print('STOP:'+str(error) if isinstance(error,(RuntimeError,ValueError)) else 'STOP:'+type(error).__name__,flush=True)
        raise SystemExit(1) from None
