from . import access, demand, release, inspection, report, control, workshop, lots, revision, recall, notice, replacement, parts, share, capacity, posted, loss, scrap, rework, relabel, reversal, criteria, waste, cost, correction, payroll, sharing, keeping, custody, quality, method, tooling, curing, cutting, labels, screen, workboard, linked_counts


def uninstall_hook(env):
    access.withdraw_access(env)
    access.scope_order_permissions(env, restore=True)
    demand.scope_stock_permissions(env, restore=True)
