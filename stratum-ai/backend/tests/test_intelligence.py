import os, tempfile, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from fixtures import fixture_rows, load_fixture
from app import intelligence, engine

class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,STRATUM_LEGACY_LOCAL="1"))
        self.temp=tempfile.TemporaryDirectory()
        os.environ['STRATUM_DB']=self.temp.name+'/test.sqlite'
        os.environ.pop('STRATUM_TOKEN',None)
        load_fixture()
        self.client=TestClient(app)
    def tearDown(self):
        self.client.close();self.temp.cleanup()

    def test_natural_scenario_and_ambiguity(self):
        r=self.client.post('/api/v1/ai/interpret',json={'text':'Increase prices by 5% and reduce unit costs by 10%'}).json()
        self.assertEqual(r['assumptions']['price'],5)
        self.assertEqual(r['assumptions']['cost'],-10)
        self.assertEqual(r['assumptions']['demand'],0)
        for q in ['Increase prices','do not increase prices by 5%','increase prices by 500%','reduce demand by 25% and do something else']:
            r=self.client.post('/api/v1/ai/interpret',json={'text':q}).json()
            self.assertIsNone(r['assumptions'])
            self.assertTrue(r['clarification'])
        self.assertEqual(self.client.get('/api/v1/history').json(),[])

    def test_local_interpret_valid_and_invalid(self):
        with patch('app.intelligence.local_chat',return_value={'changes':{'price':10},'clarification':''}):
            r=self.client.post('/api/v1/ai/interpret',json={'text':'Increase prices by 10%','local_ai':True}).json()
            self.assertEqual(r['assumptions']['price'],10)
            self.assertIn('Local LLM',r['mode'])
        with patch('app.intelligence.local_chat',return_value={'changes':{'price':900}}):
            r=self.client.post('/api/v1/ai/interpret',json={'text':'Increase prices by 10%','local_ai':True}).json()
            self.assertEqual(r['assumptions']['price'],10)
            self.assertIn('Offline',r['mode'])

    def test_ml_rolling_forecast(self):
        r=self.client.get('/api/v1/ml-demand?horizon=4').json()
        self.assertEqual(len(r['points']),4)
        self.assertGreaterEqual(r['training_rows'],7)
        self.assertEqual(r['backtest_points'],len(r['backtest']))
        self.assertLessEqual(r['mae'],r['naive_mae'])
        for p in r['points']:
            self.assertLessEqual(p['low'],p['estimate'])
            self.assertLessEqual(p['estimate'],p['high'])
        self.assertEqual(r,self.client.get('/api/v1/ml-demand?horizon=4').json())
        self.assertEqual(self.client.get('/api/v1/ml-demand?horizon=0').status_code,400)
        monthly=engine.summarize(fixture_rows())['monthly']
        with self.assertRaises(ValueError):intelligence.demand_forecast(monthly[:8],3)
        with self.assertRaises(ValueError):intelligence.demand_forecast(monthly[:4]+monthly[5:],3)

    def test_anomaly_uses_prior_data(self):
        m=[{'month':f'2026-{i:02d}',**{k:100 for k in ('quantity','revenue','cost','expense','profit')}} for i in range(1,9)]
        m[6]['revenue']=500
        r=intelligence.anomalies(m)
        self.assertEqual(r['months_checked'],2)
        item=[x for x in r['anomalies'] if x['metric']=='revenue'][0]
        self.assertEqual((item['month'],item['expected'],item['actual']),('2026-07',100,500))
        self.assertEqual(self.client.get('/api/v1/anomalies').status_code,200)

    def test_strategy_bounds_and_sort(self):
        request={'goal':'downside','fixed_price':True,'max_demand':6,'max_cost':4,'max_expense':3}
        r=self.client.post('/api/v1/ai/strategies',json=request).json()
        self.assertGreaterEqual(r['evaluated'],5)
        values=[s['result']['p10'] for s in r['strategies']]
        self.assertEqual(values,sorted(values,reverse=True))
        for s in r['strategies']:
            a=s['assumptions']; self.assertEqual(a['price'],0)
            self.assertTrue(0<=a['demand']<=6 and -4<=a['cost']<=0 and -3<=a['expense']<=0)
            self.assertEqual(sum(b['count'] for b in s['result']['histogram']),2000)
        self.assertEqual(self.client.get('/api/v1/history').json(),[])
        self.assertEqual(self.client.post('/api/v1/ai/strategies',json={'max_cost':99}).status_code,422)

    def test_llm_strategy_candidate_respects_bounds(self):
        with patch('app.intelligence.local_chat',return_value={'strategies':[{'label':'good','changes':{'demand':2,'cost':-1}},{'label':'bad','changes':{'price':5}}]}):
            r=self.client.post('/api/v1/ai/strategies',json={'fixed_price':True,'local_ai':True}).json()
        self.assertIn('1 valid local AI proposals',r['mode'])
        self.assertTrue(all(s['assumptions']['price']==0 for s in r['strategies']))

    def test_knowledge_retrieval_persistence_delete(self):
        r=self.client.post('/api/v1/knowledge/documents',json={'title':'Supplier policy','content':'Supplier delivery lead time is three business days. Orders require approval.'}).json()
        doc=r['id'];self.assertTrue(r['saved'])
        self.client.post('/api/v1/knowledge/documents',json={'title':'Office policy','content':'Parking spaces are allocated to staff.'})
        r=self.client.post('/api/v1/knowledge/ask',json={'question':'What is supplier delivery lead time?'}).json()
        self.assertEqual(r['sources'][0]['document_id'],doc)
        self.assertIn('three business days',r['answer'])
        self.assertNotIn('Parking spaces',r['answer'])
        self.assertEqual(self.client.post('/api/v1/knowledge/ask',json={'question':'quantum astronomy'}).json()['sources'],[])
        self.assertEqual(len(self.client.get('/api/v1/knowledge/documents').json()),2)
        self.assertEqual(self.client.delete(f'/api/v1/knowledge/documents/{doc}').status_code,200)
        self.assertEqual(len(self.client.get('/api/v1/knowledge/documents').json()),1)
        self.assertEqual(self.client.delete(f'/api/v1/knowledge/documents/{doc}').status_code,404)

    def test_rag_local_and_citation_fallback(self):
        self.client.post('/api/v1/knowledge/documents',json={'title':'Supplier policy','content':'Delivery lead time is three days.'})
        q={'question':'Delivery lead time?','local_ai':True}
        with patch('app.intelligence.local_chat',return_value='Delivery is three days [1].'):
            r=self.client.post('/api/v1/knowledge/ask',json=q).json()
            self.assertIn('Local LLM',r['mode'])
        with patch('app.intelligence.local_chat',return_value='Delivery is three days [999].'):
            r=self.client.post('/api/v1/knowledge/ask',json=q).json()
            self.assertIn('Offline retrieval',r['mode'])
            self.assertIn('three days',r['answer'])

    def test_independent_role_calls_and_synthesis(self):
        with patch('app.intelligence.local_chat',side_effect=['Role '+str(i) for i in range(5)]+['Synthesis']) as model:
            r=self.client.post('/api/v1/council',json={'local_ai':True}).json()
        self.assertEqual(model.call_count,6)
        self.assertEqual(r['ai_reviews_completed'],5)
        self.assertEqual(r['ai_narrative'],'Synthesis')
        self.assertEqual(len({a['ai_review'] for a in r['agents']}),5)
        self.assertEqual(len({call.args[0] for call in model.call_args_list[:5]}),5)
        self.assertTrue(all(a['evidence'] for a in r['agents']))

    def test_status_and_new_routes_require_token(self):
        with patch('app.intelligence.httpx.get',side_effect=RuntimeError('offline')):
            r=self.client.get('/api/v1/ai/status').json()
            self.assertFalse(r['ready'])
        os.environ['STRATUM_TOKEN']='secret'
        self.assertEqual(self.client.get('/api/v1/knowledge/documents').status_code,401)
        self.assertEqual(self.client.post('/api/v1/ai/interpret',json={'text':'increase prices by 5%'}).status_code,401)
        self.assertEqual(self.client.delete('/api/v1/knowledge/documents/1').status_code,401)

if __name__=='__main__':unittest.main()
