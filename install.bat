@echo off
setlocal enabledelayedexpansion

title JSOMTECH MEDIA ARCHIVE - Windows Installer
color 0B

echo ============================================================================
echo   JSOMTECH MEDIA ARCHIVE + BEHANCE PORTFOLIO AUTOMATION - Setup Wizard
echo   "Your Creative History. Organized. Preserved. Accessible."
echo ============================================================================
echo.

cd /d "%~dp0"

REM 1. Check Python installation
echo [1/6] Checking Python 3.11+ installation...
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found in PATH.
    echo Please install Python 3.11 or newer from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

python -c "import sys; assert sys.version_info >= (3, 11), sys.version" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.11 or newer is required.
    python --version
    pause
    exit /b 1
)
python --version

REM 2. Check Node.js & npm installation
echo.
echo [2/6] Checking Node.js and npm installation...
where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js was not found in PATH.
    echo Please install Node.js LTS (18+ or 20+/22+) from https://nodejs.org/
    pause
    exit /b 1
)
node --version
call npm --version

REM 3. Create Python Virtual Environment
echo.
echo [3/6] Creating Python virtual environment (.venv)...
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create Python virtual environment.
        pause
        exit /b 1
    )
) else (
    echo Virtual environment already exists. Reusing .venv.
)

REM 4. Install Backend Dependencies
echo.
echo [4/6] Installing Python backend dependencies...
call ".venv\Scripts\python.exe" -m pip install --upgrade pip
call ".venv\Scripts\pip.exe" install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install Python dependencies from requirements.txt.
    pause
    exit /b 1
)

REM 5. Install Frontend Dependencies & Build UI
echo.
echo [5/6] Installing React frontend dependencies...
pushd frontend
call npm install
if errorlevel 1 (
    popd
    echo [ERROR] Failed to install frontend npm dependencies.
    pause
    exit /b 1
)
call npm run build
if errorlevel 1 (
    popd
    echo [ERROR] Frontend TypeScript/Vite build failed.
    pause
    exit /b 1
)
popd

REM 6. Prepare configuration files and archive directories
echo.
echo [6/6] Initializing JSOMTECH_MEDIA_ARCHIVE directories and configuration...
if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [CREATED] .env copied from .env.example (edit .env or configure via Dashboard UI).
) else (
    echo [OK] Existing .env file preserved.
)

call ".venv\Scripts\python.exe" scripts\init_archive.py
if errorlevel 1 (
    echo [ERROR] Failed to initialize archive directories and SQLite database.
    pause
    exit /b 1
)

echo.
echo ============================================================================
echo   INSTALLATION COMPLETE!
echo   Next step: Double-click start.bat to launch JSOMTECH MEDIA ARCHIVE.
echo ============================================================================
echo.
pause
endlocal
