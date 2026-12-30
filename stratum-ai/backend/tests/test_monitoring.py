"""Tests use temporary files, disposable CI services and mocked failures."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import accounts, monitoring
from app.main import app


class MonitoringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, STRATUM_DB=str(self.tmp/'test.db'),
            STRATUM_DATABASE_URL='', STRATUM_REDIS_URL='', RENDER='',
            STRATUM_PUBLIC_ORIGIN='', RENDER_EXTERNAL_URL='', STRATUM_TOKEN='',
            STRATUM_WORKSPACES='', STRATUM_LEGACY_LOCAL=''))
        self.client = self.enterContext(TestClient(app))

    def test_headers_and_unique_ids(self):
        first = self.client.get('/health', headers={'X-Request-ID':'untrusted'})
        second = self.client.get('https://testserver/health')
        self.assertNotIn('strict-transport-security', first.headers)
        self.assertIn('max-age', second.headers['strict-transport-security'])
        self.assertNotEqual(first.headers['x-request-id'], second.headers['x-request-id'])
        self.assertRegex(first.headers['x-request-id'], r'^[0-9a-f]{24}$')
        self.assertIn('camera=()', first.headers['permissions-policy'])

    def test_failure_log_excludes_inputs(self):
        with self.assertLogs(monitoring.LOG) as logs:
            r = self.client.post('/api/v1/auth/login?token=private-query',
                headers={'Authorization':'Bearer private-token'},
                json={'email':'secret@example.invalid','password':'private-password'})
        self.assertEqual(r.status_code, 401)
        line = logs.records[-1].getMessage()
        self.assertNotIn('private',line)
        self.assertNotIn('secret@',line)
        event = json.loads(line)
        self.assertEqual(event['event'],'auth_failure')
        self.assertEqual(event['route'],'/api/v1/auth/login')
        self.assertEqual(event['request_id'],r.headers['x-request-id'])
        self.assertGreaterEqual(event['duration_ms'],0)

    def test_invalid_input_and_errors_are_redacted(self):
        with self.assertLogs(monitoring.LOG) as logs:
            bad = self.client.post('/api/v1/auth/login',json={'password':'private-password'})
            with patch.object(accounts,'authenticate',side_effect=RuntimeError('private-db-url')):
                failed = self.client.post('/api/v1/auth/login',
                    json={'email':'name@example.invalid','password':'private-password'})
            self.client.get('/private-path')
        self.assertEqual((bad.status_code,failed.status_code),(422,500))
        self.assertNotIn('private',str(logs.output)+failed.text+bad.text)
        self.assertEqual(failed.headers['cache-control'],'no-store')
        self.assertIn('service_error',str(logs.output))

    def test_early_rejections_keep_headers(self):
        for headers,status in [({'Origin':'https://elsewhere.invalid'},403),
                               ({'Content-Length':'garbage'},400),({'Content-Length':'7000001'},413)]:
            r=self.client.post('/api/v1/auth/logout',headers=headers)
            self.assertEqual(r.status_code,status)
            self.assertEqual(r.headers['x-frame-options'],'DENY')

    def test_limit_preserves_liveness(self):
        with patch.object(app.state,'budget',monitoring.Budget(limit=1)):
            self.assertEqual(self.client.get('/api/v1/auth/mode').status_code,200)
            with self.assertLogs(monitoring.LOG) as logs:
                r=self.client.get('/api/v1/auth/mode',headers={'X-Forwarded-For':'192.0.2.4'})
            self.assertEqual(r.status_code,429)
            self.assertGreater(int(r.headers['retry-after']),0)
            self.assertIn('rate_limited',str(logs.output))
            self.assertEqual(self.client.get('/health').status_code,200)
            self.assertEqual(self.client.get('/api/v1/currencies').status_code,200)

    def test_default_access_log_redaction(self):
        import logging
        log = logging.getLogger('uvicorn.access')
        record = log.makeRecord(log.name, logging.INFO, 'test', 1, '%s %s %s %s %s',
            ('192.0.2.9','GET','/private?code=123456','1.1',200),None)
        self.assertTrue(log.filter(record))
        self.assertEqual(record.getMessage(),'- GET [redacted] 1.1 200')

    def test_budget_resets_and_stays_bounded(self):
        budget=monitoring.Budget(limit=1,capacity=2)
        with patch.object(monitoring.time,'monotonic',side_effect=[0,1,2,3,63]):
            self.assertEqual([budget.retry_after(k) for k in 'aab'],[0,59,0])
            self.assertEqual(budget.retry_after('c'),0)
            self.assertEqual(len(budget.clients),2)
            self.assertEqual(budget.retry_after('b'),0)

    def test_readiness_does_not_write_or_require_local_redis(self):
        self.assertEqual(self.client.get('/ready').json(),{'status':'ready'})
        self.assertFalse(list(self.tmp.iterdir()))
        with accounts.registry():pass
        files={p:p.read_bytes() for p in self.tmp.iterdir()}
        self.assertTrue(monitoring.database_ok())
        self.assertEqual({p:p.read_bytes() for p in self.tmp.iterdir()},files)

    def test_outage_is_cached_without_exposing_detail(self):
        ready=monitoring.Readiness()
        with patch.object(monitoring,'redis_ok',side_effect=RuntimeError('secret-uri')) as probe:
            with self.assertLogs(monitoring.LOG) as logs:
                for _ in range(2):
                    r=ready.check()
                    self.assertEqual(r.status_code,503)
                    self.assertEqual(json.loads(r.body),{'status':'unavailable'})
            self.assertNotIn('secret-uri',str(logs.output))
            self.assertEqual(probe.call_count,1)
        ready.until=0
        self.assertEqual(ready.check(),{'status':'ready'})

    def test_hosted_missing_dependencies(self):
        with patch.dict(os.environ,RENDER='true'):
            self.assertFalse(monitoring.database_ok())
            self.assertFalse(monitoring.redis_ok())

    @unittest.skipUnless(os.getenv('STRATUM_TEST_POSTGRES_URL') and os.getenv('TEST_REDIS_URL'),
                         'Requires disposable Postgres and Redis')
    def test_real_probes(self):
        with patch.dict(os.environ,STRATUM_DATABASE_URL=os.environ['STRATUM_TEST_POSTGRES_URL'],
                        STRATUM_REDIS_URL=os.environ['TEST_REDIS_URL'],RENDER='true'):
            self.assertTrue(monitoring.database_ok())
            self.assertTrue(monitoring.redis_ok())
