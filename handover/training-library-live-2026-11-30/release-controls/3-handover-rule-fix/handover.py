"""Repair and verify only the backed-up demo's scheduled handover action."""
import fcntl
import json
import os
from pathlib import Path
import runpy
import shutil
import socket
import sys

release = runpy.run_path('/opt/jakh-learning-library-20261130-v2/erp-rollout.py')
runner = release['r']
reset = release['reset']
source_state = release['state']
state = runner.STATE = Path('/var/lib/jakh-handover-rule-20261130-v2')
runner.CLONE = 'jakh-handover-rehearsal-v2-db'
runner.CLONE_NET = 'jakh-handover-rehearsal-v2-isolated'

RULE = """
import json
from jakh_erp import Command, fields
from jakh_erp.exceptions import AccessError

cron = env['ir.cron'].browse(98).exists()
rule = env['jakh.designer.automation'].browse(2).exists()
assert cron and rule and rule.cron_id == cron
assert cron.name == 'JAKH rule: Plan the handover before a project ends'
assert rule.name == 'Plan the handover before a project ends' and rule.target_model == 'project.project'
assert rule.company_id.id == 2 and rule.enabled and cron.active and rule._stage() == 'live'
assert cron.code == 'model.run_rule_now(2)'
owner = rule.owner_id
assert owner == cron.user_id and owner.active and rule.company_id in owner.company_ids
assert owner.has_group('base.group_system')
action = cron.ir_actions_server_id
assert action.id == 1034 and action.model_id.model == rule._name and action.state == 'code'
assert env['ir.cron'].search_count([('ir_actions_server_id','=',action.id)]) == 1
group = env.ref('base.group_system')
permissions = action.with_user(owner)
records = env[rule._name].with_user(owner).browse()
assert env[rule._name].with_user(owner)._rule(rule.id).id == rule.id
if mode == 'configure':
    assert not action.group_ids
    try:
        permissions._can_execute_action_on_records(records)
    except AccessError:
        pass
    else:
        raise AssertionError('The original action does not reproduce the reported access denial')
    action.write({'group_ids': [Command.set(group.ids)]})
    assert action.group_ids == group and not records.has_access('write')
    permissions._can_execute_action_on_records(records)
    env.cr.commit()
    print('HANDOVER_CHECK '+json.dumps({'action_id': action.id, 'owner_unchanged': True, 'company_id': rule.company_id.id}))
elif mode == 'run':
    assert action.group_ids == group
    before = rule.last_run
    before_call = cron.lastcall
    audit = env['jakh.designer.automation.receipt']
    domain = [('rule_id','=',rule.id)]
    before_receipt = audit.search(domain,order='id desc',limit=1).id or 0
    execution = cron.method_direct_trigger()
    if execution is not True:
        params = execution.get('params', {}) if isinstance(execution, dict) else {}
        detail = params.get('data', {}).get('name', 'unknown failure')
        raise AssertionError('Scheduler reported: ' + str(detail))
    # The scheduler writes through a separate cursor. End the earlier snapshot
    # before validating its committed result.
    env.cr.commit()
    env.invalidate_all()
    assert rule.last_run and (not before or rule.last_run > before), (
        'Rule did not record a new run', str(before), str(rule.last_run), rule._stage(), rule.failure_code)
    assert cron.lastcall and (not before_call or cron.lastcall > before_call), 'Scheduler did not record a new execution'
    assert not rule.last_error, 'Rule reported an action or configuration error'
    new = audit.search(domain+[('id','>',before_receipt)])
    assert not new.filtered(lambda rec: rec.status == 'blocked'), 'The rule produced a blocked receipt'
    print('HANDOVER_CHECK '+json.dumps({'last_run':fields.Datetime.to_string(rule.last_run),
          'scheduler_lastcall':fields.Datetime.to_string(cron.lastcall),'new_receipts':len(new),
          'last_error':False,'cron_active':cron.active,'owner_unchanged':rule.owner_id == cron.user_id}))
elif mode == 'inspect':
    assert action.group_ids == group and not rule.last_error
    print('HANDOVER_CHECK '+json.dumps({'last_run':fields.Datetime.to_string(rule.last_run),
          'scheduler_lastcall':fields.Datetime.to_string(cron.lastcall),'enabled':rule.enabled,'cron_active':cron.active}))
elif mode == 'rollback':
    assert action.group_ids == group
    action.write({'group_ids': [Command.clear()]})
    env.cr.commit()
    print('HANDOVER_CHECK '+json.dumps({'restored_action_groups':True}))
else:
    raise AssertionError('Unexpected rule operation')
"""


