#!/usr/bin/env bash
# 把 pip 装的 nvidia-* wheels 拼成标准 CUDA Toolkit 目录结构（nvcc 自己拼不出官方安装包，
# 但 nvcc/cudart/cublas 的文件都是官方 redist 内容）。产物: E:/work/test4/cuda-assembled
set -e
SP="$(./venv/Scripts/python.exe -c 'import nvidia,os;print(os.path.dirname(nvidia.__file__))')"
DEST="/e/work/test4/cuda-assembled"
rm -rf "$DEST"; mkdir -p "$DEST/bin" "$DEST/nvvm" "$DEST/include" "$DEST/lib/x64"

echo "source: $SP"
ls "$SP"

# nvcc: 编译器本体 + 内部工具 + libdevice
cp -r "$SP/cuda_nvcc/bin/." "$DEST/bin/" 2>/dev/null || echo "WARN no cuda_nvcc/bin"
[ -d "$SP/cuda_nvcc/nvvm" ] && cp -r "$SP/cuda_nvcc/nvvm/." "$DEST/nvvm/"
[ -d "$SP/cuda_nvcc/include" ] && cp -r "$SP/cuda_nvcc/include/." "$DEST/include/"

# 头文件: runtime + cublas + cuda_cccl 各自的 include 合并
for pkg in cuda_runtime cublas cuda_cccl; do
  if [ -d "$SP/$pkg/include" ]; then
    cp -r "$SP/$pkg/include/." "$DEST/include/"
    echo "merged include from $pkg"
  else
    echo "WARN $pkg has no include/"
  fi
done

# 库: 各包里所有 .lib（链接用）和 .dll（运行用）——位置不统一，全盘找
for pkg in cuda_runtime cublas cuda_nvcc cuda_cccl; do
  find "$SP/$pkg" -name '*.lib' -exec cp {} "$DEST/lib/x64/" \; 2>/dev/null || true
  find "$SP/$pkg" -name '*.dll' -exec cp {} "$DEST/bin/" \; 2>/dev/null || true
done
echo "libs found: $(ls "$DEST/lib/x64" | wc -l) files, dlls in bin: $(ls "$DEST/bin"/*.dll 2>/dev/null | wc -l)"

echo "=== assembled tree ==="
ls "$DEST/bin" | head -20
echo "--- include highlights ---"
ls "$DEST/include" | grep -E 'cuda_runtime\.h|cublas_v2\.h|cuda\.h|thrust' | head
echo "--- libs ---"
ls "$DEST/lib/x64" | head -20
echo "--- nvcc version ---"
"$DEST/bin/nvcc.exe" --version 2>&1 | tail -2 || echo "nvcc direct run failed (may need PATH/MSVC)"
echo "ASSEMBLE_DONE"
