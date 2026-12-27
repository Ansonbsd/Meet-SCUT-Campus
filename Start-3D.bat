@echo off
cd /d "%~dp0"
title Meet SCUT - 3D
runtime\python.exe -B server.py --walk
if errorlevel 1 pause
