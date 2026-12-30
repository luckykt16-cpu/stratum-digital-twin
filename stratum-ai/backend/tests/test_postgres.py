"""Opt-in integration test on a disposable PostgreSQL database."""
import os, unittest, secrets, json, base64
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app

@unittest.skipUnless(os.getenv('STRATUM_TEST_POSTGRES_URL'),'Requires disposable PostgreSQL test database')
class PostgresTests(unittest.TestCase):
    def test_hosted_workspaces(self):
        import psycopg
        from psycopg import sql
        url=os.environ['STRATUM_TEST_POSTGRES_URL']
        names=['test_'+secrets.token_hex(6) for _ in range(2)]
        keys={n:secrets.token_hex(32) for n in names}
        a,b=[{'Authorization':'Bearer '+keys[n]} for n in names]
        try:
            with patch.dict(os.environ,STRATUM_DATABASE_URL=url,STRATUM_WORKSPACES=json.dumps(keys),STRATUM_DEMO='0'):
                with TestClient(app) as c:
                    self.assertEqual(c.get('/api/v1/overview',headers=a).json()['monthly'],[])
                    self.assertEqual(c.post('/api/v1/import',headers=a,json={'filename':'test.csv','content':base64.b64encode(b'date,product,quantity,revenue,cost,expense\n2026-01-01,Fixture,1,100,30,10\n').decode(),'name':'Test fixture','currency':'USD','confirm_replace':True}).status_code,200)
                    self.assertTrue(c.get('/api/v1/overview',headers=a).json()['monthly'])
                    for _ in range(2):
                        self.assertEqual(c.get('/api/v1/twin',headers=a).status_code,200)
                        self.assertEqual(c.get('/api/v1/twin',headers=b).status_code,409)
                    self.assertEqual(c.get('/api/v1/overview',headers=b).json()['monthly'],[])
                    self.assertEqual(c.post('/api/v1/scenario',headers=a,json={'save':True}).status_code,200)
                    self.assertEqual(len(c.get('/api/v1/history',headers=a).json()),1)
                    self.assertEqual(c.get('/api/v1/history',headers=b).json(),[])
        finally:
            with psycopg.connect(url) as conn:
                for n in names:
                    conn.execute(sql.SQL('DROP SCHEMA IF EXISTS {} CASCADE').format(sql.Identifier('stratum_'+n)))
