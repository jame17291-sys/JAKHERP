import importlib.util
import io
import hashlib
import re
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
# Superseded transports keep their accepted bytes (tests/fixtures/r29), e.g. release.py before
# the PDF service gained --init on 15 November 2026.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from historical_transport import source_bytes  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('public_recovery',ROOT/'deploy/release/rehearse_public_r19_recovery.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)


class PublicRecovery(unittest.TestCase):
    def test_unsafe_archive_links_and_traversal_are_rejected(self):
        for kind in ('link','parent','absolute'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                archive=Path(directory)/'copy.tar'
                with tarfile.open(archive,'w') as stream:
                    item=tarfile.TarInfo({'link':'link','parent':'../outside','absolute':'/outside'}[kind])
                    if kind=='link': item.type=tarfile.SYMTYPE;item.linkname='outside'
                    stream.addfile(item)
                with self.assertRaises(RuntimeError):M.safe_archive(archive)

    def test_regular_cold_archive_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            archive=Path(directory)/'copy.tar'
            with tarfile.open(archive,'w') as stream:
                item=tarfile.TarInfo('./PG_VERSION');item.size=2;stream.addfile(item,io.BytesIO(b'16'))
            M.safe_archive(archive)

    def test_overlap_guard_checks_supernets_and_host_routes(self):
        for network in ('10.82.0.0/16','10.82.19.0/28','10.82.19.3/32'):
            with self.subTest(network=network),self.assertRaises(RuntimeError):M.require_free_subnet([], [network])
        M.require_free_subnet(['10.81.19.0/28'],['default','10.74.0.0/24'])

    def test_bad_fingerprint_identifiers_never_reach_database(self):
        with patch.object(M,'sql') as sql:
            for columns in ({'not_allowed':['id']},{'res_users':['id;delete']}):
                with self.assertRaises(RuntimeError):M.fingerprints('db','role',columns)
            sql.assert_not_called()

    def test_command_failure_logs_privately_and_does_not_print_output(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(M,'WORK',Path(directory)):
            with self.assertRaisesRegex(RuntimeError,'private diagnostic'):
                M.run(sys.executable,'-c',"import sys; print('synthetic private record'); sys.exit(1)")
            logs=list(Path(directory).glob('*.private.log'))
            self.assertEqual(len(logs),1)
            self.assertEqual(logs[0].stat().st_mode & 0o777,0o600)
            self.assertIn('synthetic private record',logs[0].read_text())

    def test_docker_null_ipam_arrays_are_normalized_without_losing_real_subnets(self):
        values=[{'Name':'host','IPAM':{'Config':None}}, {'Name':'none','IPAM':None},
                {'Name':'working','IPAM':{'Config':[{'Subnet':'10.64.0.64/28'}]}}]
        self.assertEqual(M.docker_subnets(values),['10.64.0.64/28'])

    def test_invalid_network_metadata_is_refused_before_any_service_stop(self):
        for values in (None,[{'IPAM':{'Config':'unexpected'}}],[{'IPAM':{'Config':[None]}}]):
            with self.subTest(values=values),self.assertRaises(RuntimeError):M.docker_subnets(values)

    def test_failure_report_locates_source_without_exception_values_or_locals(self):
        try: raise TypeError('never-print-this-private-value')
        except TypeError as error: report=M.failure_report(error)
        self.assertEqual(report['error_type'],'TypeError')
        self.assertTrue(report['frames'])
        self.assertNotIn('never-print-this-private-value',json.dumps(report))
        self.assertTrue(all(set(frame)=={'file','line','function'} for frame in report['frames']))

    def test_transport_pins_the_actual_recovery_and_shared_source_bytes(self):
        transport=(ROOT/'deploy/release/run_public_r19_recovery.sh').read_text()
        pins=re.findall(r'"([a-f0-9]{64})" "\$JAKH_RECOVERY_TOOLS/([^"\n]+)"',transport)
        self.assertEqual({path for _,path in pins},{'deploy/release/rehearse_public_r19_recovery.py','deploy/release/release.py','deploy/release/demo_r19_rehearsal.py'})
        for expected,path in pins:
            self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(),expected,path)

    def test_wrong_host_stops_before_docker_or_service_changes(self):
        with patch.object(sys,'argv',['recovery']),patch.object(M.os,'getuid',return_value=0),patch.object(M.socket,'gethostname',return_value='other'),patch.object(M,'run') as command:
            with self.assertRaises(RuntimeError):M.main()
            command.assert_not_called()
