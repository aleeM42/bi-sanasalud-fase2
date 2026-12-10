@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================================
echo  Hospital SanaSalud — Ejecucion ETL INCREMENTAL (CDC)
echo ============================================================================
call "..\.venv\Scripts\python.exe" -m etl.main --modo incremental
echo.
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] El ETL incremental termino con errores (codigo %ERRORLEVEL%).
) else (
    echo [OK] ETL incremental completado satisfactoriamente.
)
pause
