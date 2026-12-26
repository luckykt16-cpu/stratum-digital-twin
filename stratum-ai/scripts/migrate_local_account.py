"""Offline migration from the legacy local SQLite workspace into an empty account.
Run only after stopping STRATUM and backing up backend/data.
"""
import getpass, os, sqlite3, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app import accounts, store

def main():
    if os.getenv('STRATUM_DATABASE_URL'):raise SystemExit('Only local SQLite is supported.')
    legacy=Path(store.path())
    if not legacy.is_file():raise SystemExit('Legacy database not found.')
    email=accounts.email_key(input('Account email: '))
    workspace=accounts.login(email,getpass.getpass('Account password: '))
    if not workspace:raise SystemExit('Incorrect account credentials.')
    token=store.workspace.set(workspace)
    try:
        target=Path(store.path())
        if target.exists():
            with store.db() as c:
                if any(c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('transactions','documents','decisions','batches')):
                    raise SystemExit('Target account is not empty. No data was modified.')
        print(f'Copy old records from {legacy.name} into {email}. Original stays unchanged.')
        if input('Type MIGRATE to continue: ')!='MIGRATE':return
        # Backup API provides a consistent SQLite copy; remove old empty target only via atomic replacement.
        tmp=target.with_suffix(target.suffix+'.migration')
        if tmp.exists():raise SystemExit('Migration temporary file already exists; review it first.')
        with sqlite3.connect(legacy) as source,sqlite3.connect(tmp) as dest:source.backup(dest)
        os.replace(tmp,target)
        store.load() # apply schema and legacy demo archive migration
        print('Migration complete. Sign in to view your records.')
    finally:store.workspace.reset(token)
if __name__=='__main__':main()
