"""Synthetic fixtures used only in isolated automated tests. Never loaded by the application."""
import random
from app import store

def fixture_rows():
    rng=random.Random(17); rows=[]
    for month in range(1,13):
        for product,price,unit in [('Core subscription',89,24),('Premium subscription',149,45),('Consulting',240,90)]:
            q=round((90+month*5)*rng.uniform(.75,1.25))
            rows.append((f'2026-{month:02d}-01',product,q,q*price*100,q*unit*100,round(rng.uniform(2300,3100)*100)))
    return rows

def load_fixture():
    store.replace([(*r[:3],*(v*100 for v in r[3:])) for r in fixture_rows()],'Test fixture business','USD','Imported data')

def verified_signup(client,credentials):
    """Create a verified fixture with the delivery boundary mocked."""
    from unittest.mock import patch
    from app import identity
    with patch.object(identity,'require'),patch.object(identity,'send',return_value={'challenge':'x'*32}) as send:
        result=client.post('/api/v1/auth/register',json=credentials)
        if result.status_code!=200:return result
        pending=send.call_args.args[-1]
    with patch.object(identity,'consume',return_value=pending):
        return client.post('/api/v1/auth/verify',json=dict(target=credentials['email'],challenge='x'*32,code='000000'))
