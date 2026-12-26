# STRATUM AI V6 sign-in

Create an account with email and a password of at least 12 characters. V6 sends a six-digit email code once and activates the account after verification. Until then Redis holds only a temporary salted password hash, verification metadata and a keyed code digest. Verified users sign in using their password, even during delivery outages. Unverified older password accounts need one email code after entering the correct password.

Google and phone can no longer create a passwordless session. Previous email-only or Google users should use Create an account with their original email to set a password and verify ownership. Previous phone-only users should use the optional mobile recovery field on that form to verify the old phone first, then verify their email. This field appears only when SMS and email senders are configured.

## Forgot password

Select Forgot password, enter your verified account email and request a code. Enter the latest six digits in the same tab and choose a password of at least 12 characters. A successful reset signs out all devices and preserves the account workspace. Sign in again. Unverified accounts cannot use this flow. Requests show the same response for unknown addresses. If mail is missing, check spam and resend after 60 seconds. Administrators should check delivery logs for provider errors.

## Quick setup on Windows

1. Install or start Docker Desktop for local Redis, or have a private managed Redis TLS URL available. If redis-server is already on your PATH, the launcher uses it directly.
2. Close any running STRATUM server. Double-click SETUP_LOGIN.bat and select 1. Press Enter for local Redis or paste your private rediss:// URL into the hidden prompt. The tool tests Redis before saving.
3. Use a dedicated Gmail mailbox with [2-Step Verification](https://myaccount.google.com/security) enabled. Open [Google App Passwords](https://myaccount.google.com/apppasswords) from the setup tool and generate a password for STRATUM AI. Enter the mailbox and the app password in the Windows prompt only. Some Google accounts restrict app passwords. Never use your normal Gmail password.
4. Start START_STRATUM.bat. Select Create an account and enter your email and a password. If you previously created a password account, sign in with Password first and verify the message. This connects your old workspace to your verified email.
5. Optional phone-only account recovery setup uses option 2 after Gmail. It checks an existing Twilio account and SMS-capable Twilio sender number. It does not buy a number or send a test message. Check provider costs before enabling SMS.
6. Option 3 tests Redis and reports which senders have saved settings. It does not test delivery. Windows protects saved settings with DPAPI in %LOCALAPPDATA%\StratumAI\v6\delivery.bin, outside the project. The settings apply to this Windows user's local V6 launchers. Existing process environment variables take precedence. Repeat setup to change a sender.

The Redis process started locally uses a random port and password and stops with a normal launcher exit. Its temporary codes are lost on restart. For hosted use, follow the separate instructions below.

## Activate verified sign-in on a server

Supply environment variables to the backend process through your host secret manager or Windows environment settings. Restart the server after changes. The launcher does not read .env automatically. Never commit credentials, include them in a ZIP, or put them in browser code.

1. Set STRATUM_REQUIRE_CODES=1, STRATUM_PUBLIC_ORIGIN to the exact browser origin without a trailing slash and STRATUM_COOKIE_SECURE=1 for HTTPS. For local Google testing use http://127.0.0.1:8000 and leave secure cookies unset. Confirm the launcher chose port 8000. Use HTTPS on any public host. Do not enable legacy access tokens or recovery mode.
2. Set STRATUM_REDIS_URL to a private Redis 6.2+ connection URL. Use the internal URL on the private Render network or TLS (rediss) for external connections. The cache must support transactions, WATCH, GETDEL, KEEPTTL and EVAL. Set STRATUM_OTP_SECRET to a unique random value of at least 32 characters. Generate one locally with python -c "import secrets; print(secrets.token_urlsafe(48))". Use the same secret on all workers.
3. For hosted HTTPS email, set STRATUM_BREVO_API_KEY and STRATUM_SMTP_FROM to the API key and verified sender respectively. This takes priority over SMTP. For SMTP instead, set STRATUM_SMTP_HOST, STRATUM_SMTP_FROM, STRATUM_SMTP_USER and STRATUM_SMTP_PASSWORD for an authenticated sender. STRATUM_SMTP_PORT defaults to 465 and requires implicit TLS. Check outbound mail connectivity. An unconfigured email sender blocks new registration and first-time verification.
4. To recover older phone-only accounts, set STRATUM_TWILIO_SID, STRATUM_TWILIO_TOKEN and STRATUM_TWILIO_FROM. Check provider costs before enabling SMS.
5. Check /api/v1/auth/mode for the enabled methods. The flags indicate configuration presence only. Verify real delivery and sign-in with test accounts before inviting users. Keep provider credentials separate from workspace data and retain backups of the database. Redis stores short-lived challenges and limits. Losing Redis invalidates pending codes.

Codes expire after five minutes or five wrong guesses. Each destination has a one-minute resend cooldown, five sends per 15 minutes and a shared IP limit of 20 requests per 15 minutes. Configure trusted proxy addresses and additional rate limits at the edge. Never log passwords, codes, tokens or request bodies. SMS and email codes alone are single-factor access. For sensitive records add passkeys, recovery controls and a security review before launch.

## Tests

From backend, install requirements.txt and set TEST_REDIS_URL to a disposable Redis 6.2+ database. Run python -m unittest discover -s tests. Authentication tests use temporary SQLite workspaces, real Redis, intercepted email and SMS. They skip when TEST_REDIS_URL is absent. Run provider tests separately with authorized recipients.
