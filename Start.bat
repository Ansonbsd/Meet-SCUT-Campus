@echo off
cd /d "%~dp0"
title Meet SCUT
runtime\python.exe -B server.py
if errorlevel 1 pause
