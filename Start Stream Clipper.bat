@echo off
rem Opens Stream Clipper without a console window. The Desktop shortcut does the same.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -X utf8 clipper.py app
