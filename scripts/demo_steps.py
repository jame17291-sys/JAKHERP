"""Sample steps that do not depend on each other (2 January 2027).

The demonstration on the server has a longer history than any copy made from the scripts, so a step can meet a record that no
test has. That step is undone and named, and the others stay. The release shows the line, and the next one tries the step again.
"""
import re

SKIPPED = 'JAKH SKIPPED %s: %s'


def run_steps(env, label, groups, records, check=None):
    """Run each group of steps in its own savepoint; steps that build on each other form one group. `check` raises when the
    group changed something that it may not. Returns {first step of the group: why it was undone}."""
    skipped = {}
    for group in groups:
        kept, name = dict(records), ''
        try:
            with env.cr.savepoint():
                for step in group:
                    name = step.__name__
                    step()
                    env.flush_all()
                if check:
                    check()
        except Exception as error:  # noqa: BLE001 - whatever stops one sample must not take the others away
            env.invalidate_all()
            records.clear()
            records.update(kept)
            reason = re.sub(r'\s+', ' ', '%s in %s: %s' % (type(error).__name__, name, error)).strip()[:300]
            skipped[group[0].__name__] = reason
            print(SKIPPED % ('%s.%s' % (label, group[0].__name__), reason), flush=True)
        else:
            print(label.upper(), *(step.__name__ for step in group), flush=True)
    return skipped


def to_do(prior, groups):
    """The groups that an earlier release did not finish; all of them when there was none."""
    return [group for group in groups if not prior or group[0].__name__ in prior.get('skipped', {})]
