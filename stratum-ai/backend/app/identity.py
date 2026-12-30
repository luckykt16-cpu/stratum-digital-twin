"""Verified identities share V6's registry and opaque workspace sessions."""
import hashlib, hmac, json, os, re, secrets, smtplib, ssl
from email.message import EmailMessage
import httpx, redis
from fastapi import HTTPException
from . import accounts

env = os.getenv
PREFIX = 'stratum:v6:'
TTL = 300

def configured(*keys):
    return all(env('STRATUM_'+key) for key in keys)

def methods():
    cache = configured('REDIS_URL') and len(env('STRATUM_OTP_SECRET','')) >= 32
    mail = cache and configured('SMTP_FROM') and (configured('BREVO_API_KEY') or configured('SMTP_HOST','SMTP_USER','SMTP_PASSWORD'))
    sms = cache and configured('TWILIO_SID','TWILIO_TOKEN','TWILIO_FROM')
    return dict(email=mail, phone=mail and sms)

def require(method):
    if method=='phone' and not methods()['phone']:raise HTTPException(503,'Mobile recovery is unavailable.')
    if not methods().get(method):
        raise HTTPException(503,'Email delivery is not configured. Run SETUP_LOGIN.bat on Windows or contact the administrator.')

def cache():
    return redis.Redis.from_url(env('STRATUM_REDIS_URL'), decode_responses=True,
                                socket_timeout=4, socket_connect_timeout=4)

def key(value):
    return PREFIX+hmac.new(env('STRATUM_OTP_SECRET').encode(),value.encode(),hashlib.sha256).hexdigest()

def destination(channel,value):
    if channel=='phone':
        number=re.sub(r'[ ()-]','',value)
        if not re.fullmatch(r'\+[1-9][0-9]{7,14}',number):
            raise HTTPException(400,'Include the country code, for example +91 followed by your number.')
        return number
    try:
        address=accounts.email_key(value)
        if not re.fullmatch(r"[a-z0-9_+.'%-]+@[a-z0-9.-]+",address):
            raise ValueError('Enter a valid email address.')
        return address
    except ValueError as exc:
        raise HTTPException(400,str(exc))

def deliver(channel,target,code):
    purpose='recover your STRATUM AI workspace' if channel=='phone' else 'verify your STRATUM AI email'
    reset=channel=='reset'
    if reset:purpose='reset your STRATUM AI password'
    subject='Reset your STRATUM AI password' if reset else 'Your STRATUM AI verification code'
    body=f'Your code to {purpose} is {code}. It expires in 5 minutes. Never share it. If you did not request it, ignore this message.'
    if channel=='phone':
        sid=env('STRATUM_TWILIO_SID')
        httpx.post(f'https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json',
                   auth=(sid,env('STRATUM_TWILIO_TOKEN')),
                   data={'From':env('STRATUM_TWILIO_FROM'),'To':target,'Body':body},timeout=10).raise_for_status()
    elif configured('BREVO_API_KEY'):
        httpx.post('https://api.brevo.com/v3/smtp/email',
                   headers={'api-key':env('STRATUM_BREVO_API_KEY')},
                   json={'sender':{'name':'STRATUM AI','email':env('STRATUM_SMTP_FROM')},
                         'to':[{'email':target}],'subject':subject,'textContent':body},
                   timeout=10).raise_for_status()
    else:
        msg=EmailMessage()
        msg['From']=env('STRATUM_SMTP_FROM')
        msg['To']=target
        msg['Subject']=subject
        msg.set_content(body)
        with smtplib.SMTP_SSL(env('STRATUM_SMTP_HOST'),int(env('STRATUM_SMTP_PORT','465')),
                              timeout=10,context=ssl.create_default_context()) as client:
            client.login(env('STRATUM_SMTP_USER'),env('STRATUM_SMTP_PASSWORD'))
            client.send_message(msg)

# A delayed resend must not recreate a consumed challenge. A failed delivery
# must not delete a newer challenge issued while the provider was unavailable.
_CHANGE_SLOT = """
if redis.call('get', KEYS[1]) ~= ARGV[1] then return 0 end
if ARGV[2] == '' then return redis.call('del', KEYS[1]) end
return redis.call('set', KEYS[1], ARGV[2], 'EX', ARGV[3]) and 1
"""

def send(channel,target,ip,scope='signin',pending=None,background=None,*,replace=None):
    require(channel)
    db=cache()
    for label,limit in [('ip:'+ip,20),('to:'+target,5)]:
        counter=key('limit:'+label)
        count=db.eval("local n=redis.call('incr',KEYS[1]); if n==1 then redis.call('expire',KEYS[1],900) end; return n",1,counter)
        if count>limit:
            raise HTTPException(429,'Too many requests. Try again in 15 minutes.',headers={'Retry-After':'900'})
    cooldown=('reset-cool:' if scope=='reset' else 'cool:')+target
    if not db.set(key(cooldown),'1',ex=60,nx=True):
        raise HTTPException(429,'Wait a minute before requesting another code.',headers={'Retry-After':'60'})
    code=f'{secrets.randbelow(1000000):06d}'
    token=secrets.token_urlsafe(24)
    slot=key('otp:'+scope+':'+target)
    value=json.dumps([key(token),key(token+':'+code),5,pending])
    if replace is None:
        db.set(slot,value,ex=TTL)
    elif not db.eval(_CHANGE_SLOT,1,slot,replace,value,TTL):
        raise HTTPException(400,'Verification expired. Go back and enter your password again.')
    if scope=='reset':
        # Return the same response before any email I/O, including for unknown addresses.
        if pending:
            background.add_task(deliver_reset,target,code)
        return {'challenge':token,'expires':TTL}
    try:
        deliver(channel,target,code)
    except Exception:
        db.eval(_CHANGE_SLOT,1,slot,value,'',TTL)
        raise HTTPException(503,'Delivery failed. Check the address or number and try again later.')
    return {'challenge':token,'expires':TTL}

def consume(channel,target,token,code,scope='signin'):
    require(channel)
    db=cache()
    slot=key('otp:'+scope+':'+target)
    # WATCH prevents two simultaneous submissions from using the same code.
    with db.pipeline() as pipe:
        for _ in range(8):
            try:
                pipe.watch(slot)
                raw=pipe.get(slot)
                if not raw:break
                challenge,expected,left,pending=json.loads(raw)
                if not hmac.compare_digest(challenge,key(token)):break
                valid=hmac.compare_digest(expected,key(token+':'+code))
                pipe.multi()
                if valid or left<=1:pipe.delete(slot)
                else:pipe.set(slot,json.dumps([challenge,expected,left-1,pending]),keepttl=True)
                pipe.execute()
                if valid:return pending
                break
            except redis.WatchError:
                continue
    raise HTTPException(400,'Invalid or expired code. Check the latest message or request a new code.')

def linked(workspace):
    with accounts.registry() as c:
        return dict(c.execute("SELECT kind,value FROM identities WHERE workspace=? AND kind IN ('phone','email')",(workspace,)).fetchall())


def deliver_reset(target,code):
    try:
        deliver('reset',target,code)
    except Exception:
        import logging
        logging.getLogger(__name__).warning('Reset delivery failed. Check the email provider.')
