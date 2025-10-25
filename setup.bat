@echo off
REM Grocery POS System - Windows Setup Script
title Grocery POS System Setup

echo ==========================================
echo   Grocery POS System - Automated Setup
echo ==========================================
echo.

REM Check Python installation
echo [1/8] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed
    echo Please install Python 3.8 or higher from python.org
    pause
    exit /b 1
)
python --version
echo ✓ Python is installed
echo.

REM Check pip installation
echo [2/8] Checking pip installation...
pip --version >nul 2>&1
if errorlevel 1 (
    echo Error: pip is not installed
    pause
    exit /b 1
)
echo ✓ pip is installed
echo.

REM Create virtual environment
echo [3/8] Creating virtual environment...
if exist venv (
    echo Virtual environment already exists, skipping...
) else (
    python -m venv venv
    echo ✓ Virtual environment created
)
echo.

REM Activate virtual environment
echo [4/8] Activating virtual environment...
call venv\Scripts\activate.bat
echo ✓ Virtual environment activated
echo.

REM Install dependencies
echo [5/8] Installing dependencies (this may take a few minutes)...
pip install -r requirements.txt --quiet
echo ✓ Dependencies installed
echo.

REM Run migrations
echo [6/8] Setting up database...
python manage.py migrate --no-input
echo ✓ Database created
echo.

REM Collect static files
echo [7/8] Collecting static files...
python manage.py collectstatic --no-input --clear
echo ✓ Static files collected
echo.

REM Create superuser
echo [8/8] Creating admin user...
echo.
echo Please enter your admin credentials:
python manage.py createsuperuser
echo.

REM Load sample data (optional)
echo.
set /p LOAD_SAMPLE="Would you like to load sample product data? (y/n): "
if /i "%LOAD_SAMPLE%"=="y" (
    echo Loading sample data...
    python manage.py populate_grocery --minimal
    echo ✓ Sample data loaded
)

REM Success message
echo.
echo ==========================================
echo   ✓ Setup completed successfully!
echo ==========================================
echo.
echo Next steps:
echo 1. Start the server: python manage.py runserver
echo 2. Open your browser: http://localhost:8000/admin/
echo 3. Login with your admin credentials
echo 4. Access POS Terminal: http://localhost:8000/pos/
echo.
echo Quick commands:
echo • Start server: python manage.py runserver
echo • Create user: python manage.py createsuperuser
echo • Import products: python manage.py bulk_import_products --file products.csv
echo • Load sample data: python manage.py populate_grocery
echo.
echo Happy selling! 🛒
echo.
pause