import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch,Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import setup_delivery as setup
from app import identity

class DeliverySetup(unittest.TestCase):
    def test_gmail(self):
        values={}
        with patch('builtins.input',side_effect=['n','user@example.invalid']),patch('getpass.getpass',return_value='aaaa bbbb cccc dddd'),patch('smtplib.SMTP_SSL') as smtp:
            setup.gmail(values)
            conn=smtp.return_value.__enter__.return_value
            conn.login.assert_called_once_with('user@example.invalid','aaaabbbbccccdddd')
            conn.send_message.assert_not_called()
        self.assertEqual(values['SMTP_FROM'],'user@example.invalid')
    def test_sms_sender(self):
        values={}
        reply=Mock()
        reply.json.return_value={'incoming_phone_numbers':[{'capabilities':{'sms':True}}]}
        with patch('builtins.input',return_value='+12025550100'),patch('getpass.getpass',side_effect=['AC'+'0'*32,'fake']),patch('httpx.get',return_value=reply):
            setup.twilio(values)
        self.assertEqual(values['TWILIO_FROM'],'+12025550100')
    def test_preview(self):
        with patch.dict(os.environ,{'STRATUM_LOCAL_PREVIEW':'1','STRATUM_REDIS_URL':'redis://localhost','STRATUM_OTP_SECRET':'a'*48},clear=True):
            self.assertFalse(identity.methods()['email'])
            os.environ['STRATUM_REQUIRE_CODES']='1'
            self.assertFalse(identity.methods()['email'])
            os.environ['STRATUM_SMTP_HOST']='smtp.gmail.com'
            os.environ['STRATUM_SMTP_FROM']='user@example.invalid'
            os.environ['STRATUM_SMTP_USER']='user@example.invalid'
            os.environ['STRATUM_SMTP_PASSWORD']='example'
            self.assertTrue(identity.methods()['email'])
