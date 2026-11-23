"""Obtain an encrypted ERP release key through the recorder's author project."""
import base64
import json
import re

from .host_component_workload import KMS_PREFIX, STS, TOKEN, Refused, read, request
from .host_key_wrap import PURPOSE, authority_for, recover_response


def open_release_key(bundle, envelope, ring, *, instance_name, token_path=TOKEN):
    version, provider = authority_for(ring)
    if (set(envelope) != {'schema', 'purpose', 'key_version', 'provider', 'ciphertext'}
            or envelope['schema'] != 1 or envelope['purpose'] != PURPOSE
            or envelope['key_version'] != version or envelope['provider'] != provider
            or len(base64.b64decode(envelope['ciphertext'], validate=True)) != 384):
        raise Refused('erp_release_envelope_refused')

    try:
        token = read(token_path, 32768).decode().strip()
    except OSError:
        raise Refused('launcher_token_unavailable') from None
    if token.count('.') != 2:
        raise Refused('launcher_token_refused')
    credential = request(STS, {
        'grant_type': 'urn:ietf:params:oauth:grant-type:token-exchange',
        'audience': provider,
        'scope': 'https://www.googleapis.com/auth/cloud-platform',
        'requested_token_type': 'urn:ietf:params:oauth:token-type:access_token',
        'subject_token_type': 'urn:ietf:params:oauth:token-type:jwt',
        'subject_token': token,
    }, form=True)
    access = credential.get('access_token')
    if (credential.get('token_type') != 'Bearer' or not isinstance(access, str)
            or not re.fullmatch(r'[!-~]{1,16384}', access)):
        raise Refused('federated_token_refused')
    response = request(KMS_PREFIX + version + ':asymmetricDecrypt',
                       {'ciphertext': envelope['ciphertext']}, token=access)
    # STS and the independent key IAM have already checked the same attestation.
    # The local decode binds the result to their instance without granting access.
    encoded = token.split('.')[1]
    claims = json.loads(base64.urlsafe_b64decode(encoded + '=' * (-len(encoded) % 4)))
    gce = claims['submods']['gce']
    instance_id = str(gce['instance_id'])
    if (str(gce['project_number']) != '973623904233' or gce['instance_name'] != instance_name
            or not re.fullmatch(r'[1-9][0-9]{0,24}', instance_id)):
        raise Refused('erp_release_instance_mismatch')
    return recover_response(response, bundle), instance_id
