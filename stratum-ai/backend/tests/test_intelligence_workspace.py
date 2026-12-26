import base64, os, tempfile, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from fixtures import verified_signup

class IntelligenceWorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,STRATUM_DB=tmp+'/test.sqlite3',STRATUM_LEGACY_LOCAL='',STRATUM_TOKEN='',STRATUM_DATABASE_URL='',STRATUM_WORKSPACES='',STRATUM_COOKIE_SECURE='',RENDER=''))
        self.client=self.enterContext(TestClient(app))
        self.credentials={'email':'test@example.invalid','password':'temporary-test-password'}
        self.assertEqual(verified_signup(self.client,self.credentials).status_code,200)
    def seed(self):
        raw=b'date,product,quantity,revenue,cost,expense,currency\n2026-01-01,A,10,1000,400,100,INR\n2026-02-01,B,20,2000,600,200,INR\n2026-03-01,A,30,3000,1000,300,INR\n2026-04-01,B,40,4000,1500,400,INR\n'
        payload={'name':'Test business','currency':'','filename':'records.csv','content':base64.b64encode(raw).decode(),'confirm_replace':True}
        self.assertEqual(self.client.post('/api/v1/import',json=payload).status_code,200)
    def get(self,cutoff=None):
        r=self.client.get('/api/v1/intelligence-workspace',params={'as_of':cutoff} if cutoff else {})
        self.assertEqual(r.status_code,200);return r.json()
    def test_empty_requires_user_data(self):
        r=self.get();self.assertEqual(r['rows'],0);self.assertEqual(r['components'],[]);self.assertEqual(r['agents'],[])
    def test_scope_and_forecast(self):
        self.seed();r=self.get('2026-02');self.assertEqual(r['currency'],'INR');self.assertEqual(r['rows'],2)
        self.assertEqual(r['summary']['revenue'],3000);self.assertEqual(r['summary']['profit'],1700)
        self.assertEqual(len(r['agents']),5);self.assertEqual(len(r['components']),6)
        self.assertIsNone(next(c for c in r['components'] if c['id']=='forecast')['value'])
        full=self.get();self.assertEqual(full['summary']['revenue'],10000)
        self.assertIsNotNone(next(c for c in full['components'] if c['id']=='forecast')['value'])
        self.assertEqual(self.get('2025-12')['components'],[])
        self.assertEqual(self.client.get('/api/v1/intelligence-workspace?as_of=2026-13').status_code,422)
    def test_copilot_scope_and_no_writes(self):
        self.seed();before=self.client.get('/api/v1/overview').json()
        r=self.client.post('/api/v1/analyst',json={'question':'What is my operating profit?','as_of':'2026-02'}).json()
        self.assertEqual(r['sources'][0]['values']['profit'],1700)
        self.assertEqual(r['as_of'],'2026-02')
        with patch('app.intelligence.local_chat',return_value='Review recorded cost allocation.') as model:
            r=self.client.post('/api/v1/analyst',json={'question':'What is my operating profit?','as_of':'2026-02','local_ai':True}).json()
            self.assertEqual(r['ai_narrative'],'Review recorded cost allocation.')
            self.assertEqual(model.call_args.args[1]['sources'][0]['values']['revenue'],3000)
        self.get();self.assertEqual(self.client.get('/api/v1/overview').json(),before)
        self.assertEqual(self.client.get('/api/v1/history').json(),[])
    def test_account_isolation(self):
        self.seed();self.client.post('/api/v1/auth/logout')
        self.assertEqual(self.client.get('/api/v1/intelligence-workspace').status_code,401)
        self.assertEqual(verified_signup(self.client,{'email':'other@example.invalid','password':'another-test-password'}).status_code,200)
        self.assertEqual(self.get()['rows'],0)
