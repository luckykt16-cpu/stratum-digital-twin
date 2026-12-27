@echo off
setlocal DisableDelayedExpansion
title STRATUM AI V6 - PostgreSQL recovery
set "ROOT=%LOCALAPPDATA%\StratumAI\v6"
set "PY=%ROOT%\backup-env\Scripts\python.exe"
set "TOOL=%~dp0backup_v6.py"
if not exist "%TOOL%" (
  echo Keep BACKUP_V6.bat and backup_v6.py together in the same folder.
  goto end
)
if exist "%PY%" goto deps
py -3.12 -m venv "%ROOT%\backup-env"
if errorlevel 1 (
  echo Install Python 3.12 with the Windows launcher and retry.
  goto end
)
:deps
"%PY%" -c "import win32crypt, psycopg, cryptography" >nul 2>&1
if not errorlevel 1 goto menu
"%PY%" -m pip install "cryptography>=45,<51" "psycopg[binary]>=3.2,<4" "pywin32>=306"
if errorlevel 1 goto end
:menu
cls
echo STRATUM AI V6  /  Neon PostgreSQL
echo.
echo 1. Generate a new recovery key once
echo 2. Back up now without saving credentials
echo 3. Verify an encrypted backup
echo 4. Restore into a NEW empty recovery database
echo 5. Back up and save a Windows profile for daily use
echo 6. Enable a daily backup at 9 PM local time
echo 7. Open the backup folder
echo 8. Run the saved profile now
echo 9. Exit
echo.
choice /c 123456789 /n /m "Choose an option "
if errorlevel 9 exit /b
if errorlevel 8 goto saved
if errorlevel 7 goto folder
if errorlevel 6 goto daily
if errorlevel 5 goto profile
if errorlevel 4 goto recover
if errorlevel 3 goto check
if errorlevel 2 goto once
"%PY%" "%TOOL%" keygen
goto wait
:once
"%PY%" "%TOOL%" backup
goto wait
:check
set "OP=verify"
goto choose
:recover
set "OP=restore"
:choose
set "FILE="
for /f "usebackq delims=" %%F in (`powershell.exe -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; $f=New-Object System.Windows.Forms.OpenFileDialog; $f.InitialDirectory=Join-Path $env:ROOT 'backups'; $f.Filter='STRATUM backups'+[char]124+'*.s6backup'; if($f.ShowDialog() -eq 'OK'){$f.FileName}"`) do set "FILE=%%F"
if not defined FILE goto menu
"%PY%" "%TOOL%" %OP% "%FILE%"
goto wait
:profile
echo This saves your URL and recovery key using Windows user protection.
choice /m "Save or replace this user's backup profile"
if errorlevel 2 goto menu
"%PY%" "%TOOL%" setup
goto wait
:daily
if not exist "%ROOT%\backup-settings.bin" (
  echo Complete option 5 first.
  goto wait
)
echo Daily backups require your computer to be on and your account signed in.
choice /m "Register or replace the STRATUM AI V6 Backup task"
if errorlevel 2 goto menu
copy /y "%TOOL%" "%ROOT%\backup_v6.py" >nul
if errorlevel 1 goto wait
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $arg=[string][char]34+(Join-Path $env:ROOT 'backup_v6.py')+[char]34+' scheduled'; $a=New-ScheduledTaskAction -Execute $env:PY -Argument $arg; $t=New-ScheduledTaskTrigger -Daily -At '21:00'; $s=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries; Register-ScheduledTask -TaskName 'STRATUM AI V6 Backup' -Action $a -Trigger $t -Settings $s -Force"
goto wait
:folder
if not exist "%ROOT%\backups" mkdir "%ROOT%\backups"
start "" "%ROOT%\backups"
goto menu
:saved
"%PY%" "%TOOL%" scheduled
:wait
pause
goto menu
:end
pause
