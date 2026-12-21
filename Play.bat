@echo off
cd /d "%~dp0"
python -X utf8 game.py
if errorlevel 1 pause
