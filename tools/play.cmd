@echo off
rem Free play: double-click. Keep this window open; it saves the run's logs when the game closes. Gate runs go through gate_desk.cmd.
rem From a prompt: tools\play.cmd -Seed 7, or -Darkroom to open the darkroom before G0 has its verdict.
cd /d "%~dp0.."
pwsh -NoProfile -File tools\run_stringer.ps1 -Mode play %*
if errorlevel 1 pause
