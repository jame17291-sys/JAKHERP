"""Read current public C3 catalog prices using the owner's existing CLI session.

No API key is created. Bearer credentials remain in memory and are never logged.
This is a price lookup, not a spend cap or a VM launch.
"""
import json
from pathlib import Path
import subprocess
import urllib.error
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise SystemExit('STOP: unexpected pricing-service redirect.')


def main():
    token = subprocess.run(['gcloud', 'auth', 'print-access-token'], check=True,
                           stdout=subprocess.PIPE, text=True).stdout.strip()
    if not token or any(c.isspace() for c in token):
        raise SystemExit('STOP: invalid CLI authentication response.')
    found, page = {}, ''
    opener = urllib.request.build_opener(NoRedirect)
    for number in range(50):
        params = {'currencyCode': 'USD', 'pageSize': 5000}
        if page:
            params['pageToken'] = page
        url = 'https://cloudbilling.googleapis.com/v1/services/6F81-5844-456A/skus?'
        request = urllib.request.Request(url + urllib.parse.urlencode(params), headers={
            'Authorization': 'Bearer ' + token,
            'x-goog-user-project': 'jakh-protection-test-261119'})
        try:
            with opener.open(request, timeout=30) as response:
                data = response.read(50 * 1024 * 1024 + 1)
            if len(data) > 50 * 1024 * 1024:
                raise SystemExit('STOP: oversized pricing response.')
            result = json.loads(data)
        except urllib.error.HTTPError as error:
            raise SystemExit('STOP: pricing lookup returned HTTP ' + str(error.code)) from None
        except (urllib.error.URLError, OSError, ValueError):
            raise SystemExit('STOP: pricing lookup failed; no server started.') from None
        for sku in result.get('skus', []):
            description = sku.get('description', '')
            lower = description.lower()
            kind = ('cpu' if lower.startswith('c3 instance core') else
                    'ram' if lower.startswith('c3 instance ram') else None)
            if (kind is None or 'us-central1' not in sku.get('serviceRegions', [])
                    or sku.get('category', {}).get('usageType') != 'OnDemand'):
                continue
            info = max(sku['pricingInfo'], key=lambda item: item['effectiveTime'])
            expression = info['pricingExpression']
            found[kind] = {'sku': sku['skuId'], 'description': description,
                'region': 'us-central1', 'effectiveTime': info['effectiveTime'],
                'usageUnit': expression['usageUnit'], 'tieredRates': expression['tieredRates']}
        print('Pricing catalog pages checked:', number + 1, flush=True)
        page = result.get('nextPageToken', '')
        if len(found) == 2 or not page:
            break
    if set(found) != {'cpu', 'ram'}:
        raise SystemExit('STOP: both current C3 price components were not found; no server started.')
    target = Path.home() / 'jakh-protection-fixture-261119/author/c3-price-quote.json'
    if target.is_symlink():
        raise SystemExit('STOP: unexpected quote-file symbolic link.')
    target.write_text(json.dumps(found, indent=2) + '\n')
    print(json.dumps(found, indent=2))
    print('Price lookup complete. No server started.')


if __name__ == '__main__':
    main()
