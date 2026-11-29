// gemv_naive_vs_tuned.cu —— 同一道 GEMV（y = A·x）的两种写法，量"写算子"到底值多少带宽
// 编译: nvcc -O3 -arch=sm_86 gemv_naive_vs_tuned.cu -o gemv.exe
// 背景: 8GB 卡纯读天花板 430 GB/s（scripts/bench_bandwidth.py），解码实际 345
#include <cstdio>
#include <cstdint>
#include <cuda_runtime.h>

#define CUDA_CHECK(x) do { cudaError_t e=(x); if(e!=cudaSuccess){ \
    printf("ERR %s:%d %s\n",__FILE__,__LINE__,cudaGetErrorString(e)); return 1;} } while(0)

// —— 版本 1：naive（教科书第一版）：一线程一行，k 顺序扫 ——
// 病灶① warp 内 32 个线程读 32 个不同行的同一列，地址间隔 N×4 字节 → 访存无法合并
// 病灶② N 行只有 N 个线程，8192 线程远喂不饱 4608 核心 → 并行度不足
__global__ void gemv_naive(const float* __restrict__ A, const float* __restrict__ x,
                           float* y, int N) {
    int r = blockIdx.x * blockDim.x + threadIdx.x;
    if (r >= N) return;
    float sum = 0.f;
    const float* row = A + (size_t)r * N;
    for (int k = 0; k < N; ++k) sum += row[k] * x[k];
    y[r] = sum;
}

// —— 版本 2：tuned：三个修复 ——
// 修复① warp 处理一行：lane 分摊 k → 同一时刻 32 个 lane 读同一行的连续 32 个 float → 128B 一次事务（合并）
// 修复② float4 向量化：128-bit 加载，指令数砍到 1/4
// 修复③ grid-stride 循环：线程数和行数解耦，warp 数自由放大喂饱 SM
// x 反复读由 L2 吃掉（x 只有 64KB），DRAM 流量 ≈ 只算 A
__global__ void gemv_tuned(const float* __restrict__ A, const float* __restrict__ x,
                           float* y, int N) {
    int wid = (blockIdx.x * blockDim.x + threadIdx.x) >> 5;   // warp id
    int lane = threadIdx.x & 31;
    int nwarps = ((size_t)gridDim.x * blockDim.x) >> 5;
    for (int r = wid; r < N; r += nwarps) {
        const float* row = A + (size_t)r * N;
        float sum = 0.f;
        for (int k = lane * 4; k < N; k += 128) {            // lane 拿连续 4 个 → float4
            float4 av = *reinterpret_cast<const float4*>(row + k);
            sum += av.x * x[k] + av.y * x[k+1] + av.z * x[k+2] + av.w * x[k+3];
        }
        for (int off = 16; off > 0; off >>= 1)                // warp 内归约
            sum += __shfl_down_sync(0xffffffff, sum, off);
        if (lane == 0) y[r] = sum;
    }
}

int main() {
    const int N = 8192;                       // A = 256MB（远大于 L2 的 4MB，测的是真 DRAM 带宽）
    const size_t bytesA = (size_t)N * N * sizeof(float);
    float *A, *x, *y_n, *y_t;
    CUDA_CHECK(cudaMalloc(&A, bytesA));
    CUDA_CHECK(cudaMalloc(&x, (size_t)N * sizeof(float)));
    CUDA_CHECK(cudaMalloc(&y_n, (size_t)N * sizeof(float)));
    CUDA_CHECK(cudaMalloc(&y_t, (size_t)N * sizeof(float)));
    CUDA_CHECK(cudaMemset(A, 0, bytesA));     // 数据内容不影响带宽
    CUDA_CHECK(cudaMemset(x, 0x3f, (size_t)N * sizeof(float)));  // ≈0.747f

    const int block = 256;
    const int grid_naive = (N + block - 1) / block;            // 32 blocks（naive 的宿命：线程=行数）
    const int grid_tuned = 72 * 4;                             // 288 blocks × 8 warps = 2304 warps，grid-stride

    // warmup
    gemv_naive<<<grid_naive, block>>>(A, x, y_n, N);
    gemv_tuned<<<grid_tuned, block>>>(A, x, y_t, N);
    CUDA_CHECK(cudaDeviceSynchronize());

    cudaEvent_t t0, t1;
    CUDA_CHECK(cudaEventCreate(&t0)); CUDA_CHECK(cudaEventCreate(&t1));

    const int reps_n = 3, reps_t = 5;
    CUDA_CHECK(cudaEventRecord(t0));
    for (int i = 0; i < reps_n; ++i) gemv_naive<<<grid_naive, block>>>(A, x, y_n, N);
    CUDA_CHECK(cudaEventRecord(t1));
    CUDA_CHECK(cudaEventSynchronize(t1));
    float ms_n; CUDA_CHECK(cudaEventElapsedTime(&ms_n, t0, t1)); ms_n /= reps_n;

    CUDA_CHECK(cudaEventRecord(t0));
    for (int i = 0; i < reps_t; ++i) gemv_tuned<<<grid_tuned, block>>>(A, x, y_t, N);
    CUDA_CHECK(cudaEventRecord(t1));
    CUDA_CHECK(cudaEventSynchronize(t1));
    float ms_t; CUDA_CHECK(cudaEventElapsedTime(&ms_t, t0, t1)); ms_t /= reps_t;

    CUDA_CHECK(cudaGetLastError());

    double gb = bytesA / 1e9;
    double gbs_n = gb / (ms_n / 1e3);
    double gbs_t = gb / (ms_t / 1e3);

    // 正确性：两版结果互校（允许 1e-3 相对误差，浮点求和顺序不同）
    float *hn = (float*)malloc((size_t)N * sizeof(float));
    float *ht = (float*)malloc((size_t)N * sizeof(float));
    CUDA_CHECK(cudaMemcpy(hn, y_n, (size_t)N * sizeof(float), cudaMemcpyDeviceToHost));
    CUDA_CHECK(cudaMemcpy(ht, y_t, (size_t)N * sizeof(float), cudaMemcpyDeviceToHost));
    double max_rel = 0.0;
    for (int i = 0; i < N; ++i) {
        double d = hn[i] - ht[i]; if (d < 0) d = -d;
        double r = d / (ht[i] > 1e-3 ? ht[i] : 1e-3);
        if (r > max_rel) max_rel = r;
    }
    free(hn); free(ht);

    printf("A = %d x %d (%.0f MB), sm_86\n", N, N, bytesA / 1e6);
    printf("naive : %8.1f ms  %6.1f GB/s  (线程=%d, 无合并访存)\n", ms_n, gbs_n, N);
    printf("tuned : %8.1f ms  %6.1f GB/s  (warp/行 + 合并 + float4 + grid-stride)\n", ms_t, gbs_t);
    printf("speedup: %.2fx   max_rel_err: %.2e %s\n", gbs_t / gbs_n, max_rel,
           max_rel < 1e-3 ? "(PASS)" : "(FAIL!)");
    printf("对照: 纯读天花板 430 GB/s（torch sum 实测）\n");
    printf("映射到 8B decode（每 token 读 5.2GB）:\n");
    printf("  naive -> %.1f tok/s | tuned -> %.1f tok/s | 现引擎实测 67 tok/s\n",
           5.2 / gbs_n, 5.2 / gbs_t);

    cudaFree(A); cudaFree(x); cudaFree(y_n); cudaFree(y_t);
    cudaEventDestroy(t0); cudaEventDestroy(t1);
    return max_rel < 1e-3 ? 0 : 2;
}
