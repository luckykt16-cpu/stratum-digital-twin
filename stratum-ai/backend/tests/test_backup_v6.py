"""Recovery drill on unique throwaway databases created on the CI test server."""
import os
from pathlib import Path
import secrets
import sys
import tempfile
import unittest
from unittest.mock import patch
from app import store, accounts

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
try:
    import backup_v6 as vault
finally:
    sys.path.pop(0)


class BackupTests(unittest.TestCase):
    def test_connection_guards(self):
        for url in ('postgresql://u@db.example/name','postgresql://u@db-pooler.example/name?sslmode=require'):
            with self.assertRaises(vault.Stop):
                vault.connection(url)
        with self.assertRaises(vault.Stop):
            vault.restore(Path('unused'),secrets.token_bytes(32),'postgresql://u@localhost/production')

    def test_no_credentials_on_command_line(self):
        params=vault.connection('postgresql://u:fake@db.example/name?sslmode=require&channel_binding=require')
        with patch.object(vault,'tool',return_value='pg_dump'),patch.object(vault.subprocess,'Popen') as call:
            proc=call.return_value.__enter__.return_value
            proc.stdout.read.return_value=b'PGDMP'
            proc.wait.return_value=0
            vault.run('pg_dump',['--no-password'],params)
            self.assertNotIn('fake',str(call.call_args.args))
            self.assertEqual(call.call_args.kwargs['env']['PGCHANNELBINDING'],'require')

    @unittest.skipUnless(os.getenv('STRATUM_TEST_POSTGRES_URL'),'Requires disposable PostgreSQL')
    def test_recovery_drill(self):
        import psycopg
        from psycopg import sql
        from urllib.parse import urlsplit
        url=urlsplit(os.environ['STRATUM_TEST_POSTGRES_URL'])
        if url.hostname not in ('127.0.0.1','localhost'):
            self.skipTest('Recovery drills only run against local PostgreSQL')
        admin=self.enterContext(psycopg.connect(url.geturl(),autocommit=True))
        # Hosted Linux runners can have multiple PostgreSQL client versions.
        bin_dir=Path('/usr/lib/postgresql')/str(admin.info.server_version//10000)/'bin'
        if (bin_dir/'pg_dump').is_file() and (bin_dir/'pg_restore').is_file():
            self.enterContext(patch.dict(os.environ, STRATUM_PG_BIN=str(bin_dir)))
        def newdb(prefix):
            name=prefix+secrets.token_hex(8)
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
            self.addCleanup(admin.execute,sql.SQL('DROP DATABASE {}').format(sql.Identifier(name)))
            return url._replace(path='/'+name).geturl()
        source=newdb('stratum_drill_')
        dest=newdb('stratum_restore_')
        tmp=Path(self.enterContext(tempfile.TemporaryDirectory()))
        key=secrets.token_bytes(32)
        users=[]
        with patch.dict(os.environ, STRATUM_DATABASE_URL=source):
            for i,currency in enumerate(['INR','EUR']):
                email=f'owner{i}@example.invalid'
                owner=accounts.register(email,'temporary-drill-password')
                accounts.activate(email,{'workspace':owner})
                users.append((email,owner,accounts.issue(owner)))
                accounts.throttle(email,'test')
                token=store.workspace.set(owner)
                try:
                    store.append([('2026-01-02','Coffee',1,1578123+i,530000,107000)],'Cafe',currency)
                    with store.db() as c:
                        c.execute("INSERT INTO documents(title,content) VALUES(?,?)",('title','private'+str(i)))
                        c.execute("INSERT INTO decisions(label,result) VALUES(?,?)",('price','{}'))
                finally:
                    store.workspace.reset(token)
            archive=vault.backup(source,key,tmp)
            self.assertTrue(accounts.session(users[0][2]))
            self.assertNotIn(b'owner0@example.invalid',archive.read_bytes())
            self.assertEqual(list(tmp.iterdir()),[archive])
        with self.assertRaises(vault.Stop):
            vault.restore(archive,secrets.token_bytes(32),dest)
        bad=tmp/'bad'
        raw=archive.read_bytes()
        bad.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaises(vault.Stop):
            vault.restore(bad,key,dest)
        with patch.object(vault,'LIMIT',1), self.assertRaisesRegex(vault.Stop,'pilot limit'):
            vault.backup(source,key,tmp)
        self.assertEqual(list(tmp.glob('*.s6backup')),[archive])
        vault.restore(archive,key,dest)
        with self.assertRaisesRegex(vault.Stop,'existing objects'):
            vault.restore(archive,key,dest)
        with patch.dict(os.environ,STRATUM_DATABASE_URL=dest):
            with accounts.registry() as c:
                for table in ('sessions','auth_attempts'):
                    self.assertEqual(c.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
                self.assertEqual(c.execute('SELECT count(*) FROM identities').fetchone()[0],2)
            for i,(email,owner,session) in enumerate(users):
                self.assertFalse(accounts.session(session))
                self.assertEqual(accounts.login(email,'temporary-drill-password'),owner)
                token=store.workspace.set(owner)
                try:
                    business,rows=store.load()
                    self.assertEqual(business['currency'],['INR','EUR'][i])
                    self.assertEqual(rows,[('2026-01-02','Coffee',1,1578123+i,530000,107000)])
                    with store.db() as c:
                        self.assertEqual(c.execute('SELECT content FROM documents').fetchall(),[('private'+str(i),)])
                        self.assertEqual(c.execute('SELECT label FROM decisions').fetchall(),[('price',)])
                        self.assertEqual(c.execute('SELECT count(*) FROM batches').fetchone()[0],1)
                        self.assertEqual(c.execute("INSERT INTO documents(title,content) VALUES('new','ok') RETURNING id").fetchone()[0],2)
                finally:
                    store.workspace.reset(token)
