@echo off
rem paperflow one-click launcher for Windows: put a copy on the desktop and edit the two paths.
rem Opens Zotero, then runs "paperflow run" minimised in the background (log: %USERPROFILE%\.paperflow\paperflow.log).
set ZOTERO_EXE=C:\Program Files\Zotero\zotero.exe
set PAPERFLOW_EXE=paperflow
start "" "%ZOTERO_EXE%"
if not exist "%USERPROFILE%\.paperflow" mkdir "%USERPROFILE%\.paperflow"
start "paperflow" /min cmd /c ""%PAPERFLOW_EXE%" run >> "%USERPROFILE%\.paperflow\paperflow.log" 2>&1"
