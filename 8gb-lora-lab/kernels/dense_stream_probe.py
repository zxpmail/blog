# -*- coding: utf-8 -*-
"""Dense offload transfer probe: 5.2GB per "token" over each storage tier.

Validates the article-3 arithmetic 5.2GB / bandwidth ~= tok/s with real
transfers:
  1) host -> GPU (pageable, pinned)  [内存 -> 显存]
  2) SSD -> host (FILE_FLAG_NO_BUFFERING, sequential 4MB reads)  [SSD -> 内存]

This is a *transport* probe: it contains no compute, no KV, no sampling.
So the numbers are an upper bound for a dense model whose every token must
re-read all 5.2GB from that tier.
"""
import ctypes
import ctypes.wintypes as wintypes
import os
import sys
import time

import torch

SIZE = 5_200_000_000  # 5.2 GB decimal, the Qwen3-8B weight footprint used in article 3
CHUNK = 4 * 1024 * 1024
# FILE_FLAG_NO_BUFFERING needs 4MB-multiple reads; pad the probe file to match.
PROBE_BYTES = ((SIZE + CHUNK - 1) // CHUNK) * CHUNK
TMP_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "tmp", "ssd_probe.bin")

GENERIC_READ = 0x80000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
FILE_SHARE_DELETE = 0x00000004
OPEN_EXISTING = 3
FILE_FLAG_NO_BUFFERING = 0x20000000
FILE_FLAG_SEQUENTIAL_SCAN = 0x08000000
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
PAGE_READWRITE = 0x04

k32 = ctypes.windll.kernel32
k32.VirtualAlloc.restype = ctypes.c_void_p
k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
k32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
k32.CreateFileW.restype = wintypes.HANDLE
k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                            ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                            wintypes.HANDLE]
k32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                         ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
k32.CloseHandle.argtypes = [wintypes.HANDLE]
k32.SetFilePointerEx.restype = wintypes.BOOL
k32.SetFilePointerEx.argtypes = [wintypes.HANDLE, ctypes.c_longlong,
                                 ctypes.POINTER(ctypes.c_longlong), wintypes.DWORD]
FILE_BEGIN = 0


def h2d_probe():
    print("== host -> GPU (5.2GB per copy) ==")
    gpu = torch.empty(SIZE, dtype=torch.uint8, device="cuda")
    results = {}
    for label, pin in (("pageable", False), ("pinned", True)):
        host = torch.empty(SIZE, dtype=torch.uint8, pin_memory=pin)
        for _ in range(2):  # warm page-in / context
            gpu.copy_(host, non_blocking=pin)
        torch.cuda.synchronize()
        times = []
        for _ in range(3):
            s, e = torch.cuda.Event(True), torch.cuda.Event(True)
            s.record()
            gpu.copy_(host, non_blocking=pin)
            e.record()
            torch.cuda.synchronize()
            times.append(s.elapsed_time(e) / 1e3)  # seconds
        best = min(times)
        bw = SIZE / best / 1e9
        results[label] = (best, bw)
        print(f"{label:9s}: best {best*1e3:8.1f} ms  {bw:5.1f} GB/s  "
              f"-> {1/best:5.2f} tok/s if every token copies 5.2GB")
        del host
    del gpu
    torch.cuda.empty_cache()
    return results


def make_file():
    print(f"== creating {PROBE_BYTES/1e9:.1f}GB probe file on E: ==")
    t0 = time.time()
    zero = b"\0" * CHUNK
    with open(TMP_FILE, "wb") as f:
        left = PROBE_BYTES
        while left > 0:
            f.write(zero)
            left -= CHUNK
        f.flush()
        os.fsync(f.fileno())
    print(f"write: {time.time()-t0:5.1f} s ({PROBE_BYTES/1e6/(time.time()-t0):.0f} MB/s)")


def ssd_probe():
    h = INVALID_HANDLE_VALUE
    for attempt in range(30):  # Defender/indexer may briefly hold a fresh file
        h = k32.CreateFileW(TMP_FILE, GENERIC_READ,
                            FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                            None, OPEN_EXISTING,
                            FILE_FLAG_NO_BUFFERING | FILE_FLAG_SEQUENTIAL_SCAN, None)
        if h != INVALID_HANDLE_VALUE:
            break
        err = k32.GetLastError()
        if err != 32:  # not a sharing violation -> don't retry
            break
        time.sleep(1)
    if h == INVALID_HANDLE_VALUE:
        print("NO_BUFFERING open failed, err", k32.GetLastError())
        return None
    buf_size = CHUNK
    buf = k32.VirtualAlloc(None, buf_size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
    read = wintypes.DWORD(0)
    times = []
    for run in range(3):
        # 每轮先倒回文件头，否则第 2/3 轮读到的都是 EOF
        if not k32.SetFilePointerEx(h, 0, None, FILE_BEGIN):
            print("SetFilePointerEx failed, err", k32.GetLastError())
            k32.CloseHandle(h)
            return None
        t0 = time.perf_counter()
        total = 0
        while total < PROBE_BYTES:
            n = min(buf_size, PROBE_BYTES - total)
            ok = k32.ReadFile(h, buf, n, ctypes.byref(read), None)
            if not ok:
                print("ReadFile failed, err", k32.GetLastError())
                k32.CloseHandle(h)
                return None
            total += read.value
        times.append(time.perf_counter() - t0)
    k32.CloseHandle(h)
    k32.VirtualFree(buf, 0, 0x8000)  # MEM_RELEASE
    best = min(times)
    bw = PROBE_BYTES / best / 1e9
    print(f"ssd(NO_BUFFERING): best {best:6.2f} s  {bw:5.1f} GB/s  "
          f"-> {bw*1e9/SIZE:5.2f} tok/s if every token reads 5.2GB")
    print(f"runs: {', '.join(f'{t:.2f}s' for t in times)}")
    return bw


if __name__ == "__main__":
    print(f"torch {torch.__version__}, cuda={torch.cuda.is_available()}")
    h2d = h2d_probe()
    try:
        make_file()
        ssd = ssd_probe()
    finally:
        if os.path.exists(TMP_FILE):
            try:
                os.remove(TMP_FILE)
                print("probe file removed")
            except OSError as exc:
                print("could not remove probe file:", exc)
    print("== summary ==")
    for k, (t, bw) in h2d.items():
        print(f"memory->vram {k:9s}: {bw:5.1f} GB/s  {1/t:5.2f} tok/s")
    if ssd:
        print(f"ssd->memory         : {ssd:5.1f} GB/s  {ssd*1e9/SIZE:5.2f} tok/s")
