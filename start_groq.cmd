@echo off
cd /d "%~dp0"
python groq_audio.py
if errorlevel 1 pause
