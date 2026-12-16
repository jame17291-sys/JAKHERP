#!/usr/bin/env python3
"""Enable optional Cloudflare Workers Free AI after R23, using a private token file.

Only public website/approved FAQ excerpts are sent. The operator must verify the account is on Workers Free,
without paid Workers or prepaid AI Gateway credits, before passing --workers-free-confirmed. This flag records
operator verification; it does not query billing. The token is read privately from stdin and never reported.
The existing inbox, SMTP and website image must stay unchanged. Rollback restores the previous settings.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys

FOLDER = 'website-chat-20261203'
CHAT_FILE = 'chat.env'
KEY = re.compile(r'[A-Za-z0-9_-]{20,200}')
SETTINGS = ('CLOUDFLARE_AI_TOKEN', 'CLOUDFLARE_ACCOUNT_ID', 'CLOUDFLARE_WORKERS_FREE', 'CHAT_AI_ENABLED', 'CHAT_DAILY_LIMIT')


def inbox_module():
    spec = importlib.util.spec_from_file_location('jakh_website_chat_inbox', Path(__file__).with_name('website_inbox.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def engine(release=23):
    e = inbox_module().engine()
    e.RELEASE = 'jakh-website-chat-20261203'
    e.RELEASE_FOLDER = FOLDER if release == 23 else f'{FOLDER}-r{release}'
    e.RELEASE_ROOT = e.RELEASES / e.RELEASE_FOLDER
    e.CHAT_WEBSITE_RELEASE = release
    return e


def only_chat_settings_differ(old_config, new_config, old_dir, new_dir, values):
    """The resolved website service is the same apart from the chat settings, which now hold `values`."""
    def strip(config, folder):
        config = json.loads(json.dumps(config))
        config.pop('build', None)
        config.pop('env_file', None)
        environment = config.get('environment') or {}
        for name in SETTINGS:
            environment.pop(name, None)
        return json.dumps(config, sort_keys=True).replace(str(folder), '<dir>')
    environment = new_config.get('environment') or {}
    return (all(environment.get(name) == value for name, value in values.items())
            and strip(old_config, old_dir) == strip(new_config, new_dir))


def stage_set(e, key, daily_limit=30, account_id='', free_plan=False):
    require = e.require
    require(free_plan is True, 'Verify Workers Free with no paid Workers plan or prepaid AI Gateway credits first; nothing was changed')
    require(re.fullmatch(r'[a-f0-9]{32}', account_id or '') is not None, 'A valid Cloudflare account ID is required; nothing was changed')
    require(KEY.fullmatch(key or '') is not None, 'That does not look like a Cloudflare API token; nothing was changed')
    require(isinstance(daily_limit, int) and 1 <= daily_limit <= 30, 'The daily limit must be 1 to 30; nothing was changed')
    require(not (e.RELEASE_ROOT / 'set.receipt.json').exists(), 'The assistant was already turned on by this step; see its receipt')
    for folder in e.RELEASES.glob('website-2026*'):   # never during a website release cut-over
        if (folder / 'cutover-intent.receipt.json').exists() and not (folder / 'cutover.receipt.json').exists() \
                and not (folder / 'rollback.receipt.json').exists():
            raise e.Stop('A website release (%s) is between its cut-over steps; finish it first' % folder.name)
    release = e.CHAT_WEBSITE_RELEASE
    website_receipt = e.RELEASES / f'website-20261203-r{release}' / 'cutover.receipt.json'
    require(website_receipt.exists(), f'Website R{release} (which has the assistant) is not live yet; run it first. Nothing was changed')
    website = e.inspect(e.WEBSITE)
    require(website['Image'] == json.loads(website_receipt.read_text())['image'], f'The website is not running the R{release} image; nothing was changed')
    labels = e.compose_labels(e.WEBSITE)
    project = labels['com.docker.compose.project']
    old_dir = Path(labels['com.docker.compose.project.working_dir'])
    config_files = (labels.get('com.docker.compose.project.config_files') or '').split(',')
    require(len(config_files) == 1 and Path(config_files[0]).parent == old_dir, 'Unexpected website Compose files')
    config_file = Path(config_files[0]).name
    port = e.gateway_port()
    require(e.http(port, '/en/')[0] == 200, 'The website does not answer now; nothing was changed')
    old_config = json.loads(e.compose(project, old_dir, config_file, 'config', '--format', 'json').stdout)['services']['website']
    require(not (old_config.get('environment') or {}).get('CLOUDFLARE_AI_TOKEN'), 'The website already has an assistant key; nothing was changed')
    e.RELEASE_ROOT.mkdir(mode=0o700, exist_ok=True)
    new_dir = e.RELEASE_ROOT / 'web'
    if new_dir.exists():   # left by an attempt that stopped before the website was recreated
        require(not (e.RELEASE_ROOT / 'set-intent.receipt.json').exists(), 'An earlier attempt began; run rollback first')
        shutil.rmtree(new_dir)
    shutil.copytree(old_dir, new_dir, ignore=shutil.ignore_patterns('*.log'))
    os.chmod(new_dir, 0o700)
    try:
        text = inbox_module().with_inbox_file((new_dir / config_file).read_text(), CHAT_FILE)
    except ValueError as error:
        raise e.Stop('Unexpected website Compose file (%s); nothing was changed' % error) from None
    (new_dir / config_file).write_text(text)
    values = {'CLOUDFLARE_AI_TOKEN': key, 'CLOUDFLARE_ACCOUNT_ID': account_id, 'CLOUDFLARE_WORKERS_FREE': 'true', 'CHAT_AI_ENABLED': 'true', 'CHAT_DAILY_LIMIT': str(daily_limit)}
    settings = new_dir / CHAT_FILE
    settings.write_text(''.join('%s=%s\n' % item for item in values.items()))
    os.chmod(settings, 0o600)
    new_config = json.loads(e.compose(project, new_dir, config_file, 'config', '--format', 'json').stdout)['services']['website']
    require(only_chat_settings_differ(old_config, new_config, old_dir, new_dir, values),
            'The copied settings change more than the assistant settings; nothing was changed')
    e.receipt('set-intent', {'project': project, 'old_dir': str(old_dir), 'new_dir': str(new_dir), 'config_file': config_file,
                             'image': website['Image'], 'daily_limit': daily_limit})
    e.compose(project, new_dir, config_file, 'up', '-d', '--no-deps', 'website')
    healthy = e.wait_healthy(e.WEBSITE)
    now = e.inspect(e.WEBSITE)
    env = (now.get('Config') or {}).get('Env') or []
    status, body = e.http(port, '/api/chat')
    results = {'website_healthy': healthy, 'same_image': now['Image'] == website['Image'],
               'key_in_effect': ('CLOUDFLARE_AI_TOKEN=' + key) in env,
               'assistant_available': status == 200 and json.loads(body or '{}').get('available') is True,
               'home': e.http(port, '/en/')[0], 'erp_sign_in': e.erp_sign_in(port)[0]}
    e.report(e.receipt('set', {'image': now['Image'], 'daily_limit': daily_limit, 'results': results}))
    require(all(results[name] for name in ('website_healthy', 'same_image', 'key_in_effect', 'assistant_available'))
            and results['home'] == 200, 'The website did not come back as expected; run: sudo python3 -B website_chat.py rollback')
    print('The website assistant is on. Open https://jakh.net/en/ and use "Ask JAKH" at the bottom of the page.')


def stage_rollback(e):
    intent = e.read_receipt('set-intent')
    e.compose(intent['project'], Path(intent['old_dir']), intent['config_file'], 'up', '-d', '--no-deps', 'website')
    healthy = e.wait_healthy(e.WEBSITE)
    port = e.gateway_port()
    data = {'website_healthy': healthy, 'restored_from': intent['old_dir'], 'image': e.inspect(e.WEBSITE)['Image'],
            'home': e.http(port, '/en/')[0]}
    e.report(e.receipt('rollback', data))
    e.require(healthy and data['home'] == 200, 'Rollback did not fully complete; see the results above')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=['set', 'rollback'])
    parser.add_argument('--daily-limit', type=int, default=30, help="set: most AI answers per day (default 30)")
    parser.add_argument('--account-id', default='')
    parser.add_argument('--workers-free-confirmed', action='store_true')
    parser.add_argument('--website-release', type=int, choices=(23, 24), default=23)
    args = parser.parse_args()
    if os.geteuid() != 0 or not os.environ.get('SUDO_USER'):
        sys.exit('Run with sudo from the operator account')
    e = engine(args.website_release)
    try:
        if args.stage == 'set':
            stage_set(e, sys.stdin.readline().strip(), args.daily_limit, args.account_id, args.workers_free_confirmed)
        else:
            stage_rollback(e)
    except e.Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
