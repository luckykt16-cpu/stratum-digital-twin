import os, secrets, tempfile, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app import identity,accounts
REAL_DELIVER=identity.deliver

@unittest.skipUnless(os.getenv('TEST_REDIS_URL'),'Set TEST_REDIS_URL to a disposable Redis 6.2+ instance')
class IdentityTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,STRATUM_DB=tmp+'/id.db',STRATUM_DATABASE_URL='',STRATUM_WORKSPACES='',STRATUM_TOKEN='',STRATUM_LEGACY_LOCAL='',RENDER='',STRATUM_COOKIE_SECURE='',STRATUM_REDIS_URL=os.environ['TEST_REDIS_URL'],STRATUM_OTP_SECRET=secrets.token_hex(32),STRATUM_PUBLIC_ORIGIN='http://testserver',STRATUM_SMTP_HOST='test',STRATUM_SMTP_USER='test',STRATUM_SMTP_PASSWORD='test',STRATUM_SMTP_FROM='test@example.invalid',STRATUM_TWILIO_SID='test',STRATUM_TWILIO_TOKEN='test',STRATUM_TWILIO_FROM='test',STRATUM_GOOGLE_CLIENT_ID='test',STRATUM_GOOGLE_CLIENT_SECRET='test'))
        self.client=self.enterContext(TestClient(app))
        self.delivery=self.enterContext(patch.object(identity,'deliver'))
        self.email='owner@example.invalid'
        self.number='+919876543210'
        self.db=identity.cache()
    def post(self,path,**values):
        return self.client.post('/api/v1/auth/'+path,json=values)
    def workspace(self):
        return accounts.session(self.client.cookies.get(accounts.COOKIE))
    def challenge(self,**extra):
        result=self.post('register',email=self.email,password='long-test-password',**extra)
        self.assertEqual(result.status_code,200,result.text)
        self.assertNotIn('code',result.json())
        return {'target':self.email,'challenge':result.json()['challenge'],'code':self.delivery.call_args.args[2]}
    def test_registration_then_password_only(self):
        payload=self.challenge()
        self.assertIsNone(self.workspace())
        self.assertEqual(self.client.get('/api/v1/overview').status_code,401)
        with accounts.registry() as c:self.assertIsNone(c.execute('SELECT 1 FROM users').fetchone())
        self.assertEqual(self.post('verify',**payload).status_code,200)
        owner=self.workspace()
        self.assertTrue(owner)
        self.post('logout')
        self.assertEqual(self.post('verify',**payload).status_code,400)
        with patch.object(identity,'cache',side_effect=AssertionError('Returning login used Redis')):
            self.assertEqual(self.post('login',email=self.email,password='wrong').status_code,401)
            self.assertIsNone(self.workspace())
            self.assertEqual(self.post('login',email=self.email.upper(),password='long-test-password').status_code,200)
        self.assertEqual(self.workspace(),owner)
        self.assertEqual(self.delivery.call_count,1)
    def test_legacy(self):
        password=secrets.token_hex(12)
        owner=accounts.register(self.email,password)
        self.assertIsNone(accounts.session(accounts.issue(owner)))
        r=self.post('login',email=self.email,password=password)
        self.assertIsNone(self.workspace())
        self.assertEqual(self.post('verify',target=self.email,challenge=r.json()['challenge'],code=self.delivery.call_args.args[2]).status_code,200)
        self.assertEqual(self.workspace(),owner)
        self.post('logout')
        self.assertTrue(self.post('login',email=self.email,password=password).json()['authenticated'])
        self.assertEqual(self.delivery.call_count,1)
    def test_no_passwordless_bypass(self):
        self.assertEqual(self.post('code',target=self.email).status_code,404)
        self.assertEqual(self.client.get('/api/v1/auth/google').status_code,404)
        self.assertEqual(self.post('register',email=self.email).status_code,422)
        with patch.dict(os.environ,STRATUM_SMTP_HOST=''):
            self.assertEqual(self.post('register',email=self.email,password='long-test-password').status_code,503)
        self.assertIsNone(self.workspace())
    def old_identity(self,kind,value):
        workspace='u_'+secrets.token_hex(14)
        with accounts.registry() as c:
            c.execute('INSERT INTO identities VALUES(?,?,?)',(kind,value,workspace))
        return workspace
    def test_phone_recovery(self):
        owner=self.old_identity('phone',self.number)
        payload=self.challenge(phone=self.number)
        response=self.post('verify',**payload,phone=self.number,step='phone')
        self.assertIsNone(self.workspace())
        self.assertEqual(self.post('verify',target=self.email,challenge=response.json()['challenge'],code=self.delivery.call_args.args[2]).status_code,200)
        self.assertEqual(self.workspace(),owner)
    def test_email_only_migration(self):
        owner=self.old_identity('email',self.email)
        self.assertEqual(self.post('verify',**self.challenge()).status_code,200)
        self.assertEqual(self.workspace(),owner)
        self.assertEqual(self.post('register',email=self.email,password='different-password').status_code,409)
    def test_limits_and_expiry(self):
        data=self.challenge()
        slot=identity.key('otp:enroll:'+self.email)
        self.assertTrue(0<self.db.ttl(slot)<=300)
        self.assertNotIn('long-test-password',self.db.get(slot))
        wrong={**data,'code':'123456' if data['code']!='123456' else '234567'}
        for _ in range(5):self.assertEqual(self.post('verify',**wrong).status_code,400)
        self.assertEqual(self.post('verify',**data).status_code,400)
        self.assertIsNone(self.workspace())
    def test_resend(self):
        data=self.challenge()
        self.assertEqual(self.post('resend',**data).status_code,429)
        self.db.delete(identity.key('cool:'+self.email))
        r=self.post('resend',**data)
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.post('verify',**data).status_code,400)
        self.db.expire(identity.key('otp:enroll:'+self.email),0)
        self.assertEqual(self.post('verify',target=self.email,challenge=r.json()['challenge'],code=self.delivery.call_args.args[2]).status_code,400)
    def test_resend_cannot_restore_consumed_challenge(self):
        data=self.challenge()
        self.db.delete(identity.key('cool:'+self.email))
        original=identity.send
        def consume_first(*args,**kwargs):
            identity.consume('email',self.email,data['challenge'],data['code'],'enroll')
            return original(*args,**kwargs)
        with patch.object(identity,'send',side_effect=consume_first):
            self.assertEqual(self.post('resend',**data).status_code,400)
        self.assertIsNone(self.db.get(identity.key('otp:enroll:'+self.email)))
        self.assertEqual(self.delivery.call_count,1)

    def test_delayed_delivery_failure_preserves_new_challenge(self):
        slot=identity.key('otp:enroll:'+self.email)
        def fail_late(*args):
            self.db.set(slot,'new challenge',ex=300)
            raise RuntimeError('delivery failed')
        self.delivery.side_effect=fail_late
        result=self.post('register',email=self.email,password='long-test-password')
        self.assertEqual(result.status_code,503)
        self.assertEqual(self.db.get(slot),'new challenge')

    def test_failures(self):
        with patch.object(identity,'cache',side_effect=identity.redis.ConnectionError()):
            self.assertEqual(self.post('register',email=self.email,password='long-test-password').status_code,503)
            self.delivery.assert_not_called()
        self.delivery.side_effect=RuntimeError('private')
        r=self.post('register',email=self.email,password='long-test-password')
        self.assertEqual(r.status_code,503)
        self.assertNotIn('private',r.text)
        self.assertIsNone(self.workspace())
    def test_concurrent_single_use(self):
        from concurrent.futures import ThreadPoolExecutor
        from fastapi import HTTPException
        data=self.challenge()
        def check(_):
            try:
                identity.consume('email',self.email,data['challenge'],data['code'],'enroll')
                return True
            except HTTPException:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(check,range(4))),1)
    def test_password_recovery(self):
        self.post('verify',**self.challenge())
        owner=self.workspace()
        other_session=accounts.issue(owner)
        r=self.post('forgot',email=self.email.upper())
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.delivery.call_args.args[0],'reset')
        self.assertEqual(self.post('forgot',email=self.email).status_code,429)
        values=dict(email=self.email,password='replacement-password',code=self.delivery.call_args.args[2],challenge=r.json()['challenge'])
        self.assertEqual(self.post('verify',target=self.email,**values).status_code,400)
        self.assertEqual(self.post('reset',**{**values,'password':'short'}).status_code,400)
        self.assertEqual(self.workspace(),owner)
        self.assertEqual(self.post('reset',**values).status_code,200)
        self.assertIsNone(self.workspace())
        self.assertIsNone(accounts.session(other_session))
        self.assertEqual(self.post('reset',**values).status_code,400)
        self.assertEqual(self.post('login',email=self.email,password='long-test-password').status_code,401)
        self.assertEqual(self.post('login',email=self.email,password=values['password']).status_code,200)
        self.assertEqual(self.workspace(),owner)

    def test_forgot_private_and_limited(self):
        unknown=self.post('forgot',email='unknown@example.invalid')
        self.delivery.assert_not_called()
        self.post('verify',**self.challenge())
        r=self.post('forgot',email=self.email)
        self.assertEqual(unknown.status_code,r.status_code)
        self.assertEqual(set(unknown.json()),set(r.json()))
        slot=identity.key('otp:reset:'+self.email)
        self.assertTrue(0<self.db.ttl(slot)<=300)
        code=self.delivery.call_args.args[2]
        values=dict(email=self.email,password='replacement-password',challenge=r.json()['challenge'])
        for _ in range(5):
            self.assertEqual(self.post('reset',code='111111' if code!='111111' else '222222',**values).status_code,400)
        self.assertEqual(self.post('reset',code=code,**values).status_code,400)
        self.assertTrue(self.workspace())

    def test_hosted_email(self):
        with patch.dict(os.environ,STRATUM_SMTP_HOST='',STRATUM_BREVO_API_KEY='fake'),patch.object(identity.httpx,'post') as send:
            self.assertTrue(identity.methods()['email'])
            with patch.object(identity,'deliver',REAL_DELIVER):
                identity.deliver('reset',self.email,'345678')
            self.assertEqual(send.call_args.args[0],'https://api.brevo.com/v3/smtp/email')
            self.assertIn('345678',send.call_args.kwargs['json']['textContent'])
            self.assertIn('password',send.call_args.kwargs['json']['subject'])

    def test_reset_resend_and_expiry(self):
        self.post('verify',**self.challenge())
        def request_code():
            r=self.post('forgot',email=self.email)
            return dict(email=self.email,password='replacement-password',challenge=r.json()['challenge'],code=self.delivery.call_args.args[2])
        first=request_code()
        self.db.delete(identity.key('reset-cool:'+self.email))
        second=request_code()
        self.assertEqual(self.post('reset',**first).status_code,400)
        self.db.expire(identity.key('otp:reset:'+self.email),0)
        self.assertEqual(self.post('reset',**second).status_code,400)
        self.assertTrue(self.workspace())
