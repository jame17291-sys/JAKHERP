"""Enable only KMS DATA_READ auditing in the disposable author project.

No VM or access grant. An explicit auditConfigs,etag update mask prevents this
request from changing IAM bindings, including conditional grants. OAuth stays
in memory; Google error bodies are never printed. Audit settings do not expire
with the temporary IAM grants and must be considered during final cleanup.
"""
import copy
from datetime import datetime, timezone
import json
import subprocess
import time
import urllib.error
import urllib.request

PROJECT = "jakh-protection-keys-261119"
SERVICE = "cloudkms.googleapis.com"


def audit_update(policy):
    if not policy.get("etag"):
        raise SystemExit("STOP: policy concurrency marker is missing.")
    audits = copy.deepcopy(policy.get("auditConfigs", []))
    matches = [a for a in audits if a.get("service") == SERVICE]
    if len(matches) > 1:
        raise SystemExit("STOP: duplicate KMS audit settings need review.")
    for item in audits:
        if item.get("service") in (SERVICE, "allServices"):
            for log in item.get("auditLogConfigs", []):
                if log.get("logType") == "DATA_READ" and log.get("exemptedMembers"):
                    raise SystemExit("STOP: existing audit exemptions need review.")
    if not matches:
        audits.append({"service": SERVICE, "auditLogConfigs": []})
        matches = [audits[-1]]
    logs = matches[0].setdefault("auditLogConfigs", [])
    if not any(log.get("logType") == "DATA_READ" for log in logs):
        logs.append({"logType": "DATA_READ"})
    return {"policy": {"etag": policy["etag"], "auditConfigs": audits},
            "updateMask": "auditConfigs,etag"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise SystemExit("STOP: unexpected API redirect.")


def main():
    if datetime.now(timezone.utc) >= datetime(2026, 11, 20, 10, 30, tzinfo=timezone.utc):
        raise SystemExit("STOP: test window expired; review cleanup first.")
    account = subprocess.check_output(
        ["gcloud", "config", "get-value", "account"], text=True).strip()
    if account != "jame17291@gmail.com":
        raise SystemExit("STOP: unexpected active account.")
    token = subprocess.check_output(
        ["gcloud", "auth", "print-access-token", "--account=" + account], text=True).strip()
    if not token or any(c.isspace() for c in token):
        raise SystemExit("STOP: invalid authentication response.")
    opener = urllib.request.build_opener(NoRedirect)

    def api(method, body):
        request = urllib.request.Request(
            "https://cloudresourcemanager.googleapis.com/v1/projects/" + PROJECT + ":" + method,
            data=json.dumps(body).encode(),
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        try:
            with opener.open(request, timeout=45) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise SystemExit("STOP: audit API returned HTTP " + str(error.code)) from None
        except (urllib.error.URLError, ValueError):
            raise SystemExit("STOP: audit API response could not be verified.") from None

    def read():
        return api("getIamPolicy", {"options": {"requestedPolicyVersion": 3}})

    current = read()
    update = audit_update(current)
    if update["policy"]["auditConfigs"] != current.get("auditConfigs", []):
        api("setIamPolicy", update)
    for attempt in range(10):
        latest = read()
        if latest.get("auditConfigs", []) == update["policy"]["auditConfigs"]:
            print("PASS: key-project KMS decryption auditing is enabled.")
            print("Only audit settings were submitted; no access roles were changed.")
            print("No server started. Hardware-test acceptance is still pending.")
            return
        time.sleep(2)
    raise SystemExit("STOP: audit setting read-back not confirmed; no server started.")


if __name__ == "__main__":
    main()
