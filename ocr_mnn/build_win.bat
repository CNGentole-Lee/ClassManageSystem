@echo off
rem 编译轻量 MNN 识别 CLI（Windows / MSVC）。
rem 需要设置 MNN_ROOT（含 include\MNN 与 lib\MNN.lib / libMNN.dll）与 JPEG_ROOT（libjpeg-turbo）。
setlocal
set ROOT=%~dp0
if "%MNN_ROOT%"=="" (
  echo set MNN_ROOT to a directory containing include\MNN and lib\MNN.lib
  exit /b 2
)
if "%JPEG_ROOT%"=="" set JPEG_ROOT=C:\libjpeg-turbo64
if not exist "%ROOT%bin" mkdir "%ROOT%bin"

cl /nologo /std:c++17 /O2 /EHsc /I"%MNN_ROOT%\include" /I"%JPEG_ROOT%\include" /I"%ROOT%" ^
   "%ROOT%main.cpp" "%ROOT%pipeline.cpp" "%ROOT%mnn_rec.cpp" ^
   "%ROOT%names_file.cpp" "%ROOT%image_decode_fast.cpp" "%ROOT%image_decode_win.cpp" ^
   /link /OUT:"%ROOT%bin\ocr_mnn_cli.exe" ^
   "%MNN_ROOT%\lib\MNN.lib" "%JPEG_ROOT%\lib\jpeg.lib"
if errorlevel 1 exit /b 1
echo built: %ROOT%bin\ocr_mnn_cli.exe
