# 没有 nvcc 也能写 CUDA 算子：从 37 到 83 tok/s

> CUDA Toolkit 3.19GB 的安装包，我试了 7 次，全部失败——错误码 `0xE0E80000`，与魔改驱动无关。但 CUDA 的编译器（NVRTC）本来就藏在 pip 包里：装不了 Toolkit，不等于写不了算子。
>
> 上一篇算过一笔账：8GB 卡纯读天花板 430 GB/s，现役推理引擎吃到 345，写算子最多再拱 20%。这一篇把那 20% 变成实验：同一道矩阵向量乘，两种写法，实测 37 tok/s 和 83 tok/s。

## 省流版

- 装 CUDA Toolkit 试了 7 次，全部失败（错误码 0xE0E80000，与魔改驱动无关）
- 但 CUDA 的编译器（NVRTC）本来就藏在 pip 包里——装不了 Toolkit 不等于写不了算子
- 手写两个 kernel：**naive 192 GB/s（等效 37 tok/s）vs tuned 432 GB/s（等效 83 tok/s）**
- **2.25 倍，只改 kernel 写法，不改硬件、不改框架**
- 顺带验证上一篇的除法：tuned 恰好打满 430 GB/s 的天花板

---

## 一、先讲失败：CUDA Toolkit 在这台机器上装不了

想手写 CUDA 算子，第一反应是装 CUDA Toolkit（自带 nvcc 编译器）。3.19GB 的官方安装包下完、SHA256 校验通过，然后：

```
EXIT = 0xE0E80000
```

试了七种姿势：`-s -toolkit`、加 `-y`（winget 同款参数）、直接跑二级安装器、补配置文件、默认路径和自定义路径……全部死在同一个码。翻安装器日志，它死在这个位置：

```
[system] Logging init OK
[NVI2.NVInstaller] No deferred cleanup instance found running.
（然后没了）
```

**连配置文件都没读、更没查过 GPU。** 顺便给"魔改驱动"脱个罪：所有尝试前后 `nvidia-smi` 都是 621.24，安装器死在引擎初始化阶段，压根没走到驱动检测。

不甘心，又试了三条旁路：

| 路线 | 结果 |
|---|---|
| conda-forge 的 `cuda-nvcc` 全家桶 | 26KB 空壳包（只有 LICENSE），官方源同样大小——整个 channel 就没带 Windows nvcc |
| NVIDIA redist 组件 .zip | 官方 CDN 按地区 301 跳转到 .cn 镜像，而 .cn 只镜像安装器路径，redist 全是 404 |
| GitHub 拉源码 | 直连被掐（Empty reply），codeload tarball 能下源码，但编译依然要 nvcc |

到这里可以给这台机器判死刑了：**Windows 上拿不到 nvcc**。我差点放弃。

---

## 二、绕道：编译器本来就在你电脑里

转折点：查 pip 包清单的时候发现，**`nvidia-cuda-nvrtc-cu12` 早就躺在环境里了**——那是 NVIDIA 官方的**运行时编译器（NVRTC）**。

它和 nvcc 的关系：nvcc 是个"总厨"，负责驱动代码预处理、编译、链接的全流程；**NVRTC 是直接把 CUDA 源码字符串编译成 PTX 的前端内核**，llama.cpp 编译后端的 JIT、triton 的很多路径，用的就是它。而它是个普通 DLL，不需要安装器、不需要管理员权限。

于是链路变成：

```
CUDA 源码字符串 → NVRTC 编译出 PTX → CUDA 驱动加载 → 发射 kernel → 用 torch 管内存
```

配合 `cuda-python`（NVIDIA 官方 Python 绑定），全程 Python 完成。踩了三个 API 坑，都是版本差异：

```python
from cuda.bindings import nvrtc
from cuda.bindings import driver as cu

# 坑1：编译选项要显式传数量
nvrtc.nvrtcCompileProgram(prog, 1, [b"--gpu-architecture=compute_86"])

# 坑2：取 PTX 要传 bytearray 当输出缓冲（传 bytes 或 int 都报错）
buf = bytearray(size)
nvrtc.nvrtcGetPTX(prog, buf)

# 坑3：launch 参数要 (值元组, ctypes 类型元组)，不是平铺参数
cu.cuLaunchKernel(fn, grid,1,1, block,1,1, 0, 0,
    ((a_ptr, x_ptr, y_ptr, N),
     (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)), 0)
```

外加一个顺序问题：**必须先让 torch 分配一块显存**（它会创建并绑定 CUDA 上下文），之后驱动 API 才能在同一上下文里发射。

三十行代码集齐，编译环境从"装不上"变成"本来就装好了"。

---

## 三、实验：同一道题，两种写法

题目：**GEMV（矩阵乘向量）**——它就是大模型解码（batch=1）的唯一主角。8B 模型每生成一个 token，就是把 5.2GB 的权重矩阵跟激活向量乘一遍。

**写法一（naive，教科书第一版）**：一个线程管一行。

