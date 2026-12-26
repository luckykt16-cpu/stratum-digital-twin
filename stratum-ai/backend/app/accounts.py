"""Account registry and revocable, opaque cookie sessions."""
import hashlib, hmac, secrets, time, re, os
from contextlib import contextmanager
from . import store

COOKIE='stratum_session'
TTL=7*86400

@contextmanager
def registry():
    token=store.workspace.set('account_registry_v6')
    try:
        with store.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, workspace TEXT UNIQUE NOT NULL, salt TEXT NOT NULL, password TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, workspace TEXT NOT NULL, expires BIGINT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS auth_attempts (key TEXT PRIMARY KEY, count INTEGER NOT NULL, expires BIGINT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS identities (kind TEXT NOT NULL, value TEXT NOT NULL, workspace TEXT NOT NULL, PRIMARY KEY(kind,value), UNIQUE(kind,workspace))')
            yield c
    finally:store.workspace.reset(token)

def digest(raw):return hashlib.sha256(raw.encode()).hexdigest()
def password_hash(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**15,r=8,p=1,maxmem=64*1024*1024).hex()
def email_key(email):
    email=email.strip().lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254:raise ValueError('Enter a valid email address')
    return email

def throttle(email,ip):
    now=int(time.time())
    with registry() as c:
        c.execute('DELETE FROM auth_attempts WHERE expires<=?',(now,))
        for key,limit in [('ip:'+digest(ip),25),('email:'+digest(email),8)]:
            row=c.execute('SELECT count FROM auth_attempts WHERE key=?',(key,)).fetchone()
            if row and row[0]>=limit:return False
            c.execute('INSERT INTO auth_attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=auth_attempts.count+1',(key,now+600))
    return True

def register(email,password):
    if len(password)<12 or len(password.encode())>256:raise ValueError('Use a password of at least 12 characters (maximum 256 bytes)')
    salt=secrets.token_hex(16); hashed=password_hash(password,salt)
    workspace='u_'+secrets.token_hex(14)
    with registry() as c:
        if c.execute("SELECT 1 FROM users WHERE email=? UNION SELECT 1 FROM identities WHERE kind='email' AND value=?",(email,email)).fetchone():raise ValueError('Could not create account. Try signing in instead.')
        c.execute('INSERT INTO users VALUES(?,?,?,?)',(email,workspace,salt,hashed))
    return workspace

def login(email,password):
    with registry() as c:row=c.execute('SELECT workspace,salt,password FROM users WHERE email=?',(email,)).fetchone()
    actual=password_hash(password,row[1] if row else '0'*32)
    return row[0] if row and hmac.compare_digest(actual,row[2]) else None

def issue(workspace):
    raw=secrets.token_urlsafe(32);now=int(time.time())
    with registry() as c:
        c.execute('DELETE FROM sessions WHERE expires<=?',(now,))
        c.execute('INSERT INTO sessions VALUES(?,?,?)',(digest(raw),workspace,now+TTL))
    return raw

def session(raw):
    if not raw or len(raw)>100:return None
    with registry() as c:row=c.execute("SELECT s.workspace FROM sessions s JOIN users u ON u.workspace=s.workspace JOIN identities i ON i.workspace=s.workspace AND i.kind='email' AND i.value=u.email WHERE s.digest=? AND s.expires>?",(digest(raw),int(time.time()))).fetchone()
    return row[0] if row else None

def revoke(raw):
    if raw and len(raw)<=100:
        with registry() as c:c.execute('DELETE FROM sessions WHERE digest=?',(digest(raw),))

def activate(email,pending):
    """Commit password and verified identity together after the OTP is consumed."""
    from fastapi import HTTPException
    with registry() as c:
        user=c.execute('SELECT workspace FROM users WHERE email=?',(email,)).fetchone()
        owner=c.execute("SELECT workspace FROM identities WHERE kind='email' AND value=?",(email,)).fetchone()
        if 'workspace' in pending:
            workspace=pending['workspace']
            if not user or user[0]!=workspace or (owner and owner[0]!=workspace):
                raise HTTPException(409,'Account changed. Sign in again.')
        else:
            if user:raise HTTPException(409,'Account already created. Sign in instead.')
            # Preserve the workspace of an earlier email-only or Google account.
            workspace=owner[0] if owner else 'u_'+secrets.token_hex(14)
            if 'recover' in pending:
                workspace=pending['recover']
                if owner or c.execute("SELECT 1 FROM identities WHERE kind='email' AND workspace=?",(workspace,)).fetchone():
                    raise HTTPException(409,'This email or phone is already connected to an account.')
            c.execute('INSERT INTO users VALUES(?,?,?,?)',(email,workspace,pending['salt'],pending['hash']))
        if not owner:
            c.execute("INSERT INTO identities VALUES('email',?,?)",(email,workspace))
        c.execute('DELETE FROM sessions WHERE workspace=?',(workspace,))
    return workspace
