from pathlib import Path
import json,configparser,hashlib
import requests,psycopg2
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');root=ERP/'work/documentation-acceptance';cfg=json.loads((root/'staging.json').read_text());assert cfg['marker']=='jakh-isolated-native-staging-v1'
c=cfg['customers']['b'];p=configparser.ConfigParser(interpolation=None);p.read(c['config']);o=p['options']
with psycopg2.connect(host=o['db_host'],port=o['db_port'],user=o['db_user'],password=o['db_password'],dbname=c['database']) as con,con.cursor() as cr:
 counts={}
 for table in ['account_move','jakh_wip_policy','jakh_payment_certificate','jakh_project_contract','purchase_order','sale_order','jakh_estimate']:
  cr.execute('SELECT count(*) FROM '+table);counts[table]=cr.fetchone()[0];assert counts[table]==0
 cr.execute("SELECT has_database_privilege(current_user,%s,'CONNECT')",[cfg['customers']['a']['database']]);assert cr.fetchone()==(False,)
 cr.execute("SELECT login FROM res_users WHERE id=2");assert cr.fetchone()==(c['ownerLogin'],)
base='http://127.0.0.1:'+str(c['httpPort'])
def auth(db,login,password):
 s=requests.Session();r=s.post(base+'/web/session/authenticate',json={'jsonrpc':'2.0','method':'call','id':1,'params':{'db':db,'login':login,'password':password}},timeout=40).json();return s,r.get('result',{}).get('uid')
s,uid=auth(c['database'],c['ownerLogin'],Path(c['ownerPasswordFile']).read_text().strip());assert uid==2
assert not auth(c['database'],'admin','admin')[1]
assert not auth(cfg['customers']['a']['database'],c['ownerLogin'],Path(c['ownerPasswordFile']).read_text().strip())[1]
result=s.get(base+'/jakh/home',timeout=30);assert result.status_code==200
proof={'scope':'isolated freshly enrolled native customer B','fresh_transaction_counts':counts,'owner_http_login_passed':True,'default_admin_rejected':True,'cross_database_http_routing_rejected':True,'database_role_cannot_connect_other_customer':True,'erp_home_http':200,'runtime_manifest_sha256':hashlib.sha256((Path(cfg['activeRuntime'])/'runtime-manifest.json').read_bytes()).hexdigest()}
(ERP/'work/fresh-customer-owner-proof.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof,indent=2))
