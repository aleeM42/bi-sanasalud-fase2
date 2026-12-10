@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================================
echo  Hospital SanaSalud — Ejecucion ETL INICIAL
echo ============================================================================
call "..\.venv\Scripts\python.exe" -m etl.main --modo inicial
echo.
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] El ETL inicial termino con errores (codigo %ERRORLEVEL%).
) else (
    echo [OK] ETL inicial completado satisfactoriamente.
)
pause
