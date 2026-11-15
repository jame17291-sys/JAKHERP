import importlib.util
import hashlib
import re
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
# Superseded transports keep their accepted bytes (tests/fixtures/r29), e.g. release.py before
# the PDF service gained --init on 15 November 2026.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from historical_transport import source_bytes  # noqa: E402
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('record_review',ROOT/'deploy/release/inspect_public_r19_records.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)


class RecordReview(unittest.TestCase):
    def test_changed_fields_and_added_removed_counts_without_ids_or_hashes(self):
        result=M.summarize({'private-id-1':{'write_date':'before','amount_total':'same'},'removed':{}},
                           {'private-id-1':{'write_date':'after','amount_total':'different'},'added':{}})
        self.assertEqual(result,{'added_rows':1,'removed_rows':1,'changed_existing_rows':1,'changed_columns':{'amount_total':1,'write_date':1}})
        self.assertNotIn('private-id',str(result));self.assertNotIn('before',str(result))

    def test_running_or_wrong_label_database_cannot_be_started_for_review(self):
        info={'Image':M.R.PG_IMAGE,'State':{'Running':False},'Config':{'Labels':{'jakh.public-r19-recovery':'a'*12}},
              'Mounts':[{'Source':'/private/tmp/review-pg','Destination':'/var/lib/postgresql/data'}]}
        M.require_sandbox(info,'a'*12,Path('/private/tmp/review-pg'))
        info['State']['Running']=True
        with self.assertRaises(RuntimeError):M.require_sandbox(info,'a'*12,Path('/private/tmp/review-pg'))
        info['State']['Running']=False
        with self.assertRaises(RuntimeError):M.require_sandbox(info,'b'*12,Path('/private/tmp/review-pg'))

    def test_identifier_rejection_before_any_query(self):
        with patch.object(M.R,'sql') as query:
            with self.assertRaises(RuntimeError):M.field_hashes('copy','role','res_users',['unsafe;delete'])
            query.assert_not_called()

    def test_transport_verifies_all_four_actual_source_files(self):
        transport=(ROOT/'deploy/release/run_public_r19_record_review.sh').read_text()
        pins=re.findall(r'"([a-f0-9]{64})" "\$JAKH_REVIEW_TOOLS/([^"\n]+)"',transport)
        self.assertEqual(len(pins),4)
        for expected,path in pins:self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(),expected,path)
