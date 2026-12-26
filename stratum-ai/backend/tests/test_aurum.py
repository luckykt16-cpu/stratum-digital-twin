"""Regression checks for the local Aurum overview and quick scenarios."""
import base64
import os
import re
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import app
from fixtures import fixture_rows, load_fixture


class AurumTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.dict(os.environ,STRATUM_LEGACY_LOCAL="1", STRATUM_DB=tmp.name+'/fixture.db', STRATUM_TOKEN=''))
        load_fixture()
        self.client = self.enterContext(TestClient(app))

    def test_bundled_dashboard(self):
        html = self.client.get('/').text
        pages = re.findall(r'<section id="([^"]+)" class="page"', html)
        self.assertEqual(len(set(pages)), 11)
        self.assertEqual(set(pages), set(re.findall('data-page="([^"]+)"', html)))
        self.assertNotRegex(html, r'(?:src|href)="https?://')
        for asset in ['aurum.css', 'aurum.js', '400Regular.woff', '700Bold.woff']:
            response = self.client.get('/assets/' + asset)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.content)

    def test_scenario_transfer_does_not_save(self):
        assumptions = dict(price=5, cost=-10, label='Quick scenario')
        quick = self.client.post('/api/v1/scenario', json=assumptions).json()
        lab = self.client.post('/api/v1/compare', json={'strategies':[assumptions]}).json()
        for key in ('baseline', 'median', 'p10', 'p90', 'delta'):
            self.assertEqual(quick[key], lab['strategies'][0]['result'][key])
        self.assertEqual(self.client.get('/api/v1/history').json(), [])

    def load_month(self, revenue):
        record = f'date,product,quantity,revenue,cost,expense\n2026-12-01,Pack,2,{revenue},70,20\n'
        payload = dict(filename='records.csv', name='Sample', currency='INR', confirm_replace=True,
                       content=base64.b64encode(record.encode()).decode())
        self.assertTrue(self.client.post('/api/v1/import', json=payload).json()['saved'])
        return self.client.get('/api/v1/overview').json()

    def test_insufficient_history(self):
        overview = self.load_month(150)
        self.assertEqual(overview['business']['currency'], 'INR')
        self.assertEqual(overview['monthly'][0]['profit'], 60)
        response = self.client.get('/api/v1/forecast?metric=quantity&horizon=1')
        self.assertEqual(response.status_code, 400)
        self.assertIn('four consecutive months', response.json()['detail'])

    def test_zero_revenue(self):
        overview = self.load_month(0)
        self.assertIsNone(overview['totals']['margin'])
        self.assertEqual(overview['totals']['profit'], -90)
