"""Read bounded Google logs in Cloud Shell and check the result on the author laptop.

Keep the author bundle key on the author laptop. Run the collector from an
account with direct read access to both projects, and transfer its receipt
through the author's own session. A receipt from the VM operator is untrusted.
"""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import re
import subprocess

from . import host_evidence as evidence

PROOF_FIELDS = {'instance_id', 'run_nonce', 'bundle_sha256', 'hmac_sha256'}


def read_gcloud(project, query):
    response = subprocess.run(['gcloud', 'logging', 'read', query,
        f'--project={project}', '--order=desc', '--limit=200', '--format=json', '--quiet'],
        capture_output=True, check=False, timeout=45)
    if response.returncode:
        raise RuntimeError('scoped_cloud_logging_read_failed')
    rows = json.loads(response.stdout)
    if not isinstance(rows, list):
        raise ValueError('scoped_cloud_logging_response_invalid')
    return rows


def collect(run, *, read=read_gcloud):
    window = (f'timestamp>="{evidence.instant(run.started_utc).isoformat()}" '
              f'AND timestamp<="{evidence.instant(run.deadline_utc).isoformat()}"')
    workload = read(evidence.PROJECT, window + ' AND resource.type="gce_instance"'
        f' AND resource.labels.instance_id="{run.instance_id}"'
        f' AND logName="projects/{evidence.PROJECT}/logs/confidential-space-launcher"')
    audit = read(evidence.AUTHOR, window + f' AND protoPayload.resourceName="{run.key_version}"'
        f' AND logName="projects/{evidence.AUTHOR}/logs/cloudaudit.googleapis.com%2Fdata_access"')
    # Do not export arbitrary workload log text or opaque audit context. The
    # workload project can write these logs. Only fixed-format proof data leaves.
    proofs = []
    for row in workload:
        for result in evidence.workload_results(row, run):
            proof = result.get('result_proof')
            if (isinstance(proof, dict) and set(proof) == PROOF_FIELDS
                    and proof['instance_id'] == run.instance_id and proof['run_nonce'] == run.run_nonce
                    and proof['bundle_sha256'] == run.bundle_sha256
                    and isinstance(proof['hmac_sha256'], str)
                    and re.fullmatch(r'[0-9a-f]{64}', proof['hmac_sha256'])
                    and proof not in proofs):
                proofs.append(proof)
    return {'scope': asdict(run), 'result_proofs': proofs,
            'independent_author_decryption_seen': any(evidence.author_decryption(row, run) for row in audit)}


def unapproved_upgrade_denial(run, *, read=read_gcloud):
    window = (f'timestamp>="{evidence.instant(run.started_utc).isoformat()}" '
              f'AND timestamp<="{evidence.instant(run.deadline_utc).isoformat()}"')
    workload = read(evidence.PROJECT, window + ' AND resource.type="gce_instance"'
        f' AND resource.labels.instance_id="{run.instance_id}"'
        f' AND logName="projects/{evidence.PROJECT}/logs/confidential-space-launcher"')
    denied = any(value.get('event') == 'protected_erp_upgrade_refused'
        and value.get('stage') in ('federation_refused', 'key_decryption_refused')
        for row in workload for value in evidence.workload_payloads(row,run))
    audit = read(evidence.AUTHOR, window + f' AND protoPayload.resourceName="{run.key_version}"'
        f' AND logName="projects/{evidence.AUTHOR}/logs/cloudaudit.googleapis.com%2Fdata_access"')
    return {'unapproved_instance_id':run.instance_id,'federation_or_kms_denial_observed':denied,
            'unapproved_instance_decryption_observed':any(evidence.author_decryption(row,run) for row in audit)}


def verify(run, receipt, key):
    """Check HMAC using independently known run scope and a locally held key."""
    saved_scope = receipt.get('scope')
    if (not isinstance(saved_scope, dict) or {'kind':'component', **saved_scope} != asdict(run)
            or len(key) != 32):
        raise ValueError('receipt_scope_or_local_key_invalid')
    fields = evidence.host_proof.fields(instance_id=run.instance_id, run_nonce=run.run_nonce,
        bundle_sha256=run.bundle_sha256, source_commit=run.source_commit,
        result_sha256=run.result_sha256, encrypted_python_files=run.encrypted_python_files)
    proofs = receipt['result_proofs']
    matched = any(isinstance(proof, dict) and set(proof) == PROOF_FIELDS
        and all(proof[name] == fields[name] for name in ('instance_id', 'run_nonce', 'bundle_sha256'))
        and evidence.host_proof.verify(key, fields, proof['hmac_sha256']) for proof in proofs)
    return {'authenticated_component_result_seen': matched,
            'independent_author_decryption_seen': receipt['independent_author_decryption_seen'] is True,
            'hardware_policy_verification_required': True,
            'host_owner_extraction_resistance_accepted': False,
            'full_erp_runtime_accepted': False,
            'customer_distribution_approved': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scope', type=Path, help='Owner-saved JSON Run scope')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--collect', action='store_true')
    mode.add_argument('--verify-receipt', type=Path)
    parser.add_argument('--author-key-file', type=Path)
    args = parser.parse_args()
    if bool(args.author_key_file) != bool(args.verify_receipt):
        parser.error('author key is required only for local verification')
    try:
        run = evidence.Run(**json.loads(args.scope.read_text()))
        result = collect(run) if args.collect else verify(run,
            json.loads(args.verify_receipt.read_text()), args.author_key_file.read_bytes())
    except (OSError, ValueError, KeyError, AttributeError, TypeError, RuntimeError, subprocess.TimeoutExpired):
        parser.exit(1, 'STOP: evidence collection or verification failed.\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
