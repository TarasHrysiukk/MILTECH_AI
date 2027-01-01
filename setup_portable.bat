@echo off
chcp 65001 >nul
cd /d "%~dp0"
set VER=3.13.15

if exist python\python.exe (
    echo Папка python вже є. Щоб встановити заново, видаліть її.
    pause & exit /b
)

echo [1/3] Завантажую Python %VER%...
curl -fL -o python.zip https://www.python.org/ftp/python/%VER%/python-%VER%-embed-amd64.zip || goto :error
mkdir python
tar -xf python.zip -C python || goto :error
del python.zip

rem Вмикаємо бібліотеки та додаємо папку проєкту до шляхів імпорту
powershell -NoProfile -Command "$f='python\python313._pth'; (Get-Content $f) -replace '^#import site','import site' | Set-Content $f; Add-Content $f '..'" || goto :error

echo [2/3] Встановлюю pip...
curl -fL -o get-pip.py https://bootstrap.pypa.io/get-pip.py || goto :error
python\python.exe get-pip.py --no-warn-script-location || goto :error
del get-pip.py

echo [3/3] Встановлюю бібліотеки, це кілька хвилин...
python\python.exe -m pip install --no-warn-script-location -r requirements.txt || goto :error

echo Готово. Запускайте start_portable.bat
pause
exit /b

:error
echo ПОМИЛКА. Зробіть скриншот цього вікна.
pause
exit /b 1
