"""Start a private, temporary Redis for the local STRATUM launcher."""
import atexit
import os
import secrets
import shutil
import socket
import subprocess
import time

import redis


def check(url):
    client = redis.Redis.from_url(url, socket_connect_timeout=3, socket_timeout=4)
    slot = 'stratum:probe:' + secrets.token_hex(16)
    with client:
        client.set(slot, '1', ex=30)
        with client.pipeline() as transaction:
            transaction.watch(slot)
            transaction.multi()
            transaction.set(slot, '2', keepttl=True)
            transaction.execute()
        if client.eval("return redis.call('get',KEYS[1])", 1, slot) != b'2' or client.getdel(slot) != b'2':
            raise RuntimeError('Redis did not pass the verification check.')


def start():
    if os.getenv('STRATUM_REDIS_URL'):
        check(os.environ['STRATUM_REDIS_URL'])
        return
    native = shutil.which('redis-server')
    docker = shutil.which('docker')
    if not native and not docker:
        raise RuntimeError('Start Docker Desktop or supply a private Redis URL in setup.')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    password = secrets.token_hex(32)
    url = f'redis://:{password}@127.0.0.1:{port}/0'
    config = f'requirepass {password}\nsave ""\nappendonly no\n'
    if native:
        args = [native, '-']
        config += f'bind 127.0.0.1\nport {port}\n'
    else:
        name = 'stratum-auth-' + secrets.token_hex(6)
        args = [docker, 'run', '--rm', '-i', '--name', name, '-p',
                f'127.0.0.1:{port}:6379', 'redis:7-alpine', 'redis-server', '-']
        print('Starting Redis in Docker. The first run may download the Redis image.')
    process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
    def stop():
        if process.poll() is None:
            if not native:
                subprocess.run([docker, 'stop', '-t', '2', name], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=12)
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=8)
    atexit.register(stop)
    process.stdin.write(config.encode())
    process.stdin.close()
    for _ in range(1200 if not native else 60):
        if process.poll() is not None:
            break
        try:
            check(url)
            os.environ['STRATUM_REDIS_URL'] = url
            return
        except redis.exceptions.ConnectionError:
            time.sleep(.15)
    raise RuntimeError('Redis failed to start. Check Docker Desktop or the Redis installation.')
