import base64, os, tempfile, unittest, json
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app

class AnalystTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,STRATUM_LEGACY_LOCAL="1",STRATUM_DB=tmp+'/a.sqlite3',STRATUM_DEMO='0',STRATUM_TOKEN='',STRATUM_DATABASE_URL='',STRATUM_WORKSPACES=''))
        self.client=self.enterContext(TestClient(app))
    def seed(self,headers=None):
        raw=b'date,product,quantity,revenue,cost,expense\n2026-01-01,Coffee,10,1000,300,200\n2026-02-01,Coffee,7,700,220,180\n'
        self.assertEqual(self.client.post('/api/v1/import',headers=headers,json={'name':'Cafe','currency':'INR','filename':'data.csv','content':base64.b64encode(raw).decode(),'confirm_replace':True}).status_code,200)
    def ask(self,q,tools=None,headers=None):
        r=self.client.post('/api/v1/analyst',headers=headers,json={'question':q,'tools':tools or []})
        self.assertEqual(r.status_code,200);return r.json()
    def test_no_data_is_not_invented(self):
        r=self.ask('What is profit?')
        self.assertEqual(r['sources'],[]);self.assertIn('No business transactions',r['answer'])
    def test_accounting_reconciliation_and_month_selection(self):
        self.seed()
        r=self.ask('Why did profit decline?');v=r['sources'][0]['values']
        self.assertEqual(v['profit_change'],-200)
        self.assertEqual(v['profit_change'],sum(v[k] for k in ['revenue_effect','direct_cost_effect','expense_effect']))
        r=self.ask('Revenue 2026-01')
        self.assertEqual(r['sources'][0]['values']['revenue'],1000)
        self.assertEqual(self.ask('Revenue 2026-03')['sources'],[])
    def test_forecast_insufficient(self):
        self.seed()
        r=self.ask('Forecast revenue');self.assertEqual(r['sources'],[]);self.assertIn('four consecutive',r['answer'].lower())
    def test_scenario_tool_does_not_save(self):
        self.seed()
        r=self.ask('What if we increase prices by 5%?')
        self.assertEqual(r['sources'][0]['kind'],'simulation')
        self.assertEqual(self.client.get('/api/v1/history').json(),[])
    def test_retrieval_cites_saved_passage(self):
        self.seed();d=self.client.post('/api/v1/knowledge/documents',json={'title':'Supplier policy','content':'Supplier delivery lead time is three business days. Flag delays to purchasing.'}).json()
        r=self.ask('What is the supplier delivery lead time?')
        self.assertEqual(r['sources'][0]['kind'],'document')
        self.assertEqual(r['sources'][0]['values']['document_id'],d['id'])
        self.assertIn('three business days',r['sources'][0]['text'])
    def test_unsupported_tool_is_rejected(self):
        self.assertEqual(self.client.post('/api/v1/analyst',json={'question':'test','tools':['delete_database']}).status_code,422)
    def test_auth_workspace_boundary(self):
        with patch.dict(os.environ,STRATUM_WORKSPACES=json.dumps({'alpha':'a'*40,'beta':'b'*40})):
            a={'Authorization':'Bearer '+'a'*40};b={'Authorization':'Bearer '+'b'*40}
            self.seed(a)
            self.client.post('/api/v1/knowledge/documents',headers=a,json={'title':'Private supplier policy','content':'Supplier delivery lead time is secret.'})
            self.assertEqual(self.client.post('/api/v1/analyst',json={'question':'business profit'}).status_code,401)
            self.assertEqual(self.ask('business profit',headers=b)['sources'],[])
            self.assertEqual(self.ask('supplier delivery lead time',headers=b)['sources'],[])
            self.assertTrue(self.ask('business profit',headers=a)['sources'])
    def test_worker_asset_csp(self):
        page=self.client.get('/')
        self.assertNotIn('huggingface.co',page.headers['Content-Security-Policy'])
        self.assertIn('browser-analyst.mjs',page.text)
        w=self.client.get('/assets/webllm-worker.js')
        self.assertEqual(w.status_code,200)
        self.assertIn('wasm-unsafe-eval',w.headers['Content-Security-Policy'])
        self.assertIn('huggingface.co',w.headers['Content-Security-Policy'])
