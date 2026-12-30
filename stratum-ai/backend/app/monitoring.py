"""Small, per-worker HTTP controls for the V6 single-worker service."""
from collections import OrderedDict
from contextlib import closing
import json
import logging
import math
import os
from pathlib import Path
import secrets
import sqlite3
import threading
import time

from redis.backoff import NoBackoff
from redis.retry import Retry
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import identity, store

LOG = logging.getLogger('stratum.requests')
if not LOG.handlers:
    LOG.addHandler(logging.StreamHandler())
LOG.setLevel(logging.INFO)
LOG.propagate = False
MAX_BYTES = 7_000_000
AUTH_BYTES = 8192


def body_limit(path):
    return AUTH_BYTES if path.startswith('/api/v1/auth/') else MAX_BYTES


class BodyLimit:
    """Limit actual ASGI bytes, including requests without Content-Length."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or not scope['path'].startswith('/api/'):
            return await self.app(scope, receive, send)
        remaining = body_limit(scope['path'])

        async def bounded_receive():
            nonlocal remaining
            message = await receive()
            if message['type'] == 'http.request':
                remaining -= len(message.get('body', b''))
                if remaining < 0:
                    raise HTTPException(413, 'Request too large')
            return message

        await self.app(scope, bounded_receive, send)


class Budget:
    """Bound client state. Never trust a raw X-Forwarded-For header."""
    def __init__(self, limit=240, seconds=60, capacity=8192):
        self.limit, self.seconds, self.capacity = limit, seconds, capacity
        self.clients = OrderedDict()
        self.lock = threading.Lock()

    def retry_after(self, client):
        with self.lock:
            now = time.monotonic()
            while self.clients and next(iter(self.clients.values()))[0] <= now:
                self.clients.popitem(last=False)
            if client not in self.clients:
                if len(self.clients) >= self.capacity:
                    self.clients.popitem(last=False)
                self.clients[client] = [now + self.seconds, 0]
            row = self.clients[client]
            if row[1] >= self.limit:
                return max(1, math.ceil(row[0] - now))
            row[1] += 1
            return 0


def database_ok():
    url = os.getenv('STRATUM_DATABASE_URL')
    if url:
        import psycopg
        with psycopg.connect(url, connect_timeout=3, autocommit=True) as db:
            db.execute("SET statement_timeout = '2s'")
            return db.execute('SELECT 1').fetchone() == (1,)
    if os.getenv('RENDER'):
        return False
    # Never invoke schema creation, migrations or workspace writes on a probe.
    token = store.workspace.set('account_registry_v6')
    try:
        path = Path(store.path()).resolve()
    finally:
        store.workspace.reset(token)
    if not path.exists():
        # A clean local install has no registry until its first sign-in.
        parent = next(p for p in path.parents if p.exists())
        return parent.is_dir() and os.access(parent, os.W_OK | os.X_OK)
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
        db.execute('PRAGMA schema_version').fetchone()
        return os.access(path, os.W_OK)


def redis_ok():
    if not os.getenv('STRATUM_REDIS_URL'):
        return not os.getenv('RENDER')
    with identity.redis.Redis.from_url(os.environ['STRATUM_REDIS_URL'],
            socket_connect_timeout=2, socket_timeout=2, retry=Retry(NoBackoff(), 0)) as db:
        return db.ping()


class Readiness:
    """Coalesce requests so an unauthenticated probe cannot fan out connections."""
    def __init__(self):
        self.lock = threading.Lock()
        self.until = 0
        self.ok = False

    def check(self):
        if time.monotonic() >= self.until and self.lock.acquire(blocking=False):
            try:
                if time.monotonic() >= self.until:
                    failed = []
                    for name, probe in [('database', database_ok), ('redis', redis_ok)]:
                        try:
                            if probe():
                                continue
                        except Exception:
                            pass  # Exception text can contain connection strings.
                        failed.append(name)
                    self.ok = not failed
                    self.until = time.monotonic() + 15
                    if failed:
                        LOG.warning(json.dumps(dict(event='dependency_failure', services=failed)))
            finally:
                self.lock.release()
        if self.ok:
            return {'status':'ready'}
        return JSONResponse({'status':'unavailable'}, 503)


async def guarded(request, call_next, budget):
    if request.url.path.startswith('/api/'):
        # A burst of dashboard traffic must not consume the sign-in allowance.
        host = request.client.host if request.client else 'unknown'
        group = 'auth' if request.url.path.startswith('/api/v1/auth/') else 'workspace'
        delay = budget.retry_after((host, group))
        if delay:
            return JSONResponse({'detail':'Request limit reached. Please wait.'}, 429,
                                headers={'Retry-After':str(delay)})
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        origin = request.headers.get('origin')
        expected = os.getenv('STRATUM_PUBLIC_ORIGIN') or os.getenv('RENDER_EXTERNAL_URL') or str(request.base_url)
        site = request.headers.get('sec-fetch-site')
        if site in ('cross-site','same-site') or (origin is not None and origin.rstrip('/') != expected.rstrip('/')):
            return JSONResponse({'detail':'Cross-origin write blocked'}, 403)
        size = request.headers.get('content-length','0')
        if len(request.headers.getlist('content-length')) > 1 or ('transfer-encoding' in request.headers and 'content-length' in request.headers):
            return JSONResponse({'detail':'Ambiguous request length'}, 400)
        if not size.isascii() or not size.isdigit() or len(size)>18:
            return JSONResponse({'detail':'Invalid content length'}, 400)
        if int(size) > body_limit(request.url.path):
            return JSONResponse({'detail':'Request too large'}, 413)
    return await call_next(request)


def protect(request, response, request_id):
    response.headers['X-Request-ID'] = request_id
    response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
    if request.url.scheme == 'https' or os.getenv('RENDER'):
        response.headers['Strict-Transport-Security'] = 'max-age=31536000'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Content-Security-Policy']=("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; connect-src https://huggingface.co https://*.huggingface.co https://*.hf.co https://raw.githubusercontent.com https://*.githubusercontent.com https://*.xethub.hf.co; object-src 'none'; frame-ancestors 'none'" if request.url.path=='/assets/webllm-worker.js' else "default-src 'self'; script-src 'self'; worker-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
    response.headers['Cache-Control']='no-store'


class AccessRedaction(logging.Filter):
    """Uvicorn's default access format would also print query strings and client IPs."""
    def filter(self, record):
        if isinstance(record.args, tuple) and len(record.args) == 5:
            _, method, _, version, status = record.args
            record.args = ('-', method, '[redacted]', version, status)
        return True


