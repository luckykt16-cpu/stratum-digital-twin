"""Account registry and revocable, opaque cookie sessions."""
import hashlib, hmac, secrets, time, re
from fastapi import HTTPException
from contextlib import contextmanager
from threading import BoundedSemaphore
from . import store

COOKIE='stratum_session'
TTL=7*86400
# Each scrypt invocation uses about 32 MiB. Bound concurrent memory per worker.
_hash_slots=BoundedSemaphore(4)

@contextmanager
def registry(*, read_only=False):
    token=store.workspace.set('account_registry_v6')
    try:
        with store.db(registry=True, read_only=read_only) as c:
            if read_only:
                yield c
                return
            c.execute('CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, workspace TEXT UNIQUE NOT NULL, salt TEXT NOT NULL, password TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, workspace TEXT NOT NULL, expires BIGINT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS auth_attempts (key TEXT PRIMARY KEY, count INTEGER NOT NULL, expires BIGINT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS identities (kind TEXT NOT NULL, value TEXT NOT NULL, workspace TEXT NOT NULL, PRIMARY KEY(kind,value), UNIQUE(kind,workspace))')
            c.execute('CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires)')
            c.execute('CREATE INDEX IF NOT EXISTS sessions_workspace ON sessions(workspace)')
            c.execute('CREATE INDEX IF NOT EXISTS attempts_expiry ON auth_attempts(expires)')
            yield c
    finally:store.workspace.reset(token)

def digest(raw):return hashlib.sha256(raw.encode()).hexdigest()
def password_hash(password,salt):
    if not _hash_slots.acquire(blocking=False):
        raise HTTPException(503,'Sign-in service is busy. Try again shortly.',headers={'Retry-After':'1'})
    try:
        return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**15,r=8,p=1,maxmem=64*1024*1024).hex()
    finally:
        _hash_slots.release()
def email_key(email):
    email=email.strip().lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254:raise ValueError('Enter a valid email address')
    return email

def throttle(email,ip):
    now=int(time.time())
    with registry() as c:
        c.execute('DELETE FROM auth_attempts WHERE expires<=?',(now,))
        for key,limit in [('ip:'+digest(ip),25),('email:'+digest(email),8)]:
            # The conditional upsert admits at most the configured count even
            # when multiple workers attempt the same account simultaneously.
            admitted=c.execute("""INSERT INTO auth_attempts VALUES(?,1,?)
                ON CONFLICT(key) DO UPDATE SET count=auth_attempts.count+1
                WHERE auth_attempts.count<? RETURNING count""", (key,now+600,limit))
            if not admitted.fetchone():return False
    return True

def register(email,password):
    if len(password)<12 or len(password.encode())>256:raise ValueError('Use a password of at least 12 characters (maximum 256 bytes)')
    salt=secrets.token_hex(16); hashed=password_hash(password,salt)
    workspace='u_'+secrets.token_hex(14)
    with registry() as c:
        if c.execute("SELECT 1 FROM users WHERE email=? UNION SELECT 1 FROM identities WHERE kind='email' AND value=?",(email,email)).fetchone():raise ValueError('Could not create account. Try signing in instead.')
        c.execute('INSERT INTO users VALUES(?,?,?,?)',(email,workspace,salt,hashed))
    return workspace

def authenticate(email,password):
    with registry() as c:
        row=c.execute('SELECT workspace,salt,password FROM users WHERE email=?',(email,)).fetchone()
    actual=password_hash(password,row[1] if row else '0'*32)
    return (row[0],row[1]) if row and hmac.compare_digest(actual,row[2]) else None

def login(email,password):
    """Offline migration only needs the workspace name."""
    verified = authenticate(email,password)
    return verified[0] if verified else None

def issue(workspace, *, expected_salt=None, previous=None):
    raw=secrets.token_urlsafe(32)
    now=int(time.time())
    with registry() as c:
        # Password reset takes the same registry write lock. A login that
        # verified the old password must never issue a session after reset.
        if expected_salt is not None:
            current=c.execute('SELECT salt FROM users WHERE workspace=?',(workspace,)).fetchone()
            if not current or current[0]!=expected_salt:
                raise HTTPException(401,'Account changed. Sign in again.')
        c.execute('DELETE FROM sessions WHERE expires<=?',(now,))
        if previous and len(previous)<=100:
            c.execute('DELETE FROM sessions WHERE digest=?',(digest(previous),))
        c.execute('INSERT INTO sessions VALUES(?,?,?)',(digest(raw),workspace,now+TTL))
    return raw

def session(raw):
    if not raw or not re.fullmatch(r'[A-Za-z0-9_-]{43}',raw):return None
    with registry(read_only=True) as c:
        if c is None:return None
        row=c.optional_row("""SELECT s.workspace FROM sessions s
            JOIN users u ON u.workspace=s.workspace
            JOIN identities i ON i.workspace=s.workspace AND i.kind='email' AND i.value=u.email
            WHERE s.digest=? AND s.expires>?""",(digest(raw),int(time.time())))
    if row and re.fullmatch(r'u_[0-9a-f]{28}',row[0]):
        return row[0]
    return None

def revoke(raw):
    if raw and len(raw)<=100:
        with registry() as c:c.execute('DELETE FROM sessions WHERE digest=?',(digest(raw),))

def activate(email,pending,*,require_salt=False):
    """Commit password and verified identity together after the OTP is consumed."""
    with registry() as c:
        user=c.execute('SELECT workspace,salt FROM users WHERE email=?',(email,)).fetchone()
        owner=c.execute("SELECT workspace FROM identities WHERE kind='email' AND value=?",(email,)).fetchone()
        if 'workspace' in pending:
            workspace=pending['workspace']
            if (not user or user[0]!=workspace or (owner and owner[0]!=workspace)
                    or (require_salt and user[1]!=pending.get('salt'))):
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
    return workspace, user[1] if user else pending['salt']
