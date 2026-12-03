@echo off
cd /d "%~dp0"
title ALYANTE MES INTELLIGENCE 2.0 - Porta 8080
.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers 2
pause
