#!/usr/bin/env python3
"""Change the inbox that receives website enquiries and OPS notifications (owner, 3 December 2026).

Owner, 3 December 2026: use the new JAKH mailbox "for now" for the website and OPS, for every kind of notification,
lead and message. Both read one private setting: the website container's ENQUIRY_RECIPIENT (its email fallback), which
OPS copies into its own CRM_NOTIFY_TO (new enquiries, portal requests, card payments, emailed replies, the daily
summary) each time crm_release.py update runs.

`set` (sudo, on the VM): the owner types the address (it is not printed in full and never stored in Git). The live
website's Compose folder is copied to a new folder with one more private settings file, inbox.env, that sets only
ENQUIRY_RECIPIENT and comes last, so it wins. The resolved website service must be identical apart from that one
value; then only the website is recreated on the SAME image and checked through the gateway. `rollback` puts the
previous folder back. Run OPS's update afterwards (`crm_release.py update`, or `update --restart` when OPS has no new
image) so OPS picks up the address. Touches no ERP, OPS, gateway or route map file.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys

EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}")
FOLDER = 'website-inbox-20261203'
INBOX_FILE = 'inbox.env'


def engine():
    spec = importlib.util.spec_from_file_location('jakh_website_inbox_engine', Path(__file__).with_name('website_release.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.RELEASE = 'jakh-website-inbox-20261203'
    module.RELEASE_FOLDER = FOLDER
    module.RELEASE_ROOT = module.RELEASES / FOLDER
    return module


def masked(address):
    name, _, domain = address.partition('@')
    return '%s…@%s' % (name[:2], domain)


def with_inbox_file(compose_text, name=INBOX_FILE):
    """The Compose text with `- ./inbox.env` as the website's last env_file entry (later files win)."""
    lines = compose_text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == 'env_file:']
    if len(starts) != 1:
        raise ValueError('expected exactly one env_file list')
    end = starts[0] + 1
    while end < len(lines) and lines[end].strip().startswith('- '):
        end += 1
    if end == starts[0] + 1:
        raise ValueError('the env_file list is empty')
    entries = [line.strip()[2:].strip() for line in lines[starts[0] + 1:end]]
    if './' + name in entries:
        raise ValueError('%s is already listed' % name)
    last = lines[end - 1]
    lines.insert(end, last[:len(last) - len(last.lstrip())] + '- ./' + name)
    return '\n'.join(lines) + '\n'


def only_recipient_differs(old_config, new_config, old_dir, new_dir, address):
    """The resolved website service is the same apart from ENQUIRY_RECIPIENT, which is now the new address."""
    def strip(config, folder):
        config = json.loads(json.dumps(config))
        config.pop('build', None)
        config.pop('env_file', None)
        environment = config.get('environment') or {}
        environment.pop('ENQUIRY_RECIPIENT', None)
        return json.dumps(config, sort_keys=True).replace(str(folder), '<dir>')
    return ((new_config.get('environment') or {}).get('ENQUIRY_RECIPIENT') == address
            and strip(old_config, old_dir) == strip(new_config, new_dir))


def stage_set(e, address):
    require = e.require
    require(EMAIL.fullmatch(address or '') is not None and len(address) <= 254, 'That is not an email address; nothing was changed')
    require(not (e.RELEASE_ROOT / 'set.receipt.json').exists(), 'The inbox was already changed by this step; see its receipt')
    for folder in e.RELEASES.glob('website-2026*'):   # never during a website release cut-over
        if (folder / 'cutover-intent.receipt.json').exists() and not (folder / 'cutover.receipt.json').exists() \
                and not (folder / 'rollback.receipt.json').exists():
            raise e.Stop('A website release (%s) is between its cut-over steps; finish it first' % folder.name)
    website = e.inspect(e.WEBSITE)
    labels = e.compose_labels(e.WEBSITE)
    project = labels['com.docker.compose.project']
    old_dir = Path(labels['com.docker.compose.project.working_dir'])
    config_files = (labels.get('com.docker.compose.project.config_files') or '').split(',')
    require(len(config_files) == 1 and Path(config_files[0]).parent == old_dir, 'Unexpected website Compose files')
    config_file = Path(config_files[0]).name
    port = e.gateway_port()
    require(e.http(port, '/en/')[0] == 200, 'The website does not answer now; nothing was changed')
    old_config = json.loads(e.compose(project, old_dir, config_file, 'config', '--format', 'json').stdout)['services']['website']
    require((old_config.get('environment') or {}).get('ENQUIRY_RECIPIENT'), 'The website has no inbox setting today; nothing was changed')
    e.RELEASE_ROOT.mkdir(mode=0o700, exist_ok=True)
    new_dir = e.RELEASE_ROOT / 'web'
    if new_dir.exists():   # left by an attempt that stopped before the website was recreated
        require(not (e.RELEASE_ROOT / 'set-intent.receipt.json').exists(), 'An earlier attempt began; run rollback first')
        shutil.rmtree(new_dir)
    shutil.copytree(old_dir, new_dir, ignore=shutil.ignore_patterns('*.log'))
    os.chmod(new_dir, 0o700)
    try:
        text = with_inbox_file((new_dir / config_file).read_text())
    except ValueError as error:
        raise e.Stop('Unexpected website Compose file (%s); nothing was changed' % error) from None
    (new_dir / config_file).write_text(text)
    inbox = new_dir / INBOX_FILE
    inbox.write_text('ENQUIRY_RECIPIENT=%s\n' % address)
    os.chmod(inbox, 0o600)
    new_config = json.loads(e.compose(project, new_dir, config_file, 'config', '--format', 'json').stdout)['services']['website']
    require(only_recipient_differs(old_config, new_config, old_dir, new_dir, address),
            'The copied settings change more than the inbox; nothing was changed')
    e.receipt('set-intent', {'project': project, 'old_dir': str(old_dir), 'new_dir': str(new_dir), 'config_file': config_file,
                             'image': website['Image'], 'inbox': masked(address)})
    e.compose(project, new_dir, config_file, 'up', '-d', '--no-deps', 'website')
    healthy = e.wait_healthy(e.WEBSITE)
    now = e.inspect(e.WEBSITE)
    env = [item for item in (now.get('Config') or {}).get('Env') or [] if item.startswith('ENQUIRY_RECIPIENT=')]
    results = {'website_healthy': healthy, 'same_image': now['Image'] == website['Image'],
               'inbox_in_effect': env == ['ENQUIRY_RECIPIENT=' + address],
               'home': e.http(port, '/en/')[0], 'erp_sign_in': e.erp_sign_in(port)[0]}
    e.report(e.receipt('set', {'inbox': masked(address), 'image': now['Image'], 'results': results}))
    require(all(results[key] for key in ('website_healthy', 'same_image', 'inbox_in_effect')) and results['home'] == 200,
            'The website did not come back as expected; run: sudo python3 -B website_inbox.py rollback')
    print('Inbox changed to %s. Next: the OPS update, so OPS sends its notifications there too.' % masked(address))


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
    args = parser.parse_args()
    if os.geteuid() != 0 or not os.environ.get('SUDO_USER'):
        sys.exit('Run with sudo from the operator account')
    e = engine()
    try:
        if args.stage == 'set':
            stage_set(e, input('New inbox for website enquiries and OPS notifications: ').strip())
        else:
            stage_rollback(e)
    except e.Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
