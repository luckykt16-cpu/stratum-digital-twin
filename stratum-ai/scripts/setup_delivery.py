"""Windows per-user verification setup. Credentials are held by Windows DPAPI."""
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import smtplib
import ssl
import sys
import tempfile
import webbrowser
from urllib.parse import urlsplit

import httpx
import otp_runtime


def location():
    return Path(os.environ['LOCALAPPDATA']) / 'StratumAI' / 'v6' / 'delivery.bin'


def read_settings():
    if os.name != 'nt' or not location().exists():
        return {}
    import win32crypt
    raw = win32crypt.CryptUnprotectData(location().read_bytes(), None, None, None, 1)[1]
    return json.loads(raw)


def save_settings(values):
    import win32crypt
    encrypted = win32crypt.CryptProtectData(json.dumps(values).encode(), 'STRATUM AI V6', None, None, None, 1)
    path = location()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(encrypted)
    os.replace(temp.name, path)


def activate(values):
    if not values:
        return
    for name, value in values.items():
        os.environ.setdefault('STRATUM_' + name, value)
    os.environ['STRATUM_REQUIRE_CODES'] = '1'
    otp_runtime.start()


def gmail(values):
    print('Use a Gmail mailbox you control. Google needs 2-Step Verification enabled.')
    print('Create a separate app password for STRATUM AI. Never enter your normal Google password.')
    if input('Open Google App Passwords in your browser? [Y/n] ').strip().lower() != 'n':
        webbrowser.open('https://myaccount.google.com/apppasswords')
    address = input('Gmail sender address: ').strip().lower()
    if not re.fullmatch(r'[a-z0-9._+%-]+@[a-z0-9.-]+[.][a-z]{2,}', address):
        raise ValueError('Enter a valid email address.')
    password = getpass.getpass('16-character Google app password (hidden): ').replace(' ', '')
    if len(password) != 16:
        raise ValueError('A Google app password must have 16 characters.')
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=12, context=ssl.create_default_context()) as smtp:
        smtp.login(address, password)
    values.update(SMTP_HOST='smtp.gmail.com', SMTP_PORT='465', SMTP_USER=address,
                  SMTP_FROM=address, SMTP_PASSWORD=password)
    print('Gmail accepted the app password. No message was sent.')


def twilio(values):
    sid = getpass.getpass('Twilio Account SID (hidden): ').strip()
    if not re.fullmatch('AC[0-9a-fA-F]{32}', sid):
        raise ValueError('Check the Account SID.')
    token = getpass.getpass('Twilio Auth Token (hidden): ').strip()
    sender = input('Your SMS-enabled Twilio sender number, including + and country code: ').strip()
    if not re.fullmatch(r'\+[1-9][0-9]{7,14}', sender):
        raise ValueError('Enter a phone number with country code.')
    r = httpx.get(f'https://api.twilio.com/2010-04-01/Accounts/{sid}/IncomingPhoneNumbers.json',
                  params={'PhoneNumber': sender}, auth=(sid, token), timeout=12)
    r.raise_for_status()
    if not any(item.get('capabilities', {}).get('sms') for item in r.json()['incoming_phone_numbers']):
        raise ValueError('This account did not return an SMS-enabled sender for that number.')
    values.update(TWILIO_SID=sid, TWILIO_TOKEN=token, TWILIO_FROM=sender)
    print('Twilio sender checked. No text was sent. Actual SMS usage may cost money.')


def setup():
    if os.name != 'nt' or not sys.stdin.isatty():
        raise RuntimeError('Open SETUP_LOGIN.bat in a Windows terminal.')
    values = read_settings()
    print('STRATUM AI V6  |  Sign-in setup')
    print('1. Gmail email codes (recommended)\n2. Twilio SMS codes\n3. Check existing setup')
    action = input('Choose 1, 2 or 3 [1]: ').strip() or '1'
    if action not in ('1', '2', '3'):
        raise ValueError('Choose a listed option.')
    if action == '3' and not values:
        raise ValueError('No saved setup. Choose Gmail first.')
    if action == '2' and not values.get('SMTP_HOST'):
        raise ValueError('Set up Gmail first so existing password users can receive their verification codes.')
    if not values.get('REDIS_URL') and not os.getenv('STRATUM_REDIS_URL'):
        print('Press Enter for local Redis using redis-server or Docker Desktop.')
        url = getpass.getpass('Or enter a managed Redis TLS connection URL (hidden): ').strip()
        if url:
            if urlsplit(url).scheme != 'rediss':
                raise ValueError('Use a TLS Redis URL beginning with rediss://')
            values['REDIS_URL'] = url
    values.setdefault('OTP_SECRET', secrets.token_urlsafe(48))
    activate(values)
    print('Redis is working.')
    if action == '1':
        gmail(values)
    elif action == '2':
        twilio(values)
    else:
        print('Email configured:', bool(values.get('SMTP_HOST')))
        print('SMS configured:', bool(values.get('TWILIO_SID')))
        return
    save_settings(values)
    print('Saved for your Windows user. Restart START_STRATUM.bat to use the new settings.')


if __name__ == '__main__':
    try:
        setup()
    except (KeyboardInterrupt, EOFError):
        sys.exit('Setup cancelled. No changes saved.')
    except smtplib.SMTPAuthenticationError:
        sys.exit('Gmail rejected the app password. Check the account and generate a new app password.')
    except httpx.HTTPError:
        sys.exit('Twilio check failed. Check your connection and Twilio credentials.')
    except (RuntimeError, ValueError) as error:
        sys.exit(str(error) if type(error) in (RuntimeError, ValueError) else 'Invalid setup. No changes saved.')
    except Exception:
        sys.exit('Could not connect or save settings. Check Redis, network access and your Windows account.')
