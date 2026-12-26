"""Tests for empty Business Pulse onboarding and explicit CSV import."""
import base64, csv, io, os, secrets, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from fixtures import verified_signup
from app import engine, store

class PulseTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,STRATUM_DB=tmp+'/test.db',STRATUM_LEGACY_LOCAL='',STRATUM_TOKEN='',STRATUM_DATABASE_URL='',STRATUM_WORKSPACES='',RENDER='',STRATUM_COOKIE_SECURE=''))
        self.client=self.enterContext(TestClient(app))
        self.creds={'email':'check@example.invalid','password':secrets.token_urlsafe(24)}
        self.assertEqual(verified_signup(self.client,self.creds).status_code,200)
    def test_prism_only(self):
        self.client.post('/api/v1/auth/logout')
        page=self.client.get('/?review=1')
        self.assertEqual(page.status_code,200)
        self.assertEqual(page.content,self.client.get('/').content)
        for element in ('login-art','welcome-art','main-art','upload-start'):
            self.assertIn(f'id="{element}"',page.text)
        self.assertNotIn('id="tour"',page.text)
        self.assertNotIn('v6-design',self.client.get('/assets/pulse.js').text)
        self.assertNotIn('sample-start',page.text)
        self.assertNotIn('sample-pulse.json',self.client.get('/assets/pulse.js').text)
        self.assertEqual(self.client.get('/assets/sample-pulse.json').status_code,404)
        self.assertEqual(self.client.get('/api/v1/overview').status_code,401)
    def test_import_and_returning_account(self):
        before=self.client.get('/api/v1/overview').json()
        rows=[(f'2026-{month:02d}-01',f'Test product {product}',10,1000,400,100) for month in range(1,13) for product in range(1,6)]
        self.assertEqual(before['monthly'],[])
        self.assertEqual(before['totals']['revenue'],0)
        self.assertEqual(before,self.client.get('/api/v1/overview').json())
        self.assertEqual(before['source_rows'],[])
        f=io.StringIO();writer=csv.writer(f);writer.writerow([*engine.FIELDS,'currency'])
        writer.writerows([*r,'INR'] for r in rows)
        payload=dict(name=before['business']['name'],filename='explicit-test-import.csv',currency='',content=base64.b64encode(f.getvalue().encode()).decode(),append=True)
        preview=self.client.post('/api/v1/import',json=payload).json()
        self.assertEqual((preview['currency'],preview['accepted'],preview['rejected']),('INR',60,0))
        self.assertEqual(preview['columns'],[*engine.FIELDS,'currency'])
        self.assertEqual(self.client.get('/api/v1/overview').json(),before)
        self.assertTrue(self.client.post('/api/v1/import',json={**payload,'confirm_replace':True}).json()['saved'])
        saved=self.client.get('/api/v1/overview').json()
        self.assertEqual(saved['totals']['profit'],30000)
        self.assertEqual(saved['totals']['revenue'],60000)
        self.assertEqual(len(saved['source_rows']),60)
        self.assertEqual(saved['money_scale'],store.MONEY_SCALE)
        self.client.post('/api/v1/auth/logout')
        self.assertEqual(self.client.get('/api/v1/overview').status_code,401)
        self.assertEqual(self.client.post('/api/v1/auth/login',json=self.creds).status_code,200)
        self.assertEqual(self.client.get('/api/v1/overview').json(),saved)
        self.assertEqual(self.client.get('/api/v1/history').json(),[])
    def test_ambiguous_currency_and_missing_header(self):
        raw=b'date,product,quantity,revenue,cost,expense\n2026-01-01,A,2,30,5,2\n'
        with self.assertRaisesRegex(ValueError,'currency'):engine.parse_upload_currency(raw,'a.csv','')
        with self.assertRaisesRegex(ValueError,'Missing columns: cost'):engine.parse_upload_currency(raw.replace(b'cost',b'other'),'a.csv','INR')
        with self.assertRaisesRegex(ValueError,'Duplicate'):engine.parse_upload_currency(raw.replace(b'cost',b'revenue'),'a.csv','INR')
