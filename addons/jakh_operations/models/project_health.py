"""Which project figures are problems: one definition for every screen (R44, 18 November 2026).

The owner: "projects that have problems should appear in red, for the user to pay attention to it, on the number
level not the name, so the user understands where they must click to explore the alert". The My Work dashboard's
project table, the project overview cards and project page, the CVR's WBS rows and Portfolio health all ask this
module which of their figures are problems, why, and where to look; none of them restates a rule.

The rules read figures the product already calculates (the CVR and construction-control summaries); nothing here
is a new calculation basis:

- overrun: forecast final cost above the revised budget (only where a positive revised budget exists);
- forecast_below_actual: posted actual cost above the approved forecast (the forecast no longer covers what is
  already spent; the CVR's WBS rows were red for this since R24). Since 18 Dec 2026 the forecast final cost itself
  is floored at posted cost, so the rule reads the approved figure the row carries;
- margin: forecast margin below 0 (as every screen shows the margin: revised contract value less forecast final
  cost; a CVR WBS line without contract value of its own shows its cost as a negative margin, red since R24);
- cpi: cost performance index below 1, including 0 when costs are posted but no value is earned yet;
- spi: schedule performance index below 1;
- certification_lag: certified financial progress more than CERTIFICATION_LAG_POINTS percentage points behind
  physical progress. The product had no such threshold before R44; 10 points is the owner-approved R44 value.

"Not enough data" (a figure that is None because its basis is missing) is never a problem.
"""
from odoo.tools.misc import formatLang

CERTIFICATION_LAG_POINTS = 10.0
# Rule -> the figure it colours. Order matters: a figure shows the first rule that holds.
RULES = (
    ('overrun', 'forecast_final_cost'),
    ('forecast_below_actual', 'forecast_final_cost'),
    ('margin', 'forecast_margin'),
    ('cpi', 'cost_performance_index'),
    ('spi', 'schedule_performance_index'),
    ('certification_lag', 'financial_percent'),
)
RULE_FIGURE = dict(RULES)
# Where each problem is explained: the CVR's WBS lines the rule flags, the CVR itself, or the certificates.
RULE_TARGET = {
    'overrun': 'cvr_lines', 'forecast_below_actual': 'cvr_lines', 'cpi': 'cvr_lines', 'spi': 'cvr_lines',
    'margin': 'cvr', 'certification_lag': 'certificates',
}
STATUSES = ('over_budget', 'at_risk', 'on_track', 'not_enough_data')
_TOLERANCE = 0.005  # half a fils: amounts compare at currency precision


def _number(value):
    return None if value is None or value is False else float(value)


def _index_below_one(value):
    return value is not None and round(value, 4) < 1


def evaluate(figures):
    """{rule: detail} for every rule that holds on ``figures`` (a dict with any of revised_budget,
    forecast_final_cost, actual_cost, revised_revenue, forecast_margin, cost_performance_index,
    schedule_performance_index, physical_percent, financial_percent). A missing key or None is not enough data."""
    get = lambda key: _number(figures.get(key))
    found = {}
    budget, forecast, actual = get('revised_budget'), get('forecast_final_cost'), get('actual_cost')
    if budget is not None and forecast is not None and budget > 0 and forecast - budget > _TOLERANCE:
        found['overrun'] = {'amount': forecast - budget}
    # The forecast final cost never sits below posted cost (it is floored at actual cost, demo test item 8), so the
    # overrun past the approved forecast is measured against the approved figure where a row carries it.
    approved = get('approved_forecast_cost')
    covered = approved if approved is not None else forecast
    if covered is not None and actual is not None and actual > 0 and actual - covered > _TOLERANCE:
        found['forecast_below_actual'] = {'amount': actual - covered}
    margin = get('forecast_margin')
    if margin is not None and margin < -_TOLERANCE:
        found['margin'] = {'amount': -margin}
    cpi, spi = get('cost_performance_index'), get('schedule_performance_index')
    if _index_below_one(cpi):
        found['cpi'] = {'value': cpi}
    if _index_below_one(spi):
        found['spi'] = {'value': spi}
    physical, financial = get('physical_percent'), get('financial_percent')
    if physical is not None and financial is not None and physical - financial > CERTIFICATION_LAG_POINTS:
        found['certification_lag'] = {'points': physical - financial}
    return found


