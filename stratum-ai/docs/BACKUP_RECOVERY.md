# STRATUM AI V6 · PostgreSQL backup and recovery

## First backup on Windows

1. Install Python 3.12 with the Windows launcher and PostgreSQL client tools matching the Neon server major version. Both pg_dump and pg_restore are required. If needed, set STRATUM_PG_BIN to the PostgreSQL bin directory.
2. Keep BACKUP_V6.bat and backup_v6.py together in scripts. Double-click the batch file. The first run installs dependencies in a private virtual environment.
3. Choose **1** in a private terminal. Save the complete recovery key in a password manager. Keep it separate from the archives. Losing the key can make recovery impossible.
4. In Neon, select the live database and copy its **direct** connection string with pooling off and TLS enabled. Use a role with read access to all STRATUM schemas. Leave Render's connection unchanged.
5. Choose **2**. Paste the recovery key, then the direct URL at the hidden prompts. Press Enter after each. The terminal will not echo the characters.
6. Choose **7** to find the encrypted .s6backup file in `%LOCALAPPDATA%\StratumAI\v6\backups`. Copy it to a private location on another device. Choose **3** to verify that copy with the saved key. Never share credentials, screenshots of keys, or archives in GitHub or chat.

## Optional daily backups

Choose **5** to make a backup and store the URL and key together under Windows user protection (DPAPI). Anyone controlling your signed-in Windows account could use that profile. Choose **6** to register or replace the **STRATUM AI V6 Backup** task for 9 PM local time. Keep the PC on, connected and signed in. Choose **8** to test the profile now.

Check Task Scheduler for a successful run and confirm a new archive exists the next day. No off-device copying, alerts or automatic deletion are included. Check available space regularly. Repeat **5** after changing credentials and **6** after updating the script. Keep old recovery keys for older archives. To stop, disable the task in Task Scheduler. To remove the saved profile, delete only `%LOCALAPPDATA%\StratumAI\v6\backup-settings.bin` after securing the key separately.

## Recovery drill

1. Use a trusted archive only. Verify it with **3**. Verification checks integrity and the archive listing. A full restore tests usability.
2. Create a separate empty PostgreSQL database such as `stratum_restore_drill1` with the same major version or newer. Use an isolated environment with no public app access. Do not clone production records into it. Obtain its direct TLS URL using the database owner.
3. Choose **4**, select the archive, enter its key and the **new** database URL, then type the new database name to confirm. The tool checks the name and existing objects and restores in one transaction. It never switches Render automatically.
4. Validate account counts, workspace isolation, latest transaction dates, currencies, totals and documents in a private test environment. Keep outbound mail disabled. Dispose of test copies securely after validation.
5. For real recovery, pause writes, preserve the current database, and review changes since the snapshot, including deleted users and password changes. Reconcile missing records and secure affected accounts before reopening access. Use fresh Redis authentication state so outstanding codes expire. Only after approval, update STRATUM_DATABASE_URL in Render and verify sign-in and dashboard totals. Keep the original URL securely for rollback. Reconcile any new writes before switching back.

## Coverage and limits

One pg_dump snapshot covers the stratum_* schemas, including account password hashes and business records. Login sessions and authentication attempt rows are excluded. Redis, Render settings, database roles, grants, external files and other schemas require separate arrangements. The archive uses AES-256-GCM. Compressed dumps must fit in memory and stay within 256 MiB. Each PostgreSQL tool has a 15-minute timeout.

For a terminal workflow install backend/requirements-hosted.txt and run `python scripts/backup_v6.py` with `keygen`, `backup`, `verify <archive>` or `restore <archive>`. The default folder outside Windows is ~/StratumAI/v6/backups.

For automated tests use only a disposable local PostgreSQL server. Set STRATUM_TEST_POSTGRES_URL to a localhost test role with database creation rights. From backend run `python -m unittest discover -s tests -p test_backup_v6.py`. The drill creates and removes two uniquely named databases. Without the test URL the database drill is skipped.
