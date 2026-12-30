from contextlib import closing
import base64, io, os, tempfile, unittest, sqlite3
from unittest.mock import patch
from fastapi.testclient import TestClient
from openpyxl import Workbook
from app.main import app
from fixtures import verified_signup
from app import accounts, engine, store

class AccountCurrencyTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,STRATUM_DB=tmp+'/test.sqlite3',STRATUM_LEGACY_LOCAL='',STRATUM_TOKEN='',STRATUM_DATABASE_URL='',STRATUM_WORKSPACES='',RENDER='',STRATUM_COOKIE_SECURE=''))
        self.a=self.enterContext(TestClient(app))
        self.b=self.enterContext(TestClient(app))
    def signup(self,client,email):
        r=verified_signup(client,{'email':email,'password':'test-password-only-123'})
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn('HttpOnly',r.headers['set-cookie'])
        self.assertIn('SameSite=lax',r.headers['set-cookie'])
    def payload(self,currency='',record='2026-01-01,A,1,100,30,10,INR',append=True):
        csv='date,product,quantity,revenue,cost,expense,currency\n'+record+'\n'
        return dict(filename='records.csv',content=base64.b64encode(csv.encode()).decode(),name='Test business',currency=currency,confirm_replace=True,append=append)
    def test_login_logout_isolation(self):
        self.assertEqual(self.a.get('/api/v1/overview').status_code,401)
        self.assertEqual(self.a.get('/api/v1/report').status_code,401)
        self.signup(self.a,'test-a@example.invalid')
        self.signup(self.b,'test-b@example.invalid')
        a=self.a.get('/api/v1/overview').json()
        self.assertEqual(a['business']['currency'],'')
        self.assertEqual(a['monthly'],[])
        self.assertEqual(self.a.post('/api/v1/import',json=self.payload()).status_code,200)
        self.assertEqual(self.a.get('/api/v1/overview').json()['totals']['profit'],60)
        self.assertEqual(self.b.get('/api/v1/overview').json()['monthly'],[])
        self.a.post('/api/v1/knowledge/documents',json={'title':'A','content':'Private'})
        self.assertEqual(self.b.get('/api/v1/knowledge/documents').json(),[])
        raw=self.a.cookies.get(accounts.COOKIE)
        self.assertEqual(self.a.post('/api/v1/auth/logout').status_code,200)
        self.assertEqual(self.a.get('/api/v1/overview',cookies={accounts.COOKIE:raw}).status_code,401)
        r=self.a.post('/api/v1/auth/login',json={'email':'test-a@example.invalid','password':'wrong password'})
        self.assertEqual(r.status_code,401)
        r=self.a.post('/api/v1/auth/login',json={'email':'TEST-A@example.invalid','password':'test-password-only-123'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.a.get('/api/v1/overview').json()['business']['currency'],'INR')
        with accounts.registry() as c:
            salt,h=c.execute('SELECT salt,password FROM users WHERE email=?',('test-a@example.invalid',)).fetchone()
            self.assertNotEqual(h,'test-password-only-123')
            self.assertEqual(len(salt),32)
    def test_currency_detection_and_precision(self):
        self.signup(self.a,'currency@example.invalid')
        r=self.a.post('/api/v1/import',json=self.payload(record='2026-01-01,A,1,10.123,3.001,2.001,KWD'))
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['currency'],'KWD')
        self.assertAlmostEqual(self.a.get('/api/v1/overview').json()['totals']['profit'],5.121)
        a=self.a.post('/api/v1/analyst',json={'question':'What is my operating profit?'}).json()
        self.assertIn('KWD 5.121',a['answer'])
        self.assertEqual(self.a.post('/api/v1/import',json=self.payload(record='2026-02-01,A,1,100,30,10,INR')).status_code,400)
        self.assertEqual(self.a.post('/api/v1/profile',json={'name':'Test','currency':'INR'}).status_code,400)
    def test_symbols_and_mixed(self):
        raw='date,product,quantity,revenue,cost,expense\n2026-01-01,A,1,"₹1,200.50",₹200,₹100\n'.encode()
        rows,errors,currency=engine.parse_upload_currency(raw,'a.csv','')
        self.assertEqual((currency,rows[0][3],errors),('INR',12005000,[]))
        with self.assertRaises(ValueError):engine.parse_upload_currency(raw,'a.csv','USD')
        with self.assertRaises(ValueError):engine.parse_upload_currency(raw.replace('₹100'.encode(),'€100'.encode()),'a.csv','')
        with self.assertRaises(ValueError):engine.parse_upload_currency(b'date,product,quantity,revenue,cost,expense\n2026-01-01,A,1,100,30,10','a.csv','')
        with self.assertRaises(ValueError):engine.parse_upload_currency(b'date,product,quantity,revenue,cost,expense\n2026-01-01,A,1,10.5,0,0','a.csv','JPY')
    def test_xlsx_symbol(self):
        w=Workbook();w.active.append(list(engine.FIELDS));w.active.append(['2026-01-01','A',1,100,30,10])
        for c in w.active[2][3:]:c.number_format='₹#,##0.00'
        f=io.BytesIO();w.save(f)
        self.assertEqual(engine.parse_upload_currency(f.getvalue(),'test.xlsx','')[2],'INR')
    def test_legacy_money_migration(self):
        with closing(sqlite3.connect(os.environ['STRATUM_DB'])) as c, c:
            c.execute('CREATE TABLE business(id INTEGER PRIMARY KEY,name TEXT,currency TEXT,source TEXT)')
            c.execute("INSERT INTO business VALUES(1,'Old','INR','Imported data')")
            c.execute('CREATE TABLE transactions(id INTEGER PRIMARY KEY,day TEXT,product TEXT,quantity INTEGER,revenue BIGINT,cost BIGINT,expense BIGINT)')
            c.execute("INSERT INTO transactions VALUES(1,'2026-01-01','A',1,12345,100,200)")
        for _ in range(2):
            b,rows=store.load()
            self.assertAlmostEqual(engine.summarize(rows,scale=store.MONEY_SCALE)['totals']['profit'],120.45)
    def test_cross_origin_and_short_password(self):
        self.assertEqual(self.a.post('/api/v1/auth/register',json={'email':'one@example.invalid','password':'short'}).status_code,400)
        self.assertEqual(self.a.post('/api/v1/auth/register',headers={'Origin':'https://other.example'},json={'email':'two@example.invalid','password':'valid-test-password'}).status_code,403)