def _approved_forecast(row):
    """The approved forecast a CVR row was floored from, or None for a row that does not carry it."""
    if isinstance(row, dict):
        return row.get('approved_forecast_cost')
    return row['approved_forecast_cost'] if 'approved_forecast_cost' in row._fields and row.forecast_basis else None


def cvr_row_figures(row):
    """Figures of one CVR WBS row (a calculation row dict or a report line record). Its stored indices are 0
    where their denominator is not positive: that is not enough data, not an index of 0."""
    value = row.__getitem__  # a dict key or a record field
    actual, planned = value('actual_cost'), value('planned_value')
    return {
        'revised_budget': value('revised_budget'), 'forecast_final_cost': value('forecast_final_cost'),
        'approved_forecast_cost': _approved_forecast(row),
        'actual_cost': actual, 'revised_revenue': value('revised_revenue'), 'forecast_margin': value('forecast_margin'),
        'cost_performance_index': value('earned_value') / actual if actual > 0 else None,
        'schedule_performance_index': value('earned_value') / planned if planned > 0 else None,
    }


def status_of(figures, found=None):
    """The status chip: Over budget, At risk, On track, or Not enough data. On track needs a budget to compare the
    forecast with and earned value to judge performance (a CPI or an SPI); without them nothing is judged."""
    found = evaluate(figures) if found is None else found
    if 'overrun' in found:
        return 'over_budget'
    if found:
        return 'at_risk'
    judged = ((_number(figures.get('revised_budget')) or 0) > 0
              and (_number(figures.get('cost_performance_index')) is not None
                   or _number(figures.get('schedule_performance_index')) is not None))
    return 'on_track' if judged else 'not_enough_data'


def reason(env, rule, detail, currency):
    """The short reason shown as the red number's tooltip and accessible text, in the user's language."""
    money = lambda amount: formatLang(env, amount, currency_obj=currency) if currency else formatLang(env, amount, digits=2)
    if rule == 'overrun':
        return env._('Forecast is %(amount)s above budget', amount=money(detail['amount']))
    if rule == 'forecast_below_actual':
        return env._('Posted cost is %(amount)s above the approved forecast; approve a new forecast', amount=money(detail['amount']))
    if rule == 'margin':
        return env._('Forecast loss of %(amount)s', amount=money(detail['amount']))
    if rule == 'cpi':
        if round(detail['value'], 4) == 0:
            return env._('CPI 0: costs are posted but no value is earned yet')
        return env._('CPI %(value)s: less value earned than cost spent', value=formatLang(env, detail['value'], digits=2))
    if rule == 'spi':
        return env._('SPI %(value)s: behind the planned schedule', value=formatLang(env, detail['value'], digits=2))
    if rule == 'certification_lag':
        return env._('Certified progress is %(points)s points behind physical progress',
                     points=formatLang(env, detail['points'], digits=1))
    raise ValueError(rule)


def status_label(env, status):
    return {'over_budget': env._('Over budget'), 'at_risk': env._('At risk'), 'on_track': env._('On track'),
            'not_enough_data': env._('Not enough data')}[status]


def describe(env, figures, currency):
    """Everything a screen needs about one project or row: {'problems': {figure: {rule, reason}}, 'rules': [...],
    'status': key, 'status_label': text}. Each figure carries the first rule (in RULES order) that holds."""
    found = evaluate(figures)
    problems = {}
    for rule, figure in RULES:
        if rule in found and figure not in problems:
            problems[figure] = {'rule': rule, 'reason': reason(env, rule, found[rule], currency), 'target': RULE_TARGET[rule]}
    status = status_of(figures, found)
    return {'problems': problems, 'rules': [rule for rule, _figure in RULES if rule in found],
            'status': status, 'status_label': status_label(env, status)}
