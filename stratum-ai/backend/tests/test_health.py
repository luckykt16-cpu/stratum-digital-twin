import base64, io, os, tempfile, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from openpyxl import Workbook
from app.main import app
from fixtures import fixture_rows, load_fixture
from app import engine

class ProductTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,STRATUM_LEGACY_LOCAL="1"))
        self.temp=tempfile.TemporaryDirectory()
        os.environ['STRATUM_DB']=self.temp.name+'/test.sqlite'
        os.environ.pop('STRATUM_TOKEN',None)
        load_fixture()
        self.client=TestClient(app)
    def tearDown(self):
        self.client.close(); self.temp.cleanup()
    def test_health(self):
        self.assertEqual(self.client.get('/health').json(),{'status':'ok','service':'stratum-ai'})
    def test_dashboard_assets(self):
        self.assertIn('STRATUM',self.client.get('/').text)
        self.assertEqual(self.client.get('/assets/app.js').status_code,200)
    def test_imported_fixture_metrics(self):
        r=self.client.get('/api/v1/overview').json()
        self.assertEqual(len(r['monthly']),12)
        t=r['totals'];self.assertAlmostEqual(t['profit'],t['revenue']-t['cost']-t['expense'],places=2)
        self.assertEqual(r['business']['source'],'Imported data')
    def test_exact_money(self):
        s=engine.summarize([('2026-01-01','A',2,10001,4000,1000)])
        self.assertEqual(s['totals']['profit'],50.01)
        self.assertEqual(engine.cents('1.005'),101)
    def test_import_preview_and_commit(self):
        payload={'filename':'a.csv','content':base64.b64encode(b'date,product,quantity,revenue,cost,expense\n2026-01-01,A,2,100,30,20\nbad,B,0,1,1,1').decode(),'name':'Test','currency':'INR','confirm_replace':False}
        r=self.client.post('/api/v1/import',json=payload).json();self.assertEqual((r['accepted'],r['rejected'],r['saved']),(1,1,False))
        self.assertEqual(self.client.get('/api/v1/overview').json()['business']['name'],'Test fixture business')
        payload['confirm_replace']=True
        self.assertTrue(self.client.post('/api/v1/import',json=payload).json()['saved'])
        self.assertEqual(self.client.get('/api/v1/overview').json()['totals']['profit'],50)
    def test_xlsx(self):
        w=Workbook();w.active.append(list(engine.FIELDS));w.active.append(['2026-01-01','A',1,10,4,1]);f=io.BytesIO();w.save(f)
        self.assertEqual(engine.parse_upload(f.getvalue(),'a.xlsx')[0][0][3],1000)
    def test_invalid_csv(self):
        with self.assertRaises(ValueError):engine.parse_upload(b'a,b\n1,2','a.csv')
    def test_forecast(self):
        for metric in ('revenue','quantity','expense'):
            r=self.client.get('/api/v1/forecast',params={'metric':metric}).json()
            self.assertEqual(len(r['points']),3)
            self.assertLessEqual(r['mae'],r['naive_mae'])
            for p in r['points']:self.assertLessEqual(p['low'],p['estimate']);self.assertLessEqual(p['estimate'],p['high'])
    def test_gap_forecast(self):
        with self.assertRaises(ValueError):engine.forecast([{'month':m,'revenue':1} for m in ('2026-01','2026-03','2026-04','2026-05')])
    def test_simulation_reproducible(self):
        m=engine.summarize(fixture_rows())['monthly'];a=engine.scenario(m,price=10);b=engine.scenario(m,price=10)
        self.assertEqual(a,b);self.assertLessEqual(a['p10'],a['median']);self.assertLessEqual(a['median'],a['p90'])
        z=engine.scenario(m,volatility=0);self.assertEqual(z['median'],z['baseline'])
    def test_empirical_histogram(self):
        for vol in (0,10):
            r=self.client.post('/api/v1/scenario',json={'volatility':vol,'trials':100}).json()
            self.assertEqual(sum(b['count'] for b in r['histogram']),100)
            self.assertEqual(len(r['histogram']),1 if vol==0 else 24)
            self.assertTrue(all(b['low']<=b['high'] and b['count']>=0 for b in r['histogram']))
    def test_historical_twin(self):
        s=self.client.get('/api/v1/overview').json()
        r=self.client.get('/api/v1/twin',params={'as_of':'2026-03'}).json()
        self.assertEqual((r['month'],r['months_recorded'],r['months_used']),('2026-03',3,3))
        self.assertAlmostEqual(r['history_totals']['revenue'],sum(m['revenue'] for m in s['monthly'][:3]),places=2)
        self.assertAlmostEqual(r['baseline']['revenue'],sum(m['revenue'] for m in s['monthly'][:3])/3,places=2)
        self.assertEqual(self.client.get('/api/v1/twin?as_of=invalid').status_code,422)
        self.assertEqual(self.client.get('/api/v1/twin?as_of=2025-01').status_code,400)
    def test_comparison_is_read_only(self):
        strategies=[{'label':'Growth','demand':10,'save':True,'trials':100},{'label':'Shock','demand':-25,'trials':100}]
        response=self.client.post('/api/v1/compare',json={'strategies':strategies})
        self.assertEqual(response.status_code,200)
        a,b=response.json()['strategies']
        self.assertEqual([a['label'],b['label']],['Growth','Shock'])
        self.assertEqual(a['result']['baseline'],b['result']['baseline'])
        self.assertGreater(a['result']['median'],b['result']['median'])
        self.assertEqual(sum(x['count'] for x in b['result']['histogram']),100)
        self.assertEqual(self.client.get('/api/v1/history').json(),[])
        self.assertEqual(self.client.post('/api/v1/compare',json={'strategies':[strategies[0]]*2}).status_code,400)
        self.assertEqual(self.client.post('/api/v1/compare',json={'strategies':[]}).status_code,422)
    def test_council_evidence(self):
        scenario={'price':5,'label':'Growth','save':True}
        review=self.client.post('/api/v1/council',json={'scenario':scenario}).json()
        expected=self.client.post('/api/v1/scenario',json={**scenario,'save':False}).json()
        self.assertEqual([a['name'] for a in review['agents']],['ORION','ATLAS','NOVA','VIGIL','NEXUS'])
        self.assertTrue(all(a['evidence'] and a['interpretation'] for a in review['agents']))
        self.assertEqual(review['scenario']['median'],expected['median'])
        self.assertEqual(self.client.get('/api/v1/history').json(),[])
    def test_council_ollama_fallback(self):
        with patch('app.main.httpx.post',side_effect=RuntimeError('offline')):
            r=self.client.post('/api/v1/council',json={'local_ai':True}).json()
        self.assertIn('unavailable',r['mode'])
        self.assertEqual(len(r['agents']),5)
        self.assertNotIn('ai_narrative',r)
    def test_scenario_history(self):
        self.assertEqual(self.client.post('/api/v1/scenario',json={'price':300}).status_code,422)
        r=self.client.post('/api/v1/scenario',json={'save':True,'label':'Test'}).json();self.assertIn('id',r)
        self.assertEqual(self.client.get('/api/v1/history').json()[0]['label'],'Test')
        load_fixture()
        self.assertEqual(self.client.get('/api/v1/history').json(),[])
    def test_risk_and_copilot(self):
        self.assertTrue(self.client.get('/api/v1/overview').json()['risks'])
        r=self.client.post('/api/v1/copilot',json={'question':'profit'}).json();self.assertIn('operating profit',r['answer']);self.assertEqual(r['mode'],'deterministic')
    def test_report(self):
        r=self.client.get('/api/v1/report');self.assertEqual(r.status_code,200);self.assertIn('qualification',r.json())
    def test_token(self):
        os.environ['STRATUM_TOKEN']='test-secret'
        self.assertEqual(self.client.get('/api/v1/overview').status_code,401)
        self.assertEqual(self.client.get('/api/v1/overview',headers={'Authorization':'Bearer test-secret'}).status_code,200)
    def test_cross_origin(self):
        self.assertEqual(self.client.post('/api/v1/profile',json={'name':'test','currency':'USD'},headers={'Origin':'https://other.invalid'}).status_code,403)
if __name__=='__main__':unittest.main()
