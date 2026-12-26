"""Read-only intelligence overview: every monetary figure comes from saved records."""
import re
from . import engine, currencies

def scope_rows(rows, as_of=None):
    if as_of is not None and not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', as_of):
        raise ValueError('Choose a month in YYYY-MM format.')
    return [r for r in rows if not as_of or r[0][:7] <= as_of]

def build(b, rows, as_of=None):
    rows = scope_rows(rows, as_of)
    s = engine.summarize(rows, scale=10000)
    m, t, products = s['monthly'], s['totals'], s['products']
    cur = b['currency']
    response = dict(currency=cur, as_of=as_of, period=None, rows=len(rows),
                    summary=t, monthly=m, components=[], agents=[],
                    qualification='Recorded months may be incomplete. Comparisons do not establish causes.')
    if not m:
        return response
    response['period'] = {'start':rows[0][0], 'end':rows[-1][0], 'months':len(m)}
    money = lambda v: currencies.money(cur, v)
    top = max(products, key=lambda p: p['profit'])
    risk = engine.risks(s, cur)
    flags = [r for r in risk if r['level'] != 'info']
    forecast = None
    try:
        forecast = engine.forecast(m, 1, 'revenue', precision=currencies.digits(cur))
    except ValueError as exc:
        forecast_error = str(exc)
    def component(key,label,value,unit,detail,prompt,facts):
        return dict(id=key,label=label,value=value,unit=unit,detail=detail,prompt=prompt,facts=facts)
    response['components'] = [
        component('revenue','Revenue',t['revenue'],'money','Recorded sales across the selected history.','How much revenue did my business generate?',[
            ['Units sold',t['quantity']],['Recorded rows',len(rows)]]),
        component('products','Products',len(products),'count','Product profit includes the expenses allocated in your CSV.','Which product has the highest profit?',[
            ['Top product',top['product']],['Operating profit',money(top['profit'])]]),
        component('costs','Costs',t['cost']+t['expense'],'money','Direct costs plus operating expenses.','Explain my direct costs and operating expenses.',[
            ['Direct costs',money(t['cost'])],['Operating expenses',money(t['expense'])]]),
        component('profit','Profit',t['profit'],'money','Revenue minus direct costs and operating expenses.','Why did profit change?',[
            ['Margin',str(t['margin'])+'%' if t['margin'] is not None else 'Unavailable'],['Revenue',money(t['revenue'])]]),
        component('risk','Risk',len(flags),'count','Configured rules flag patterns for investigation. They are not a comprehensive risk assessment.','What risks are in my records?',[
            [r['title'],r['evidence']] for r in risk[:3]]),
        component('forecast','Forecast',forecast['points'][0]['estimate'] if forecast else None,'money',
                  forecast['qualification'] if forecast else forecast_error,'Forecast my revenue next month',[
                      ['Estimate month',forecast['points'][0]['month']],['Model',forecast['model']],['Backtest MAE',money(forecast['mae'])]] if forecast else [])
    ]
    def agent(key,role,focus,evidence,action,prompt,kind='recorded'):
        return dict(id=key,role=role,focus=focus,evidence=evidence,action=action,prompt=prompt,kind=kind)
    delta = (m[-1]['profit'] - m[-2]['profit']) if len(m)>1 else None
    forecast_evidence = (f"{forecast['points'][0]['month']}: {money(forecast['points'][0]['estimate'])} estimated revenue; "
                         f"backtest MAE {money(forecast['mae'])}. {forecast['qualification']}") if forecast else forecast_error
    response['agents'] = [
        agent('atlas','Financial Analyst','Financial performance',
              f"Revenue {money(t['revenue'])}; costs {money(t['cost']+t['expense'])}; operating profit {money(t['profit'])}.",
              'Inspect the profit bridge and expense allocation.','Explain my operating profit and costs.'),
        agent('vigil','Risk Analyst','Risk signals',
              ' '.join(r['title']+': '+r['evidence']+'.' for r in risk[:3]),
              'Investigate flagged periods and compare equivalent reporting windows.','What are the risks?','signal'),
        agent('nova','Growth Strategist','Product performance',
              f"Highest recorded product profit: {top['product']} ({money(top['profit'])}).",
              'Review product demand and margins before testing a change.','Which product generates the highest profit?'),
        agent('oracle','Forecast Analyst','Revenue outlook',forecast_evidence,
              'Review forecast error and check whether the latest period is complete.' if forecast else 'Add enough consecutive recorded months to estimate revenue.',
              'Forecast revenue next month.','estimate' if forecast else 'unavailable'),
        agent('orion','Decision Advisor','Next investigation',
              f"Recorded profit change from {m[-2]['month']} to {m[-1]['month']}: {money(delta)}. Reporting periods may differ in completeness." if delta is not None else 'A profit comparison needs at least two recorded months.',
              'Explore a conditional scenario before committing to a business change.','What if we reduce unit costs by 5%?','recorded' if delta is not None else 'unavailable')
    ]
    return response
