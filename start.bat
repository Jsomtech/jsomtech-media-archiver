@echo off
setlocal

title JSOMTECH MEDIA ARCHIVE - Launcher
color 0A

cd /d "%~dp0"

echo ============================================================================
echo   JSOMTECH MEDIA ARCHIVE + BEHANCE PORTFOLIO AUTOMATION
echo   "Your Creative History. Organized. Preserved. Accessible."
echo ============================================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment (.venv) not found.
    echo Please run install.bat first to install backend and frontend dependencies.
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo [ERROR] Frontend dependencies not found (frontend\node_modules missing).
    echo Please run install.bat first.
    pause
    exit /b 1
)

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo [INFO] Created .env from .env.example. Configure Meta credentials in Dashboard UI.
    )
)

echo [1/3] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "JSOMTECH Archive Backend" cmd /k "cd /d "%~dp0" && .venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"

echo [2/3] Starting React Frontend on http://127.0.0.1:5175 ...
start "JSOMTECH Archive Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo [3/3] Waiting for services to initialize...
timeout /t 4 /nobreak >nul

echo Opening JSOMTECH MEDIA ARCHIVE in your default browser...
start "" "http://127.0.0.1:5175"

echo.
echo Both servers have been started in dedicated windows.
echo Close those two terminal windows to stop JSOMTECH MEDIA ARCHIVE gracefully.
echo.
endlocal
