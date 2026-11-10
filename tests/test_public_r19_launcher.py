import configparser
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('r19_guard',ROOT/'deploy/release/public_r19_launcher.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)


def facts():
    names=sorted([*M.VERSIONS,'base','web']+['native_'+str(i) for i in range(145)])
    return {'schema':1,'release':M.RELEASE,'candidate_image_id':M.IMAGE,'runtime_manifest_sha256':'a'*64,
            'config_sha256':'b'*64,'launcher_sha256':'c'*64,'marker_sha256':'d'*64,'database':'jakh_prod',
            'db_role':'retained_role','db_ip':'10.64.0.66','owner_uid':2,'owner_login':'admin','company_id':1,
            'company_name':'Fictional Contracting','currency':'AED','module_versions':M.VERSIONS.copy(),'required_modules':names}


class Cursor:
    def __init__(self, data, superuser=False, preview=False):
        self.calls=[]
        self.one=iter([(data['db_ip'],5432,data['database'],data['db_role'],superuser,False,False,False,data['db_role']),
                       (1,data['company_name'],'AED'),(True,'admin',2,False,[1,2],2),(0,),(int(preview),)])
        self.many=iter([[('jakh_core.group_platform_owner',),('jakh_core.group_manager',),('base.group_system',)],
                        [(n,M.VERSIONS.get(n,'20.0.1.0')) for n in data['required_modules']]])
    def execute(self, query, params=None):self.calls.append((query,params))
    def fetchone(self):return next(self.one)
    def fetchall(self):return next(self.many)


class PublicGuard(unittest.TestCase):
    def test_legal_entity_one_and_retained_multicompany_owner_are_valid(self):
        data=M.validate_facts(facts());cursor=Cursor(data)
        M.database_guard(cursor,data)
        for query,_params in cursor.calls:
            self.assertNotIn('UPDATE ',query);self.assertNotIn('INSERT ',query);self.assertNotIn('GRANT ',query)

    def test_superuser_role_and_preview_account_are_refused(self):
        data=facts()
        for options in ({'superuser':True},{'preview':True}):
            with self.subTest(options=options),self.assertRaises(M.Hold):M.database_guard(Cursor(data,**options),data)

    def test_mixed_release_incomplete_inventory_and_wrong_database_refused(self):
        for key,value in [('release','old'),('candidate_image_id','sha256:'+'0'*64),('required_modules',['base']),('database','another_customer'),('owner_uid',1)]:
            data=facts();data[key]=value
            with self.subTest(key=key),self.assertRaises(M.Hold):M.validate_facts(data)
        data=facts();data['module_versions']['jakh_operations']='20.0.6.19.0'
        with self.assertRaises(M.Hold):M.validate_facts(data)

    def test_configuration_cannot_select_other_database_or_admit_database_listing(self):
        data=facts()
        text='[options]\ndb_host=db\ndb_port=5432\ndb_name=jakh_prod\ndb_user=retained_role\ndbfilter=^jakh_prod$\ndata_dir=/var/lib/jakh-odoo\nlist_db=False\nworkers=0\naddons_path='+','.join(M.ADDONS)+'\ndb_password='+'x'*40+'\nadmin_passwd='+'y'*40+'\n'
        M.parse_config(text.encode(),data)
        for bad in (text.replace('list_db=False','list_db=True'),text.replace('db_name=jakh_prod','db_name=other')):
            with self.assertRaises(M.Hold):M.parse_config(bad.encode(),data)

    def test_check_guard_refuses_privileged_uid_before_reading_private_files(self):
        with patch.object(M.os,'getuid',return_value=0),patch.object(M,'plain') as read:
            with self.assertRaises(M.Hold):M.guard(facts(),'config')
            read.assert_not_called()
