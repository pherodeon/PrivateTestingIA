@echo off
rem Ejecucion completa: descarga + carga + embeddings. Log en logs\run.log
cd /d "%~dp0"
if not exist logs mkdir logs
.venv\Scripts\python.exe download.py >> logs\run.log 2>&1 || exit /b 1
.venv\Scripts\python.exe backfill.py >> logs\run.log 2>&1
.venv\Scripts\python.exe ingest.py >> logs\run.log 2>&1
