@echo off
cd /d "%~dp0"
echo ============================================
echo   Building ANKITA TRADERS Billing (.exe)
echo ============================================
echo.
python -m pip install --upgrade pyinstaller
if errorlevel 1 (
    echo Failed to install PyInstaller. Please check your internet connection.
    pause
    exit /b 1
)

python -m PyInstaller --noconfirm --onefile --windowed ^
    --name "AnkitaTradersBilling" ^
    --icon "assets\app_icon.ico" ^
    --add-data "assets;assets" ^
    --add-data "templates;templates" ^
    --add-data "static;static" ^
    main.py

if errorlevel 1 (
    echo.
    echo Build failed. Please check the error message above.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   DONE! Your .exe file is ready at:
echo   %~dp0dist\AnkitaTradersBilling.exe
echo   You can copy it to Desktop or share it!
echo ============================================
pause
