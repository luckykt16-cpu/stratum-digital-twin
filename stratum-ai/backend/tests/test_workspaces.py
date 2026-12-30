from contextlib import closing
import base64, os, tempfile, unittest, json, sqlite3
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,STRATUM_LEGACY_LOCAL="1",STRATUM_DB=tmp+'/pilot.sqlite3',STRATUM_DEMO='0',STRATUM_TOKEN='',STRATUM_DATABASE_URL='',STRATUM_WORKSPACES=''))
        self.client=self.enterContext(TestClient(app))
    def payload(self,day='2026-01-01',revenue=100,currency='INR',append=True):
        text=f'date,product,quantity,revenue,cost,expense\n{day},Coffee,2,{revenue},20,10\n'
        return dict(filename='records.csv',content=base64.b64encode(text.encode()).decode(),name='Actual business',currency=currency,confirm_replace=True,append=append)
    def test_empty(self):
        r=self.client.get('/api/v1/overview').json()
        self.assertEqual(r['business']['source'],'Awaiting records')
        self.assertEqual(r['monthly'],[])
        self.assertEqual(self.client.post('/api/v1/scenario',json={}).status_code,409)
    def test_profile_append_and_duplicates(self):
        self.assertEqual(self.client.post('/api/v1/profile',json={'name':'Our company','currency':'INR'}).status_code,200)
        self.assertEqual(self.client.post('/api/v1/import',json=self.payload()).status_code,200)
        self.assertEqual(self.client.post('/api/v1/import',json=self.payload()).status_code,400)
        self.assertEqual(self.client.post('/api/v1/import',json=self.payload('2026-02-01',200)).status_code,200)
        self.assertEqual(self.client.post('/api/v1/import',json=self.payload('2026-03-01',200,'USD')).status_code,400)
        self.assertEqual(self.client.get('/api/v1/overview').json()['totals']['profit'],240)
        self.assertEqual(len(self.client.get('/api/v1/overview').json()['monthly']),2)
    def test_no_seed_even_with_legacy_setting(self):
        with patch.dict(os.environ,STRATUM_DEMO='1'):
            r=self.client.get('/api/v1/overview').json()
            self.assertEqual(r['monthly'],[])
            self.assertEqual(r['business']['source'],'Awaiting records')
            self.assertEqual(self.client.post('/api/v1/demo').status_code,404)
    def test_old_demo_is_archived_and_real_records_preserved(self):
        # Seed a legacy record directly in a temporary database to exercise migration only.
        self.client.get('/api/v1/overview')
        with closing(sqlite3.connect(os.environ['STRATUM_DB'])) as c, c:
            c.execute("UPDATE business SET name='Legacy sample',source='Synthetic demo'")
            c.execute("INSERT INTO transactions(day,product,quantity,revenue,cost,expense) VALUES('2026-01-01','Fixture',1,10000,2000,1000)")
            c.execute("INSERT INTO decisions(label,result) VALUES('Old sample decision','{}')")
            c.execute("INSERT INTO documents(title,content) VALUES('Real policy','Operator-owned content')")
        r=self.client.get('/api/v1/overview').json()
        self.assertEqual(r['monthly'],[])
        self.assertEqual(self.client.get('/api/v1/history').json(),[])
        self.assertEqual(self.client.get('/api/v1/knowledge/documents').json()[0]['title'],'Real policy')
        with closing(sqlite3.connect(os.environ['STRATUM_DB'])) as c, c:
            archive=json.loads(c.execute('SELECT payload FROM retired_sample_data').fetchone()[0])
            self.assertEqual(len(archive['transactions']),1)
            self.assertEqual(len(archive['decisions']),1)
        self.assertEqual(self.client.post('/api/v1/import',json=self.payload()).status_code,200)
        self.assertEqual(self.client.get('/api/v1/overview').json()['totals']['profit'],70)
        self.assertEqual(self.client.post('/api/v1/demo').status_code,404)
        self.assertEqual(self.client.get('/api/v1/overview').json()['totals']['profit'],70)
    def test_no_sample_controls_or_sample_amounts(self):
        html=self.client.get('/').text
        for old in ('try-demo','demo-doc','Restore demo','sample.csv'):
            self.assertNotIn(old,html)
        self.assertEqual(self.client.get('/assets/sample.csv').status_code,404)
        self.assertEqual(self.client.get('/assets/import-template.csv').text.strip(),'date,product,quantity,revenue,cost,expense,currency')
        self.assertEqual(self.client.post('/api/v1/operations',json={}).status_code,422)
    def test_isolation(self):
        with patch.dict(os.environ,STRATUM_WORKSPACES=json.dumps({'alpha':'a'*40,'beta':'b'*40})):
            a={'Authorization':'Bearer '+'a'*40};b={'Authorization':'Bearer '+'b'*40}
            self.assertEqual(self.client.get('/api/v1/overview').status_code,401)
            self.assertEqual(self.client.post('/api/v1/import',headers=a,json=self.payload()).status_code,200)
            self.client.post('/api/v1/knowledge/documents',headers=a,json={'title':'Policy','content':'Private data.'})
            self.client.post('/api/v1/scenario',headers=a,json={'save':True})
            self.assertEqual(self.client.get('/api/v1/overview',headers=b).json()['monthly'],[])
            self.assertEqual(self.client.get('/api/v1/history',headers=b).json(),[])
            self.assertEqual(self.client.get('/api/v1/knowledge/documents',headers=b).json(),[])
            self.assertEqual(len(self.client.get('/api/v1/history',headers=a).json()),1)
    def test_hosted_database_fails_closed(self):
        with patch.dict(os.environ,STRATUM_DATABASE_URL='postgresql://invalid'):
            self.assertEqual(self.client.get('/api/v1/overview').status_code,401)
    def test_operations(self):
        body=dict(arrivals_per_hour=35,service_minutes=6,staff=2,hours=8)
        a=self.client.post('/api/v1/operations',json=body).json()
        b=self.client.post('/api/v1/operations',json={**body,'staff':5}).json()
        self.assertEqual(a,self.client.post('/api/v1/operations',json=body).json())
        self.assertEqual(a['arrivals'],a['completed']+a['backlog'])
        self.assertLess(b['mean_wait'],a['mean_wait'])
        self.assertLessEqual(a['utilization'],100)
        self.assertEqual(a['hourly'][-1]['arrivals'],a['arrivals'])
        self.assertEqual(a['hourly'][-1]['waiting']+a['hourly'][-1]['in_service'],a['backlog'])
