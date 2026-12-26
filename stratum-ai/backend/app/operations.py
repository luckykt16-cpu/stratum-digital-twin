"""Seeded discrete-event queue; assumptions are supplied explicitly, never inferred."""
import heapq, random, statistics, math

def simulate(arrivals_per_hour, service_minutes, staff, hours, seed=42):
    rng=random.Random(seed)
    horizon=hours*60
    free=[0.0]*staff;heapq.heapify(free)
    now=0; jobs=[]
    while True:
        now+=rng.expovariate(arrivals_per_hour/60)
        if now>=horizon:break
        available=heapq.heappop(free)
        start=max(now,available)
        duration=rng.expovariate(1/service_minutes)
        end=start+duration
        heapq.heappush(free,end)
        jobs.append((now,start,end))
    waits=[start-arrival for arrival,start,end in jobs]
    waits.sort()
    bins=[]
    for h in range(math.ceil(hours)):
        t=min(horizon,(h+1)*60)
        bins.append({'hour':h+1,'arrivals':sum(a<t for a,s,e in jobs),
                     'completed':sum(e<=t for a,s,e in jobs),'waiting':sum(a<t<s for a,s,e in jobs),
                     'in_service':sum(s<=t<e for a,s,e in jobs)})
    busy=sum(max(0,min(end,horizon)-start) for a,start,end in jobs)
    return {'arrivals':len(jobs),'completed':sum(e<=horizon for a,s,e in jobs),'backlog':sum(e>horizon for a,s,e in jobs),
            'mean_wait':round(statistics.mean(waits),2) if waits else 0,
            'p90_wait':round(waits[math.ceil(.9*len(waits))-1],2) if waits else 0,
            'utilization':round(busy/(staff*horizon)*100,2),'hourly':bins,
            'qualification':'Illustrative single queue with Poisson arrivals, exponential service and identical workers; includes eventual waits for arrivals during the shift. No abandonment or breaks. No connection to real-time customer traffic.'}
