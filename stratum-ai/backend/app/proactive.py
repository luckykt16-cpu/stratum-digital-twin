"""Read-only, deterministic intelligence over the user's recorded transactions."""
from collections import defaultdict
from datetime import datetime, timezone
from statistics import median

METRICS = ('revenue', 'cost', 'expense', 'profit')
LABELS = {'revenue': 'Revenue', 'cost': 'Direct costs', 'expense': 'Operating expenses',
          'profit': 'Operating profit', 'margin': 'Operating margin'}


def prior_month(month, steps=1):
    y, m = map(int, month.split('-'))
    y, m = divmod(y * 12 + m - 1 - steps, 12)
    return f'{y:04d}-{m+1:02d}'


def report(rows, scale=10000, currency='', today=None):
    """Use only ended calendar months with recorded rows, never impute missing periods."""
    today = today or datetime.now(timezone.utc).date()
    cutoff = today.isoformat()[:7]
    periods = defaultdict(lambda: dict(revenue=0, cost=0, expense=0, profit=0, rows=0))
    products = defaultdict(lambda: defaultdict(int))
    excluded = 0
    for dt, product, _, rev, cost, exp in rows:
        month = dt[:7]
        if month >= cutoff:
            excluded += 1
            continue
        p = periods[month]
        for key, value in zip(METRICS, (rev, cost, exp, rev-cost-exp)):
            p[key] += value
        p['rows'] += 1
        products[month][product] += rev-cost-exp

    def metrics(p):
        return {**{k: p[k]/scale for k in METRICS}, 'rows': p['rows'],
                'margin': round(100*p['profit']/p['revenue'], 2) if p['revenue'] else None}

    out = dict(currency=currency, as_of=today.isoformat(), month=None, previous_month=None,
               excluded_rows=excluded, current=None, previous=None, comparison=None,
               history_months=[], anomaly_ready=False, alerts=[], health=None,
               bridge=None, contributors=[],
               note='Calendar-ended months only (UTC). Recorded rows may be incomplete. No missing periods are estimated.')
    if not periods:
        out['status'] = 'not_enough_data'
        return out
    month = max(periods)
    previous_month = prior_month(month)
    current = periods[month]
    out.update(month=month, current=metrics(current), previous_month=previous_month)
    previous = periods.get(previous_month)
    history = [prior_month(month, i) for i in range(6, 0, -1)]
    out['history_months'] = [m for m in history if m in periods]
    out['anomaly_ready'] = all(m in periods for m in history)
    out['status'] = 'ready' if previous else 'missing_previous_month'

    def alert(key, severity, title, reason, action, anomaly=None):
        item = dict(metric=key, severity=severity, title=title, reason=reason, action=action)
        if anomaly:
            item['anomaly'] = anomaly
        out['alerts'].append(item)

    if current['profit'] < 0:
        alert('profit', 'high', 'Operating loss recorded',
              'Recorded costs and expenses exceed recorded revenue.',
              'Review the largest product and expense contributions before changing spending.')
    if previous:
        out['previous'] = metrics(previous)
        delta = {k: current[k]-previous[k] for k in METRICS}

        def percent(k):
            return round(100 * delta[k]/previous[k], 2) if previous[k] > 0 else None

        pct = {k: percent(k) for k in ('revenue', 'cost', 'expense')}
        margin_now = 100*current['profit']/current['revenue'] if current['revenue'] else None
        margin_before = 100*previous['profit']/previous['revenue'] if previous['revenue'] else None
        margin_change = margin_now-margin_before if margin_now is not None and margin_before is not None else None
        out['comparison'] = dict(delta={k: v/scale for k, v in delta.items()}, percent=pct,
                                 margin_pp=round(margin_change,2) if margin_change is not None else None)
        out['bridge'] = dict(previous_profit=previous['profit']/scale, revenue=delta['revenue']/scale,
                             direct_cost=-delta['cost']/scale, expense=-delta['expense']/scale,
                             current_profit=current['profit']/scale, profit_change=delta['profit']/scale)
        entries = []
        a, b = products[month], products[previous_month]
        for name in a.keys() | b.keys():
            change = a.get(name, 0)-b.get(name, 0)
            if change:
                entries.append((name, change, name in a, name in b))
        entries.sort(key=lambda t: (-abs(t[1]), t[0]))
        out['contributors'] = [
            dict(product=name, change=change/scale, recorded_current=inc, recorded_previous=inp)
            for name,change,inc,inp in entries[:6]]
        if len(entries)>6:
            out['contributors'].append(dict(product='Other products (net)', change=sum(e[1] for e in entries[6:])/scale,
                                             other=True))
        if pct['revenue'] is not None and pct['revenue'] <= -15:
            alert('revenue', 'high' if pct['revenue'] <= -30 else 'medium', 'Revenue declined',
                  f"Recorded revenue changed {pct['revenue']:+g}% versus the previous month.",
                  'Inspect revenue by product and check whether both months cover comparable sales days.')
        for key in ('cost', 'expense'):
            if pct[key] is not None and pct[key] >= 20:
                alert(key, 'high' if pct[key] >= 40 else 'medium', LABELS[key]+' increased',
                      f"Recorded {LABELS[key].lower()} changed {pct[key]:+g}% versus the previous month.",
                      'Check source rows and distinguish higher activity from higher unit costs or one-off spending.')
            elif previous[key] == 0 and current[key] > 0:
                alert(key, 'info', LABELS[key]+' newly recorded', 'The previous recorded amount was zero.',
                      'Check whether this is new spending or a difference in reporting coverage.')
        if margin_change is not None:
            if margin_change <= -5:
                alert('margin', 'high' if margin_change <= -10 else 'medium', 'Operating margin declined',
                      f'Margin changed {margin_change:+.2f} percentage points versus the previous month.',
                      'Use the profit bridge to inspect revenue, direct costs and operating expenses.')
            # A transparent, illustrative indicator, not a credit or solvency assessment.
            clamp = lambda x: max(0, min(1, x))
            parts = [
                dict(label='Operating margin', points=round(40*clamp(margin_now/20), 1), max=40,
                     rule='40 × current margin / 20%, bounded 0–40'),
                dict(label='Revenue retention', points=round(30*clamp(1+delta['revenue']/previous['revenue']/0.25), 1), max=30,
                     rule='30 × (1 + revenue change / 25%), bounded 0–30'),
                dict(label='Margin stability', points=round(30*clamp(1+margin_change/10), 1), max=30,
                     rule='30 × (1 + margin change / 10 percentage points), bounded 0–30')]
            out['health'] = dict(score=round(sum(p['points'] for p in parts),1), components=parts,
                                 note='Illustrative record-based indicator, not a credit rating or proof of financial health.')

    if out['anomaly_ready']:
        # Robust deviations from six consecutive recorded monthly totals.
        for key in METRICS:
            values = [periods[m][key] for m in history]
            middle = median(values)
            mad = median(abs(v-middle) for v in values)
            # Scale floor limits exaggerated scores when history is flat or nearly flat.
            unit = scale
            if currency:
                from .currencies import digits
                unit = max(1, scale / (10**digits(currency)))
            denominator = max(1.4826*mad, abs(middle)*0.05, unit)
            deviation = (current[key]-middle)/denominator
            if abs(deviation) < 3:
                continue
            anomaly = dict(baseline=middle/scale, actual=current[key]/scale, deviation=round(deviation,2),
                           method='Six preceding consecutive months; median and robust spread with a floor.')
            existing = next((a for a in out['alerts'] if a['metric']==key), None)
            if existing:
                existing['anomaly'] = anomaly
            else:
                adverse = deviation < 0 if key in ('revenue','profit') else deviation > 0
                alert(key, 'medium' if adverse else 'info', LABELS[key]+' differs from history',
                      'Latest recorded monthly amount is outside its recent robust baseline.',
                      'Inspect recorded transactions and confirm consistent reporting coverage.', anomaly)
    order = {'high':0, 'medium':1, 'info':2}
    out['alerts'].sort(key=lambda a: order[a['severity']])
    return out
