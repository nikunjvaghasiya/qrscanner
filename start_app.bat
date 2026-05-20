@echo off
echo Starting Unique QR Application...

:: Change to the directory where the batch file is located
cd /d "%~dp0"

:: Check if virtual environment exists
if not exist venv\Scripts\activate (
    echo Creating virtual environment...
    python -m venv venv
    echo Installing dependencies...
    call venv\Scripts\activate
    pip install -r requirements.txt
    
    :: Ask if database needs to be initialized on first run
    echo Virtual environment created successfully!
    echo If this is your first time, make sure PostgreSQL is running and your DATABASE_URL is configured.
    set /p init_db="Do you want to initialize the database? (y/n): "
    if /i "%init_db%"=="y" (
        python init_db.py
    )
) else (
    call venv\Scripts\activate
)

:: Start the Flask app in the background
echo Starting Flask Server...
start /b flask run

:: Wait a few seconds for the server to start
timeout /t 3 /nobreak > NUL

:: Open the browser to the local app
echo Opening browser...
start http://127.0.0.1:5000

echo Application is running!
echo Do not close this window if you want the server to keep running.
echo To stop the server, just close this command prompt window.