def install(app):
    logging.getLogger('uvicorn.access').addFilter(AccessRedaction())
    ready = Readiness()
    app.state.budget = Budget()
    app.state.expensive_budget = Budget(limit=30)
    app.add_middleware(BodyLimit)
    app.add_api_route('/ready', ready.check, methods=['GET'], include_in_schema=False)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        # Pydantic's default response may repeat an entire submitted body.
        return JSONResponse({'detail':'Check the supplied fields and try again.'}, 422)

    @app.middleware('http')
    async def observe(request, call_next):
        started = time.perf_counter()
        request_id = secrets.token_hex(12)
        try:
            response = await guarded(request, call_next, request.app.state.budget)
        except Exception:
            response = JSONResponse({'detail':'Service error. Please try again later.'}, 500)
        protect(request, response, request_id)
        status = response.status_code
        # Route templates only. Do not log raw paths, query parameters or identities.
        route = getattr(request.scope.get('route'), 'path', None) or 'unmatched'
        event = 'request'
        if status == 429:
            event = 'rate_limited'
        elif status >= 500:
            event = 'service_error'
        elif status >= 400 and request.url.path.startswith('/api/v1/auth/'):
            event = 'auth_failure'
        method = request.method if request.method in ('GET','HEAD','POST','PUT','PATCH','DELETE','OPTIONS') else 'OTHER'
        LOG.info(json.dumps(dict(event=event, request_id=request_id, method=method,
            route=route, status=status, duration_ms=round((time.perf_counter()-started)*1000, 2))))
        return response
