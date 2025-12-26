@echo off
echo Запуск Bot Discord Activity...
echo.

cd /d "%~dp0"

python bot_manager.py

if errorlevel 1 (
    echo.
    echo Программа завершилась с ошибкой.
    pause
)