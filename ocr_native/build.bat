@echo off
REM 编译 ocr_prep（Windows，优先 MSVC，回退 MinGW g++；无需第三方库）
setlocal
cd /d "%~dp0"
if not exist bin mkdir bin
where cl >nul 2>nul
if %errorlevel%==0 (
    cl /nologo /std:c++17 /O2 /EHsc /Febin\ocr_prep.exe src\ocr_prep.cpp
) else (
    g++ -std=c++17 -O2 -Wall -Wextra src\ocr_prep.cpp -o bin\ocr_prep.exe
)
if errorlevel 1 exit /b 1
echo built: bin\ocr_prep.exe
