from . import currencies
"""Read-only, workspace-scoped tools for the browser analyst.

The model may request an allowlisted category; the server computes all facts.
No SQL, executable code, or writes are accepted from a model.
"""
import re
from decimal import Decimal
from . import engine, intelligence

TOOLS=('financials','changes','products','forecast','risk','knowledge','scenario')

def route(question):
    q=question.lower()
    result=[]
    if re.search(r'\b(what if|simulate|scenario|test price)\b',q):result.append('scenario')
    if re.search(r'\b(why|change|declin\w*|decreas\w*|compar\w*|improv\w*|fell|rose|drop\w*)\b',q) and 'scenario' not in result:result.append('changes')
    if re.search(r'\b(forecast\w*|predict\w*|next month|future|outlook)\b',q):result.append('forecast')
    if re.search(r'\b(product\w*|best seller|top seller)\b',q):result.append('products')
    if re.search(r'\b(risk\w*|anomal\w*|warning\w*|improv\w*)\b',q):result.append('risk')
    if re.search(r'\b(policy|policies|document\w*|supplier|contract\w*|procedure\w*|guideline\w*|delivery)\b',q):result.append('knowledge')
    if not result and re.search(r'\b(profit\w*|revenue|sales|expense\w*|cost\w*|margin|units|performance|business|financial\w*)\b',q):result.append('financials')
    return result[:4] or ['knowledge','financials']

