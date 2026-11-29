@echo off
REM 编译 gemv 对照实验：vcvars64 + 官方 CUDA Toolkit 12.4 (E:\work\test4\cuda-toolkit)
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
if errorlevel 1 ( echo VCVARS_FAILED & exit /b 1 )
set PATH=E:\work\test4\cuda-toolkit\bin;%PATH%
set CUDA_PATH=E:\work\test4\cuda-toolkit
nvcc --version | findstr /C:"release" || ( echo NVCC_FAILED & exit /b 1 )
nvcc -O3 -arch=sm_86 "%~dp0gemv_naive_vs_tuned.cu" -o "%~dp0gemv.exe" || ( echo COMPILE_FAILED & exit /b 1 )
echo BUILD_OK
