"""Proactive intelligence uses only isolated fixtures and committed records."""
import base64
import os
import tempfile
import unittest
from datetime import date
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.proactive import report
from fixtures import verified_signup

TODAY = date(2025, 8, 15)
SCALE = 10000


def record(month, product, revenue, cost, expense):
    return (month+'-01', product, 1, *(round(v*SCALE) for v in (revenue,cost,expense)))


class SignalTests(unittest.TestCase):
    def calculate(self, rows, currency='INR'):
        return report(rows, SCALE, currency, TODAY)

    def test_empty_and_no_completed_month(self):
        empty = self.calculate([])
        self.assertIsNone(empty['current'])
        self.assertIsNone(empty['health'])
        result = self.calculate([record('2025-08','A',200,30,10),record('2026-02','A',90,3,1)])
        self.assertEqual(result['excluded_rows'],2)
        self.assertEqual(result['status'],'not_enough_data')
        self.assertEqual(result['alerts'],[])

    def test_missing_consecutive_month(self):
        r = self.calculate([record('2025-05','A',100,30,10),record('2025-07','A',110,40,10)])
        self.assertEqual(r['month'],'2025-07')
        self.assertEqual(r['previous_month'],'2025-06')
        self.assertIsNone(r['bridge'])
        self.assertIsNone(r['health'])
        self.assertFalse(r['anomaly_ready'])

    def test_bridge_contributors_and_exclusion(self):
        rows = [record('2025-06','Coffee',100,35,10),record('2025-06','Cake',50,15,5),
                record('2025-07','Coffee',90,50,15),record('2025-07','Tea',10,5,2),
                record('2025-08','Coffee',999,0,0)]
        r = self.calculate(rows)
        self.assertEqual(r,self.calculate(list(reversed(rows))))
        self.assertEqual(r['excluded_rows'],1)
        self.assertEqual(r['bridge'],dict(previous_profit=85,revenue=-50,direct_cost=-5,expense=-2,current_profit=28,profit_change=-57))
        self.assertEqual(sum(i['change'] for i in r['contributors']),-57)
        self.assertFalse(next(i for i in r['contributors'] if i['product']=='Tea')['recorded_previous'])
        self.assertFalse(next(i for i in r['contributors'] if i['product']=='Cake')['recorded_current'])
        self.assertEqual(r['alerts'][0]['severity'],'high')
        self.assertEqual(r['currency'],'INR')

    def test_other_products_reconcile(self):
        rows = [record('2025-06',str(i),100,30,10) for i in range(10)]
        rows += [record('2025-07',str(i),100+i,30,10) for i in range(10)]
        r=self.calculate(rows)
        self.assertEqual(len(r['contributors']),7)
        self.assertTrue(r['contributors'][-1]['other'])
        self.assertEqual(sum(i['change'] for i in r['contributors']),45)

    def test_six_month_baseline(self):
        stable=[record(f'2025-{m:02d}','A',100,30,10) for m in range(1,7)]
        r=self.calculate(stable+[record('2025-07','A',100,30,10)])
        self.assertTrue(r['anomaly_ready'])
        self.assertEqual(r['alerts'],[])
        self.assertEqual(r['health']['score'],100)
        r=self.calculate(stable+[record('2025-07','A',50,90,10)])
        self.assertTrue(any(a.get('anomaly') for a in r['alerts']))
        self.assertEqual(r['health']['score'],0)
        self.assertTrue(any(a['title']=='Operating loss recorded' for a in r['alerts']))
        self.assertFalse(self.calculate(stable[1:]+[record('2025-07','A',50,90,10)])['anomaly_ready'])

    def test_zero_baseline_and_currency_precision(self):
        r=self.calculate([record('2025-06','A',0,0,0),record('2025-07','A',10.123,3.001,2.001)],'KWD')
        self.assertIsNone(r['health'])
        self.assertIsNone(r['comparison']['percent']['revenue'])
        self.assertEqual(r['current']['profit'],5.121)
        self.assertEqual(r['bridge']['profit_change'],5.121)
        self.assertTrue(any(a['metric']=='cost' and a['severity']=='info' for a in r['alerts']))
        j=self.calculate([record('2025-07','A',100,30,10)],'JPY')
        self.assertEqual(j['current']['profit'],60)

    def test_year_boundary(self):
        r=report([record('2024-12','A',100,30,10),record('2025-01','A',200,50,10)],SCALE,'INR',date(2025,2,1))
        self.assertEqual(r['previous_month'],'2024-12')
        self.assertEqual(r['bridge']['profit_change'],80)


class SignalApiTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,STRATUM_DB=tmp+'/proactive.db',STRATUM_LEGACY_LOCAL='',
            STRATUM_TOKEN='',STRATUM_DATABASE_URL='',STRATUM_WORKSPACES='',RENDER='',STRATUM_COOKIE_SECURE=''))
        self.a=self.enterContext(TestClient(app))
        self.b=self.enterContext(TestClient(app))

    def test_auto_after_import_preview_isolation_and_saved_rows(self):
        self.assertEqual(self.a.get('/api/v1/overview').status_code,401)
        for client,email in [(self.a,'pulse-a@example.invalid'),(self.b,'pulse-b@example.invalid')]:
            self.assertEqual(verified_signup(client,{'email':email,'password':'fixture-only-password'}).status_code,200)
        initial=self.a.get('/api/v1/overview').json()
        self.assertIsNone(initial['proactive']['current'])
        raw='date,product,quantity,revenue,cost,expense,currency\n2024-05-01,Coffee,1,1000,300,100,INR\n2024-06-01,Coffee,1,600,420,100,INR\n'
        payload=dict(filename='records.csv',content=base64.b64encode(raw.encode()).decode(),name='Fixture',currency='INR',confirm_replace=False)
        self.assertEqual(self.a.post('/api/v1/import',json=payload).status_code,200)
        self.assertEqual(self.a.get('/api/v1/overview').json()['source_rows'],[])
        self.assertEqual(self.a.post('/api/v1/import',json={**payload,'confirm_replace':True}).status_code,200)
        first=self.a.get('/api/v1/overview').json()
        self.assertEqual(first['proactive']['bridge']['profit_change'],-520)
        self.assertEqual(first['proactive']['currency'],'INR')
        self.assertTrue(first['proactive']['alerts'])
        self.assertEqual(first,self.a.get('/api/v1/overview').json())
        self.assertIsNone(self.b.get('/api/v1/overview').json()['proactive']['current'])
        raw2='date,product,quantity,revenue,cost,expense,currency\n2024-07-01,Coffee,1,900,300,100,INR\n'
        self.assertEqual(self.a.post('/api/v1/import',json={**payload,'confirm_replace':True,'append':True,'content':base64.b64encode(raw2.encode()).decode()}).status_code,200)
        second=self.a.get('/api/v1/overview').json()
        self.assertEqual(second['proactive']['month'],'2024-07')
        self.assertEqual(len(second['source_rows']),3)
        self.assertEqual(second['source_rows'][:2],first['source_rows'])
        self.assertEqual(second,self.a.get('/api/v1/overview').json())
        self.assertEqual(self.a.post('/api/v1/auth/logout').status_code,200)
        self.assertEqual(self.a.post('/api/v1/auth/login',json={'email':'pulse-a@example.invalid','password':'fixture-only-password'}).status_code,200)
        self.assertEqual(second,self.a.get('/api/v1/overview').json())
