@echo off
REM 编译 ocr_prep 并运行 C++ 单元测试（Windows，优先 MSVC，回退 MinGW g++）
setlocal
cd /d "%~dp0"
if not exist bin mkdir bin
set SRCS=src\image.cpp src\integral.cpp src\filters.cpp src\geometry.cpp src\pipeline.cpp
where cl >nul 2>nul
if %errorlevel%==0 (
    cl /nologo /std:c++17 /O2 /EHsc /Iinclude /Febin\ocr_prep.exe %SRCS% src\main.cpp
    if errorlevel 1 exit /b 1
    cl /nologo /std:c++17 /O2 /EHsc /Iinclude /Febin\ocr_prep_test.exe %SRCS% tests\test_ocr_prep.cpp
    if errorlevel 1 exit /b 1
) else (
    g++ -std=c++17 -O2 -Wall -Wextra -Iinclude %SRCS% src\main.cpp -o bin\ocr_prep.exe
    if errorlevel 1 exit /b 1
    g++ -std=c++17 -O2 -Wall -Wextra -Iinclude %SRCS% tests\test_ocr_prep.cpp -o bin\ocr_prep_test.exe
    if errorlevel 1 exit /b 1
)
bin\ocr_prep_test.exe
if errorlevel 1 exit /b 1
echo built: bin\ocr_prep.exe
