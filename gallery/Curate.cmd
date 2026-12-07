@echo off
rem Double-click to open the Gallery Curator. It keeps running in the
rem background (no window to close) until you sign out or restart; double-click
rem again any time to reopen the page.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Setting up the first time, one moment...
  python -m venv .venv
  .venv\Scripts\python.exe -m pip install -q -r requirements.txt
)
start "" .venv\Scripts\pythonw.exe -I tools\curate.py