def build(b,rows,docs,question,requested=()):
    data=engine.summarize(rows,scale=10000); m=data['monthly'];cur=b['currency']; q=question.lower()
    # Explicitly requested tools augment rather than override deterministic routing.
    tools=list(dict.fromkeys([*route(question),*requested]))[:5]
    sources=[]; limitations=[]
    def add(kind,title,content,values=None):
        if len(sources)>=9:return
        sources.append({'id':f'S{len(sources)+1}','kind':kind,'title':title,'text':content,'values':values or {}})
    def money(v):return currencies.money(cur,v)
    def period(items):return items[0]['month']+' to '+items[-1]['month'] if len(items)>1 else items[0]['month']
    def unavailable(tool,message):
        limitations.append(f'{tool}: {message}')
    # Only YYYY-MM is a supported explicit date selector. Never substitute another date.
    match=re.search(r'\b(\d{4}-(?:0[1-9]|1[0-2]))\b',q)
    selected=match.group(1) if match else None
    if not selected and m and re.search(r'\b(this month|latest month|current month)\b',q):selected=m[-1]['month']
    if not selected and m and re.search(r'\b(last month|previous month)\b',q):selected=m[-2]['month'] if len(m)>1 else 'unavailable'
    subset=[r for r in rows if not selected or r[0].startswith(selected)]
    chosen=engine.summarize(subset,scale=10000)
    if not rows:limitations.append('No business transactions are recorded. Add data before calculating financial performance.')
    for tool in tools:
        if tool=='knowledge':
            found=intelligence.search_documents(docs,question,k=2) if docs else []
            for d in found:
                add('document',d['title'][:120],d['excerpt'][:650],{'document_id':d['document_id'],'chunk':d['chunk']})
            if not found:unavailable('Knowledge','No relevant document excerpts found.')
            continue
        if not m:continue
        if tool in ('financials','products','changes') and selected and not subset:
            unavailable(tool,'No records for the requested month.');continue
        if tool=='financials':
            t=chosen['totals']; p=period(chosen['monthly'])
            add('recorded',f'Financial records · {p}',f"Revenue {money(t['revenue'])}; direct cost {money(t['cost'])}; expenses {money(t['expense'])}; operating profit {money(t['profit'])}; margin {str(t['margin'])+'%' if t['margin'] is not None else 'undefined'}; units {t['quantity']}. Aggregated from {len(subset)} transaction rows.",t)
        elif tool=='changes':
            available=[x for x in m if not selected or x['month']<=selected]
            if len(available)<2:unavailable('Change analysis','At least two recorded months are needed.');continue
            prev,now=available[-2:]
            d=lambda x,y:float(Decimal(str(x))-Decimal(str(y)))
            effects={'revenue_effect':d(now['revenue'],prev['revenue']),'direct_cost_effect':d(prev['cost'],now['cost']),'expense_effect':d(prev['expense'],now['expense']),'profit_change':d(now['profit'],prev['profit'])}
            add('recorded',f"Profit bridge · {prev['month']} to {now['month']}",f"Operating profit changed from {money(prev['profit'])} to {money(now['profit'])} ({money(effects['profit_change'])}). Revenue effect {money(effects['revenue_effect'])}; direct cost effect {money(effects['direct_cost_effect'])}; expense effect {money(effects['expense_effect'])}. These accounting effects reconcile the two recorded periods; they do not prove root causes.",effects)
        elif tool=='products':
            items=chosen['products'];named=[x for x in items if len(x['product'])>2 and x['product'].lower() in q]
            # Rank by explicitly requested measure; otherwise use operating profit.
            metric='quantity' if re.search(r'\b(units|volume|best seller)\b',q) else 'revenue' if 'revenue' in q else 'profit'
            best=named or sorted(items,key=lambda x:x[metric],reverse=True)[:3]
            for p in best[:3]:
                add('recorded',f"{p['product']} · {period(chosen['monthly'])}"[:160],f"Units {p['quantity']}; revenue {money(p['revenue'])}; operating profit {money(p['profit'])}. {'Matched product' if named else 'Ranking by '+metric}.",p)
        elif tool=='forecast':
            metric='quantity' if re.search(r'\b(demand|units|quantity|volume)\b',q) else 'expense' if re.search(r'\bexpense\w*\b',q) else 'revenue'
            if re.search(r'\b(cost\w*|profit\w*|margin)\b',q) and not re.search(r'\b(revenue|expense\w*|quantity|demand|units|volume)\b',q):
                unavailable('Forecast','Direct-cost, profit and margin forecasts are not supported. Use conditional scenarios or request revenue, expenses or units.');continue
            try:
                f=intelligence.demand_forecast(m,1) if metric=='quantity' and len(m)>=10 else engine.forecast(m,1,metric,precision=currencies.digits(cur))
                p=f['points'][0];fmt=lambda v:f'{v:,.2f} units' if metric=='quantity' else money(v)
                add('estimate',f"Forecast · {p['month']}",f"{metric.title()} estimate {fmt(p['estimate'])}; heuristic range {fmt(p['low'])} to {fmt(p['high'])}; average backtest error {fmt(f['mae'])}; model {f['model']}. {f['qualification']}",{**p,'metric':metric})
            except ValueError as e:unavailable('Forecast',str(e))
        elif tool=='risk':
            for r in engine.risks(data,cur)[:2]:
                add('signal',r['title'],r['evidence']+'. '+r['action'],{'severity':r['level']})
        elif tool=='scenario':
            try:
                changes=intelligence.parse_changes(question)
                r=engine.scenario(m,precision=currencies.digits(cur),**changes)
                v={k:r[k] for k in ('baseline','median','p10','p90','delta','loss_probability')}
                add('simulation','Conditional operating-profit simulation',f"Baseline {money(v['baseline'])}; median {money(v['median'])}; lower and upper percentiles {money(v['p10'])}, {money(v['p90'])}. Assumptions {changes}. {r['qualification']}",v)
            except ValueError as e:unavailable('Scenario',str(e))
    if not re.search(r'\b(profit\w*|revenue|sales|expense\w*|cost\w*|margin|units|risk\w*|forecast\w*|predict\w*|product\w*|policy|policies|document\w*|supplier|contract\w*|procedure\w*|guideline\w*|delivery|scenario|business|why|simulate|what if)\b',q):
        limitations.append('The question may be outside the supported business tools. The returned information is context, not a direct answer.')
    answer='\n\n'.join(f"[{s['id']}] {s['title']}\n{s['text']}" for s in sources)
    if limitations:answer+=('\n\n' if answer else '')+'\n'.join(limitations)
    return {'mode':'Calculated and retrieved evidence','question':question,'tools':tools,'sources':sources,'limitations':limitations,'answer':answer or 'No matching business evidence is available.'}
