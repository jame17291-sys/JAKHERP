import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest
import tempfile
from unittest.mock import patch
# Superseded transports keep their accepted bytes (tests/fixtures/r29), e.g. release.py before
# the PDF service gained --init on 15 November 2026.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from historical_transport import source_bytes  # noqa: E402
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('candidate_check',ROOT/'deploy/release/verify_public_r19_candidate.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)


class CandidateReview(unittest.TestCase):
    def report(self):
        return {'token':M.TOKEN,'comparison_original_matches_checkpoint':True,'changed_tables':copy.deepcopy(M.AUDIT_REVIEW),
                'unchanged_table_count':16,'source_archives_unchanged':True}
    def test_only_exact_checkpoint_audit_stamp_review_is_accepted(self):
        M.require_review(self.report(),M.TOKEN)
        for mode in ('amount','additional-row','other-checkpoint','changed-archive','different-count'):
            report=self.report()
            if mode=='amount':report['changed_tables']['account_move']['changed_columns']['amount_total']=1
            if mode=='additional-row':report['changed_tables']['res_users']['added_rows']=1
            if mode=='other-checkpoint':report['token']='0'*12
            if mode=='changed-archive':report['source_archives_unchanged']=False
            if mode=='different-count':report['changed_tables']['account_move']['changed_columns']['write_uid']=429
            with self.subTest(mode=mode),self.assertRaises(RuntimeError):M.require_review(report,M.TOKEN)
    def test_missing_or_duplicate_native_receipt_blocks(self):
        for value in (b'no marker',b'CHECK:{}\nCHECK:{}\n'):
            with self.assertRaises(RuntimeError):M.marker_json(value,'CHECK:')
        self.assertEqual(M.marker_json(b'ordinary log\nCHECK:{"forms":5}\n','CHECK:'),{'forms':5})
    def test_transport_pins_every_actual_input_including_guard_and_seccomp(self):
        text=(ROOT/'deploy/release/run_public_r19_candidate_check.sh').read_text()
        # Use an ordinary regex for literal shell-dollar paths.
        pins=re.findall(r'"([a-f0-9]{64})" "\$JAKH_REVIEW_TOOLS/([^"\n]+)"',text)
        self.assertEqual(len(pins),7)
        for expected,path in pins:self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(),expected,path)
    def test_native_scripts_compile_and_report_generation_rolls_back(self):
        compile(M.NATIVE_CHECK,'native','exec');compile(M.PDF_CHECK,'pdf','exec')
        self.assertIn('SET TRANSACTION READ ONLY',M.NATIVE_CHECK)
        self.assertIn('env.cr.rollback()',M.PDF_CHECK)
        self.assertNotIn('commit()',M.PDF_CHECK)

    def test_material_native_regression_and_invalid_samples_block_acceptance(self):
        self.assertTrue(M.performance_guard([50,60,55],[70,80,75])['passed'])
        for values in ([900,1000,1100],[float('nan'),20,30],[1,2]):
            with self.subTest(values=values),self.assertRaises(RuntimeError):M.performance_guard([50,60,55],values)

    def test_private_extracted_source_is_copied_for_the_application_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'source.py';source.write_bytes(b'print("guard")\n');source.chmod(0o600)
            target=Path(directory)/'runtime.py'
            with patch.object(M.os,'chown') as chown:
                self.assertEqual(M.private_launcher_copy(source,target),target)
                chown.assert_called_once_with(target,101,101)
            self.assertEqual(target.read_bytes(),source.read_bytes())
            self.assertEqual(target.stat().st_mode & 0o777,0o400)
            self.assertEqual(source.stat().st_mode & 0o777,0o600)
            with self.assertRaises(FileExistsError):M.private_launcher_copy(source,target)

    def test_guard_diagnostic_never_forwards_arbitrary_log_or_record_values(self):
        self.assertEqual(M.guard_failure_reason('PROMOTION_START_REFUSED Original enrollment marker differs'), 'Original enrollment marker differs')
        self.assertIsNone(M.guard_failure_reason('PROMOTION_START_REFUSED synthetic private record value'))
        self.assertEqual(M.guard_failure_reason("python: cannot open /run/control/promoted_launcher.py: Permission denied"),
                         'Private launcher file is not readable by the ERP identity')
