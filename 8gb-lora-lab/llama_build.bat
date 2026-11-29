@echo off
REM 编译 llama.cpp CUDA 版（VS2019 + CUDA 12.4 + sm_86，只编 llama-bench/llama-cli）
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
if errorlevel 1 ( echo VCVARS_FAILED & exit /b 1 )
set PATH=E:\work\test4\cuda-toolkit\bin;E:\work\test4\venv\Scripts;%PATH%
set CUDA_PATH=E:\work\test4\cuda-toolkit
cd /d E:\work\test4

cmake -S llama.cpp -B build -G "Visual Studio 16 2019" -A x64 ^
  -DGGML_CUDA=ON ^
  -DCUDAToolkit_ROOT=E:/work/test4/cuda-toolkit ^
  -DCMAKE_CUDA_ARCHITECTURES=86 ^
  -DLLAMA_CURL=OFF ^
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5
if errorlevel 1 ( echo CONFIGURE_FAILED & exit /b 1 )

cmake --build build --config Release --target llama-bench llama-cli -j
if errorlevel 1 ( echo BUILD_FAILED & exit /b 1 )
echo LLAMA_BUILD_OK
dir /b build\Release\llama-bench.exe build\Release\llama-cli.exe 2>nul
