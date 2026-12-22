@echo off
rem Double-click to open RetainIQ. The steps are in infra\start.ps1.
title Starting RetainIQ
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\start.ps1"
if errorlevel 1 pause
