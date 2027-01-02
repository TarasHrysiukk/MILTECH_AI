@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe
"%PY%" -m pip install pyinstaller || goto :error
"%PY%" build_onefile.py || goto :error
echo Готово: dist\MILTECH_AI.exe
pause
exit /b

:error
echo ПОМИЛКА. Зробіть скриншот цього вікна.
pause
exit /b 1
