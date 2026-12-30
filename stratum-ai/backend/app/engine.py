"""Deterministic, auditable business calculations. Money stored in integer cents."""
import csv, io, math, random, statistics, calendar
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from collections import defaultdict
from openpyxl import load_workbook
from . import currencies
import re

FIELDS = ('date','product','quantity','revenue','cost','expense')
MAX_ROWS = 20000
def cents(value):
    try:
        d = Decimal(str(value))
        if not d.is_finite() or d < 0 or d > 1_000_000_000:
            raise ValueError('money out of range')
        return int((d*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError('invalid nonnegative monetary amount')

def read_upload(raw, filename, columns=None):
    if len(raw)>5_000_000: raise ValueError('File exceeds 5 MB')
    if filename.lower().endswith('.xlsx'):
        # Limit decompressed zip size before parsing.
        import zipfile
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist()) > 40_000_000: raise ValueError('Workbook too large')
        wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            # A tiny XLSX can advertise an enormous rectangular dimension.
            # Bound the allocation before openpyxl pads sparse rows.
            width=wb.active.max_column or 0
            height=min(wb.active.max_row or MAX_ROWS+2,MAX_ROWS+2)
            if width>1024 or width*height>1_000_000:
                raise ValueError('Workbook too large')
            cells=[]
            for row in wb.active.iter_rows(max_row=MAX_ROWS+2):
                if len(row)>1024 or (len(cells)+1)*len(row)>1_000_000:
                    raise ValueError('Workbook too large')
                cells.append(row)
            rows=[tuple(c.value for c in row) for row in cells]
            # Excel stores currency symbols/codes in number formats, not cell values.
            if rows:
                cols=[str(x).strip().lower() for x in rows[0]]
                for i,row in enumerate(cells[1:],1):
                    hints=[]
                    for j,c in enumerate(row):
                        if j>=len(cols) or cols[j] not in ('revenue','cost','expense') or c.value is None:continue
                        form=c.number_format or ''
                        hints.extend(re.findall(r'(?<![A-Za-z])(?:'+ '|'.join(currencies.CODES)+r')(?![A-Za-z])|[₹€£₩₽₺₪₫₱฿₴₦৳₲₡₵₸]',form))
                    if hints:
                        # Keep source amounts numeric; a private hint key is added below.
                        rows[i]=(*rows[i],tuple(hints))
                rows[0]=(*rows[0],'__currency_hints')
        finally: wb.close()
        if not rows: raise ValueError('Empty workbook')
        headers=[str(x).strip().lower() for x in rows[0]]
        data=[dict(zip(headers,row)) for row in rows[1:]]
    elif filename.lower().endswith('.csv'):
        reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
        headers=[x.strip().lower() for x in (reader.fieldnames or [])]
        data=[]
        for row in reader:
            if len(data)>=MAX_ROWS:raise ValueError('Maximum 20,000 rows')
            data.append({str(k).strip().lower():v for k,v in row.items()})
    else: raise ValueError('Use CSV or XLSX')
    if columns is not None:
        columns.extend(c for c in headers if c and c!='__currency_hints')
    if len(set(headers))!=len(headers):raise ValueError('Duplicate column labels. Give each column a unique name.')
    if not set(FIELDS).issubset(headers):raise ValueError('Missing columns: '+', '.join(k for k in FIELDS if k not in headers))
    if len(data)>MAX_ROWS: raise ValueError('Maximum 20,000 rows')
    return data

def parse_upload(raw, filename):
    return validate_rows(read_upload(raw,filename), cents)

def validate_rows(data, parse_money):
    valid=[]; errors=[]
    for i,r in enumerate(data,2):
        try:
            if all(r.get(k) in (None,'') for k in FIELDS): continue
            dt=date.fromisoformat(str(r['date'])[:10]).isoformat()
            product=str(r['product'] or '').strip()
            q=Decimal(str(r['quantity']))
            if not product or len(product)>120 or not q.is_finite() or q!=q.to_integral_value() or not 0<=q<=1_000_000: raise ValueError('invalid product/quantity')
            valid.append((dt,product,int(q),parse_money(r['revenue']),parse_money(r['cost']),parse_money(r['expense'])))
        except (ValueError,TypeError,KeyError,InvalidOperation): errors.append({'row':i,'error':'Invalid date, product, quantity or monetary amount'})
    if not valid: raise ValueError('No valid rows')
    return valid, errors

def parse_upload_currency(raw,filename,selected,columns=None):
    data=read_upload(raw,filename,columns)
    detected=set()
    symbols={'₹':'INR','€':'EUR','£':'GBP','₩':'KRW','₽':'RUB','₺':'TRY','₪':'ILS','₫':'VND','₱':'PHP','฿':'THB','₴':'UAH','₦':'NGN','৳':'BDT','₲':'PYG','₡':'CRC','₵':'GHS','₸':'KZT'}
    for row in data:
        if all(row.get(k) in (None,'') for k in FIELDS):continue
        code=str(row.get('currency') or '').strip().upper()
        if code:detected.add(currencies.validate(code))
        for hint in row.get('__currency_hints',()) if isinstance(row.get('__currency_hints'),tuple) else ():
            detected.add(symbols.get(hint,hint))
        for key in ('revenue','cost','expense'):
            value=str(row.get(key) or '').strip()
            for symbol,cur in symbols.items():
                if symbol in value:detected.add(cur)
            for code in re.findall(r'(?<![A-Za-z])[A-Za-z]{3}(?![A-Za-z])',value):
                if code.upper() in currencies.CODES:detected.add(code.upper())
    if len(detected)>1:raise ValueError('Multiple currencies detected. Import one currency per workspace; conversion is not automatic.')
    inferred=next(iter(detected),'')
    if selected and inferred and selected!=inferred:raise ValueError(f'Records identify {inferred}, but {selected} was selected. Choose the recorded currency.')
    currency=currencies.validate(inferred or selected)
    def parse_money(value):
        v=str(value).strip()
        for symbol,code in symbols.items():
            if code==currency:v=v.replace(symbol,'')
        v=re.sub(r'(?i)(?<![A-Za-z])'+currency+r'(?![A-Za-z])','',v).strip()
        # Dollar and yen signs are ambiguous; require explicit ISO selection or column.
        if currency in {'USD','CAD','AUD','NZD','SGD','HKD','MXN','ARS','CLP','COP','TTD','JMD','BBD','BMD','BSD','BZD','FJD','GYD','KYD','LRD','NAD','SBD','SRD','XCD','ZWL'}:v=v.replace('$','')
        if currency in {'JPY','CNY'}:v=v.replace('¥','').replace('￥','')
        v=v.strip()
        if ',' in v:
            if not re.fullmatch(r'[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]{1,2}(?:,[0-9]{2})*,[0-9]{3}(?:\.[0-9]+)?',v):raise ValueError('Use decimal point and valid digit grouping')
            v=v.replace(',','')
        try:
            d=Decimal(v)
            if not d.is_finite() or d<0 or d>1_000_000_000:raise ValueError()
            quantum=Decimal(1).scaleb(-currencies.digits(currency))
            if d!=d.quantize(quantum):raise ValueError()
            return int(d*10000)
        except (InvalidOperation,ValueError):raise ValueError('Invalid monetary amount or precision')
    rows,errors=validate_rows(data,parse_money)
    return rows,errors,currency

def summarize(rows,scale=100):
    totals=[0]*4; monthly=defaultdict(lambda:[0]*4); products=defaultdict(lambda:[0]*4)
    for dt,p,q,r,c,e in rows:
        for target in (totals,monthly[dt[:7]],products[p]):
            for i,v in enumerate((q,r,c,e)): target[i]+=v
    def fmt(v):
        q,r,c,e=v
        return dict(quantity=q,revenue=r/scale,cost=c/scale,expense=e/scale,profit=(r-c-e)/scale,margin=round((r-c-e)*100/r,2) if r else None)
    return {'totals':fmt(totals),'monthly':[{'month':k,**fmt(v)} for k,v in sorted(monthly.items())],'products':[{'product':k,**fmt(v)} for k,v in sorted(products.items())]}

def forecast(monthly, horizon=3, metric='revenue',precision=2):
    if metric=='quantity':precision=2
    if metric not in ('revenue','quantity','expense'): raise ValueError('Unknown forecast metric')
    if not 1<=horizon<=12: raise ValueError('Horizon must be 1–12')
    if len(monthly)<4: raise ValueError('At least four consecutive months required')
    def idx(s): y,m=map(int,s.split('-'));return y*12+m-1
    if any(idx(b['month'])-idx(a['month'])!=1 for a,b in zip(monthly,monthly[1:])): raise ValueError('Forecast requires consecutive months')
    y=[float(r[metric]) for r in monthly]
    def fit(v,h):
        n=len(v); xm=(n-1)/2; ym=statistics.mean(v); den=sum((i-xm)**2 for i in range(n))
        slope=sum((i-xm)*(a-ym) for i,a in enumerate(v))/den if den else 0
        return max(0,ym+slope*(n+h-1-xm))
    linear=[]; naive=[]
    for i in range(3,len(y)):
        linear.append(abs(y[i]-fit(y[:i],1))); naive.append(abs(y[i]-y[i-1]))
    lm=statistics.mean(linear); nm=statistics.mean(naive)
    use=lm<nm; errs=linear if use else naive
    error=statistics.mean(errs); spread=1.96*math.sqrt(statistics.mean(e*e for e in errs))
    last=idx(monthly[-1]['month'])
    def item(h):
        p=fit(y,h) if use else y[-1]; margin=spread*math.sqrt(h); i=last+h
        return {'month':f'{i//12:04d}-{i%12+1:02d}','estimate':round(p,precision),'low':round(max(0,p-margin),precision),'high':round(p+margin,precision)}
    return {'metric':metric,'model':'linear trend' if use else 'last observation','mae':round(error,precision),'naive_mae':round(nm,precision),'backtest_points':len(errs),'points':[item(h) for h in range(1,horizon+1)],'qualification':'Heuristic error bands, not calibrated confidence intervals; historical data may not predict future outcomes.'}

def scenario(monthly, price=0, demand=0, cost=0, expense=0, elasticity=-0.8, volatility=10, seed=42, trials=2000,precision=2):
    if not monthly: raise ValueError('Import data first')
    base={k:statistics.mean(r[k] for r in monthly[-3:]) for k in ('revenue','cost','expense','profit')}
    rng=random.Random(seed); values=[]
    # Demand change is independent of price effect. Cost is variable unit cost; expense is fixed operating expense.
    volume=max(0,1+demand/100+elasticity*price/100)
    for _ in range(trials):
        v=max(0,volume+rng.gauss(0,volatility/100))
        values.append(base['revenue']*(1+price/100)*v-base['cost']*(1+cost/100)*v-base['expense']*(1+expense/100))
    values.sort()
    def pct(p):return round(values[round((len(values)-1)*p)],precision)
    med=pct(.5)
    # Actual empirical distribution, not a fitted or decorative probability curve.
    lo,hi=values[0],values[-1]
    if hi==lo:
        histogram=[{'low':round(lo,precision),'high':round(hi,precision),'count':trials}]
    else:
        n=24; width=(hi-lo)/n; counts=[0]*n
        for v in values: counts[min(n-1,int((v-lo)/width))]+=1
        histogram=[{'low':round(lo+i*width,precision),'high':round(lo+(i+1)*width,precision),'count':count} for i,count in enumerate(counts)]
    return {'histogram':histogram,'baseline':round(base['profit'],precision),'baseline_revenue':round(base['revenue'],precision),'baseline_cost':round(base['cost'],precision),'baseline_expense':round(base['expense'],precision),'p10':pct(.1),'median':med,'p90':pct(.9),'loss_probability':round(100*sum(v<0 for v in values)/trials,2),'improvement_probability':round(100*sum(v>base['profit'] for v in values)/trials,2),'delta':round(med-base['profit'],precision),'volume_factor':round(volume,3),'seed':seed,'trials':trials,'assumptions':{'price':price,'demand':demand,'cost':cost,'expense':expense,'elasticity':elasticity,'volatility':volatility},'qualification':'Illustrative one-month scenario using recent three-month average and user-specified elasticity/noise. Not a causal estimate.'}

def risks(summary,currency=None):
    t=summary['totals']; m=summary['monthly']; result=[]
    if not m:return []
    if t['profit']<0: result.append({'level':'high','title':'Operating loss','evidence':f"Operating profit {currencies.money(currency,t['profit']) if currency else format(t['profit'],',.2f')}",'action':'Review direct and operating costs.'})
    if t['margin'] is not None and t['margin']<10:result.append({'level':'medium','title':'Thin operating margin','evidence':f"Margin {t['margin']}% (illustrative 10% threshold)",'action':'Inspect unit economics and expense categories.'})
    if len(m)>1 and m[-2]['revenue']>0 and m[-1]['revenue']<m[-2]['revenue']*.85:result.append({'level':'medium','title':'Revenue decline','evidence':'Latest month revenue fell over 15% versus prior month','action':'Investigate seasonality and customer demand.'})
    if t['revenue'] and summary['products']:
        p=max(summary['products'],key=lambda x:x['revenue']); share=p['revenue']/t['revenue']
        if share>.5:result.append({'level':'medium','title':'Product concentration','evidence':f"{p['product']} accounts for {share:.0%} of revenue",'action':'Evaluate exposure before expanding this revenue stream.'})
    if not result:result.append({'level':'info','title':'No rule-based flags','evidence':'Current data did not trigger configured rules','action':'Review assumptions and monitor future periods; this is not a risk guarantee.'})
    return result

def twin_snapshot(summary, as_of=None,precision=2):
    """Historical recorded state, excluding observations after as_of."""
    months=[m for m in summary['monthly'] if as_of is None or m['month']<=as_of]
    if not months: raise ValueError('No recorded months at or before that date')
    current=months[-1]
    recent=months[-3:]
    baseline={k:round(statistics.mean(m[k] for m in recent),precision) for k in ('revenue','cost','expense','profit','quantity')}
    totals={k:round(sum(m[k] for m in months),precision) for k in ('revenue','cost','expense','profit','quantity')}
    totals['margin']=round(100*totals['profit']/totals['revenue'],2) if totals['revenue'] else None
    return {'month':current['month'],'snapshot':current,'baseline':baseline,'history_totals':totals,'months_used':len(recent),'months_recorded':len(months),'qualification':'Relationships are accounting and model dependencies, not empirically proven causal effects.'}

def council_review(summary, scenario_result, currency):
    """Five deterministic analytical perspectives backed by computed evidence."""
    t=summary['totals']; m=summary['monthly']; baseline=twin_snapshot(summary,precision=currencies.digits(currency))['baseline']
    fmt=lambda v:currencies.money(currency,v)
    result=scenario_result; p=max(summary['products'],key=lambda x:x['profit']) if summary['products'] else None
    flags=risks(summary,currency)
    delta=result['delta']
    return {
        'mode':'Deterministic analytical council',
        'agents':[
            {'name':'ORION','role':'Executive strategy','evidence':f"Scenario median {fmt(result['median'])}; baseline {fmt(result['baseline'])}; change {fmt(delta)}.",'interpretation':'Consider a controlled test only if assumptions are reasonable.' if delta>0 else 'Revise the scenario assumptions before testing.'},
            {'name':'ATLAS','role':'Financial analysis','evidence':f"Recorded profit {fmt(t['profit'])}; margin {t['margin']}%." if t['margin'] is not None else f"Recorded profit {fmt(t['profit'])}; margin undefined because revenue is zero.",'interpretation':'Assess revenue, direct cost and operating expenses together.'},
            {'name':'NOVA','role':'Growth analysis','evidence':f"Highest recorded product profit: {p['product']}, {fmt(p['profit'])}." if p else 'No product data.','interpretation':'Use actual product-level demand and margins to validate growth assumptions.'},
            {'name':'VIGIL','role':'Risk analysis','evidence':f"Conditional loss probability {result['loss_probability']}%; P10 {fmt(result['p10'])}. "+' '.join(f['title'] for f in flags),'interpretation':'Stress-test assumptions; probabilities are conditional on the model.'},
            {'name':'NEXUS','role':'Operations analysis','evidence':f"Recent monthly direct cost {fmt(baseline['cost'])}; operating expenses {fmt(baseline['expense'])}.",'interpretation':'Check whether unit costs and operating capacity can support the scenario.'}
        ],
        'scenario':{k:result[k] for k in ('baseline','p10','median','p90','delta','loss_probability','improvement_probability','trials','assumptions','qualification')},
        'synthesis':'The five perspectives share the same recorded evidence. Compare the downside and median with the baseline, then validate assumptions against observed outcomes.',
        'qualification':'Rule-based perspectives, not independent trained or autonomous agents. No real-world action is taken.'
    }
