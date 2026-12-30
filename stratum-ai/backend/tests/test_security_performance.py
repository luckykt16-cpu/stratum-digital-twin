"""Exercise Day 2 controls against disposable SQLite workspaces."""
import io
import json
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from fastapi.testclient import TestClient
from openpyxl import Workbook

from app import accounts, engine, monitoring, store
from app.main import app
from fixtures import verified_signup


class SecurityTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, STRATUM_DB=tmp+'/test.db',
            STRATUM_DATABASE_URL='', STRATUM_LEGACY_LOCAL='', STRATUM_WORKSPACES='',
            STRATUM_TOKEN='', RENDER='', STRATUM_PUBLIC_ORIGIN='', RENDER_EXTERNAL_URL='',
            STRATUM_COOKIE_SECURE=''))
        self.client = self.enterContext(TestClient(app))
        self.credentials = dict(email='owner@example.invalid', password='test-password-only-123')

    def test_streamed_body_and_cross_site_writes(self):
        url = '/api/v1/auth/login'
        chunks = iter([b'{"password":"', b'a'*monitoring.AUTH_BYTES, b'"}'])
        response = self.client.post(url, content=chunks, headers={'Content-Type':'application/json'})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        for headers in ({'Sec-Fetch-Site':'cross-site'}, {'Origin':'null'}, {'Origin':''}):
            response = self.client.post('/api/v1/auth/logout', headers=headers)
            self.assertEqual(response.status_code, 403)

    def test_session_rotation_expiration_and_read_only_lookup(self):
        self.assertEqual(verified_signup(self.client, self.credentials).status_code, 200)
        previous = self.client.cookies.get(accounts.COOKIE)
        response = self.client.post('/api/v1/auth/login', json=self.credentials)
        self.assertEqual(response.status_code, 200)
        current = self.client.cookies.get(accounts.COOKIE)
        self.assertIsNone(accounts.session(previous))
        self.assertNotEqual(current, previous)
        with patch.object(store.Connection, 'execute', autospec=True,
                          side_effect=store.Connection.execute) as queries:
            self.assertTrue(accounts.session(current))
        self.assertEqual(len(queries.call_args_list), 1)
        self.assertTrue(queries.call_args.args[1].startswith('SELECT'))
        with accounts.registry() as c:
            c.execute('UPDATE sessions SET expires=0')
        self.assertEqual(self.client.get('/api/v1/overview').status_code, 401)

    def test_password_change_between_verification_and_issue(self):
        verified_signup(self.client, self.credentials)
        original = accounts.issue

        def reset_before_issue(*args, **kwargs):
            with accounts.registry() as c:
                c.execute('UPDATE users SET salt=?', ('a'*32,))
                c.execute('DELETE FROM sessions')
            return original(*args, **kwargs)

        with patch.object(accounts, 'issue', side_effect=reset_before_issue):
            result = self.client.post('/api/v1/auth/login', json=self.credentials)
        self.assertEqual(result.status_code, 401)
        self.assertNotIn('set-cookie', result.headers)
        self.assertEqual(self.client.get('/api/v1/overview').status_code, 401)

    def test_password_hash_capacity_and_release(self):
        with patch.object(accounts, '_hash_slots', threading.BoundedSemaphore(1)):
            with accounts._hash_slots:
                busy = self.client.post('/api/v1/auth/login', json=self.credentials)
            self.assertEqual(busy.status_code, 503)
            self.assertEqual(busy.headers['retry-after'], '1')
            self.assertEqual(self.client.post('/api/v1/auth/login', json=self.credentials).status_code, 401)

    def test_atomic_account_limit_and_expiry(self):
        email = self.credentials['email']
        with ThreadPoolExecutor(max_workers=8) as pool:
            admitted = list(pool.map(lambda i: accounts.throttle(email, str(i)), range(16)))
        self.assertEqual(sum(admitted), 8)
        response = self.client.post('/api/v1/auth/login', json=self.credentials)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers['retry-after'], '600')
        with accounts.registry() as c:
            c.execute('UPDATE auth_attempts SET expires=0')
        self.assertTrue(accounts.throttle(email, 'new'))

    def test_cost_limit_isolated_by_workspace_and_database(self):
        self.enterContext(patch.object(app.state, 'expensive_budget', monitoring.Budget(limit=1)))
        keys = {'alpha': 'a'*40, 'beta': 'b'*40}
        self.enterContext(patch.dict(os.environ, STRATUM_WORKSPACES=json.dumps(keys)))
        a = {'Authorization':'Bearer '+'a'*40}
        b = {'Authorization':'Bearer '+'b'*40}
        url = '/api/v1/ml-demand'
        self.assertEqual(self.client.get(url, headers=a).status_code, 409)
        limited = self.client.get(url, headers=a)
        self.assertEqual(limited.status_code, 429)
        self.assertIn('retry-after', limited.headers)
        self.assertEqual(self.client.get(url, headers=b).status_code, 409)
        self.assertEqual(self.client.get('/api/v1/overview', headers=a).status_code, 200)
        with patch.dict(os.environ, STRATUM_DB=os.environ['STRATUM_DB']+'.other'):
            self.assertEqual(self.client.get(url, headers=a).status_code, 409)

    def test_summary_reuse_and_invalidation(self):
        row = ('2026-01-01', 'A', 1, 10000, 0, 0)
        with patch.object(engine, 'summarize', wraps=engine.summarize) as summarize:
            store.append([row], 'First', 'USD')
            self.assertEqual(store.summary()[1]['totals']['revenue'], 1)
            store.configure('Renamed', 'USD')
            self.assertEqual(store.summary()[0]['name'], 'Renamed')
            self.assertEqual(summarize.call_count, 1)
            with self.assertRaises(ValueError):
                store.append([row], 'Duplicate', 'USD')
            self.assertEqual(store.summary()[1]['totals']['revenue'], 1)
            self.assertEqual(summarize.call_count, 1)
            store.append([('2026-02-01', *row[1:])], 'Second', 'USD')
            self.assertEqual(store.summary()[1]['totals']['revenue'], 2)
            store.replace([row], 'Replaced', 'USD', 'Imported data')
            self.assertEqual(store.summary()[1]['totals']['revenue'], 1)
            token = store.workspace.set('other')
            try:
                self.assertEqual(store.summary()[1]['monthly'], [])
            finally:
                store.workspace.reset(token)
            self.assertEqual(summarize.call_count, 4)
            with patch.object(store.time, 'monotonic', return_value=store.time.monotonic()+61):
                self.assertEqual(store.summary()[1]['totals']['revenue'], 1)
            self.assertEqual(summarize.call_count, 5)

    def test_sparse_workbook_limit(self):
        book = Workbook()
        book.active.append(list(engine.FIELDS))
        book.active['XFD20000'] = 'sparse'
        data = io.BytesIO()
        book.save(data)
        with self.assertRaisesRegex(ValueError, 'Workbook too large'):
            engine.read_upload(data.getvalue(), 'sparse.xlsx')
