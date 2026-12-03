@echo off
cd /d "%~dp0"
title ALYANTE MES BI 2.0 - Installazione Dipendenze
python -m venv .venv
.venv\Scripts\python.exe -m pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -r requirements.txt
pause