```cuda
__global__ void gemv_naive(const float* A, const float* x, float* y, int N) {
    int r = blockIdx.x * blockDim.x + threadIdx.x;   // 一个线程一行
    if (r >= N) return;
    float sum = 0;
    for (int k = 0; k < N; ++k)
        sum += A[r * N + k] * x[k];                  // 病灶在这
    y[r] = sum;
}
```

两个病：warp 里 32 个线程同时读 **32 个不同行的同一列**——地址间隔 N×4 字节，访存无法合并；而且 N 行只有 N 个线程，8192 线程喂不饱 4608 核心。

**写法二（tuned）**：一个 warp 管一行，三个修复。

```cuda
__global__ void gemv_tuned(const float* A, const float* x, float* y, int N) {
    int wid = (blockIdx.x*blockDim.x + threadIdx.x) >> 5;   // 修复①：warp 分摊一行
    int lane = threadIdx.x & 31;
    for (int r = wid; r < N; r += nwarps) {                 // 修复③：网格跨步喂饱 SM
        const float* row = A + (size_t)r * N;
        float sum = 0;
        for (int k = lane * 4; k < N; k += 128) {
            float4 av = *(const float4*)(row + k);          // 修复②：float4 + 合并访存
            sum += av.x*x[k] + av.y*x[k+1] + av.z*x[k+2] + av.w*x[k+3];
        }
        for (int off = 16; off; off >>= 1)
            sum += __shfl_down_sync(0xffffffffu, sum, off); // warp 内归约
        if (lane == 0) y[r] = sum;
    }
}
```

同一张 3070 Laptop 8GB、同一个 8192×8192 矩阵（268MB，远大于 4MB 的 L2）、NVRTC 现场编译：

| 实现 | 耗时 | 带宽 | 等效 8B decode 吞吐 |
|---|---|---|---|
| **naive** | 1.4 ms | **192.0 GB/s** | **36.9 tok/s** |
| **tuned** | 0.6 ms | **432.3 GB/s** | **83.1 tok/s** |
| 纯读天花板（torch sum 实测） | — | 430 GB/s | （83.9 封顶） |

（等效 tok/s 按 8B Q4 ≈ 5.2 GB/token 换算；第 5 篇按 5.0 GB 算同一带宽得 87——差在体积假设，不是实测差异。）

**2.25 倍。** 正确性互验通过，而且 tuned 恰好打满上一篇量出的 430 GB/s 天花板——多一个字节都挤不出来了。

---

## 四、三个点连成一条线：37 → 67 → 83

把三组数字放在一起，上一篇的"预言"变成了实锤：

```
naive 手写      192 GB/s → 36.9 tok/s   ← 不会写算子的下限
现役引擎(345)   345 GB/s → 67 tok/s     ← llama.cpp 调好之后
tuned 手写      432 GB/s → 83.1 tok/s   ← 单看 GEMV 的天花板
物理上限(430)   ≈ 83.9 tok/s            ← 谁也过不去
```

![naive 与 tuned 两个 GEMV 内核的带宽与等效速度](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_nvrtc_gemv.png)

现役引擎的 345 GB/s、67 tok/s，**正好坐在 naive 和天花板之间偏上**——这不是巧合，它比我第一版 naive 聪明得多（本来就有合并访存和专家调度），但也确实没吃满（端到端还有调度、KV、采样在挤）。**"优化算子提吞吐"的全部空间，就是从 345 拱到 430，约 +25%。**

这个数字给所有"优化 kernel 让模型快 3 倍"的传说定了性：**kernel 层面的差距可以很大（naive 到 tuned 是 2.25 倍），但在成熟引擎里，你已经站在 80% 的位置，能抢的只有剩下的 20%。**

想再快？回到上一篇的另一个旋钮——**少搬**：量化（体积减半速度翻倍）、MoE（每 token 只读一小撮专家）。搬得更快有物理顶，搬得更少没有。

---

## 五、诚实边界

- 这是**理想化的 GEMV 单算子基准**，不是端到端。引擎里还有调度、KV 缓存、采样、CPU 同步——tuned 的 83.1 是"如果每一步都只剩这个算子"的上限
- 数据用的是全零矩阵——不影响带宽（GPU 不会因为数据内容少读内存），但正确性校验在这组数据上比较宽松；换成随机数据结果一致
- "naive"是我故意写糙的对照组，任何经过训练的工程师都不会这么写；它的价值是量出"设计错误"值多少钱

---

最后留一句给同路人：**这台机器连 CUDA Toolkit 都装不上，照样把算子写到天花板。** 装不上的不是能力，是安装器。pip 包里那个 30MB 的 `nvrtc64` DLL，才是 CUDA 真正的心脏之一——很多"必须先装全套工具链"的心智门槛，和现实没有关系。

系列回顾：《800 块的魔改显卡，29 秒跑通了一次大模型微调》《我故意把模型训坏了：loss 降到 0.00016，评测分数反而涨了》《8GB 显卡能跑多大模型？三个模型、同一道题，我把账量给你看》。

---