def identity():
    assert os.getuid() == 0 and socket.gethostname() == 'instance-20261015-185136'
    cfg = reset.config()
    app = reset.demo_app(cfg)
    current = reset.erp_identity(app)
    saved = runner.read(source_state/'handover-backup-verified.json')
    assert current == saved['release'] == runner.read(source_state/'deployment-result.json')['release']
    assert saved['backup']['stamp'] == saved['restore']['restored']
    pointer = reset.golden_pointer()
    assert reset.golden_mismatch(pointer, current) is None
    parent = reset.inspect(app)
    facts = runner.read(runner.mount(parent,runner.FACTS)['Source'])
    db = reset.inspect(cfg['db_container'])
    networks = [name for name,item in db['NetworkSettings']['Networks'].items()
                if item['IPAddress'] == facts['db_ip']]
    assert len(networks) == 1 and facts['candidate_image_id'] == parent['Image']
    return cfg, current, parent, facts, networks[0], pointer


def run_mode(image, network, address, conf, data, mode):
    source = (f'mode = {mode!r}\n' + RULE).encode()
    args = ['shell', *release['native_args'], '--log-level=error']
    result = runner.native(image,network,address,conf,data,args,'handover-'+mode,script=source).stdout
    prefix = b'HANDOVER_CHECK '
    return json.loads(next(line for line in result.splitlines() if line.startswith(prefix))[len(prefix):])


def prepare():
    cfg,current,parent,facts,_,pointer = identity()
    assert not (state/'prepared.json').exists()
    original = reset.golden_folder()
    checked = reset.checked_copy(original)
    with runner.clone(cfg,parent,facts) as (test,address,conf,data):
        assert test['db_container'] != cfg['db_container'] and test['data_volume'] != cfg['data_volume']
        reset.put_back(test,original,checked)
        args = (current['image'],runner.CLONE_NET,address,conf,data)
        run_mode(*args,'configure')
        proof = run_mode(*args,'run')
        # Use the original golden business records. The rehearsal activities are disposable.
        reset.put_back(test,original,checked)
        run_mode(*args,'configure')
        updated = reset.STATE/'golden'/('handover-rule-'+reset.stamp())
        reset.take_copy(test,updated)
        reset.checked_copy(updated)
        bucket = runner.golden_cloud_readback(cfg,updated)
    shutil.rmtree(state/'clone-data')
    plan = {'original':pointer,'stamp':updated.name,'bucket':bucket,'erp':current,'proof':proof}
    runner.write(state/'prepared.json',plan)
    print('HANDOVER_REHEARSED '+json.dumps(proof),flush=True)


def promote():
    cfg,current,parent,facts,network,pointer = identity()
    plan = runner.read(state/'prepared.json')
    assert plan['original'] == pointer and plan['erp'] == current
    reset.checked_copy(reset.STATE/'golden'/plan['stamp'])
    args = (current['image'],network,facts['db_ip'],runner.mount(parent,runner.CONFIG)['Source'],cfg['data_volume'])
    run_mode(*args,'configure')
    try:
        result = run_mode(*args,'run')
    except BaseException:
        run_mode(*args,'rollback')
        raise
    runner.write(reset.STATE/'golden.json', {'stamp':plan['stamp'],'bucket':plan['bucket'],'erp':current})
    assert reset.golden_mismatch(reset.golden_pointer(),current) is None
    runner.write(state/'deployed.json',{'proof':result,'golden':plan['stamp']})
    print('HANDOVER_LIVE '+json.dumps(result),flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    assert len(sys.argv) == 2 and sys.argv[1] in ('prepare','promote')
    state.mkdir(mode=0o700,exist_ok=True)
    with (reset.STATE/'reset.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        {'prepare':prepare,'promote':promote}[sys.argv[1]]()
