@echo off
rem Knox's gate desk: double-click. Keep this window open while you use the page; everything is saved as you go.
cd /d "%~dp0.."
C:\Python313\python.exe tools\gate_desk.py %*
