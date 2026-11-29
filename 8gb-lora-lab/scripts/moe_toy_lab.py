# -*- coding: utf-8 -*-
"""迷你 MoE 训练实验场：塌缩、均衡税、三条训练路线、对称性。
玩具规模（4 域二分类、8 专家、CPU 分钟级），验证：
 E1 不加均衡损失是否塌缩；均衡税多少
 E2 dense / 从零联合 / 基座升级联合(upcycle) / 冻结专家只训路由 的对比
 E3 复制出的全同专家：可训路由 vs 冻结均匀路由，分化与否
产物: tmp/moe_lab/{results.json, fig1_collapse.png, fig2_routes.png, fig3_entropy.png, fig4_symmetry.png}
"""
import json
import math
import os
import time

import torch
import torch.nn as nn
import torch.nn.functional as F

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

torch.set_num_threads(8)
DEV = "cpu"
DIM, NDOM = 16, 4
NOISE, CEN = 0.6, 3.0
NTR, NTE = 8192, 2048
OUT = "tmp/moe_lab"
os.makedirs(OUT, exist_ok=True)

# ---------------- 数据：4 个域，每域一个随机的 2 层教师 ----------------
g = torch.Generator().manual_seed(7)
centers = torch.randn(NDOM, DIM, generator=g) * CEN
Tw1 = torch.randn(NDOM, 32, DIM, generator=g) / math.sqrt(DIM)
Tb1 = torch.randn(NDOM, 32, generator=g) * 0.1
Tw2 = torch.randn(NDOM, 32, generator=g) / math.sqrt(32)
Tb2 = torch.randn(NDOM, 1, generator=g) * 0.1


def make_data(n, seed):
    gg = torch.Generator().manual_seed(seed)
    d = torch.randint(0, NDOM, (n,), generator=gg)
    x = centers[d] + torch.randn(n, DIM, generator=gg) * NOISE
    h = torch.einsum("ndi,ni->nd", Tw1[d], x) + Tb1[d]
    logit = torch.einsum("nd,nd->n", Tw2[d], F.relu(h)) + Tb2[d, 0]
    y = (logit > 0).long()
    return x, y, d


Xtr, Ytr, Dtr = make_data(NTR, 11)
Xte, Yte, Dte = make_data(NTE, 12)


# ---------------- 模型 ----------------
class Dense(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(DIM, 64)
        self.fc2 = nn.Linear(64, 2)

    def forward(self, x, stats=None):
        return self.fc2(F.relu(self.fc1(x)))


class MoE(nn.Module):
    def __init__(self, E=8, H=32, topk=2):
        super().__init__()
        self.E, self.topk = E, topk
        self.router = nn.Linear(DIM, E, bias=False)
        self.experts = nn.ModuleList(
            [nn.Sequential(nn.Linear(DIM, H), nn.ReLU(), nn.Linear(H, 2)) for _ in range(E)]
        )

    def forward(self, x, stats=None):
        probs = F.softmax(self.router(x), -1)
        topv, topi = probs.topk(self.topk, dim=-1)
        w = topv / topv.sum(-1, keepdim=True)
        outs = torch.stack([ex(x) for ex in self.experts], dim=1)
        mix = torch.zeros_like(probs)
        mix.scatter_(1, topi, w)
        out = (outs * mix.unsqueeze(-1)).sum(1)
        if stats is not None:
            stats["probs"] = probs            # 不 detach：aux 损失要能反传
            stats["top"] = topi.detach()
        return out


class TwoStage(nn.Module):
    """MoEfication 风格：稠密隐藏层切 8 组，冻结，只训路由（top-2/8）。"""

    def __init__(self, dense, E=8):
        super().__init__()
        self.E = E
        G = 64 // E
        self.subs = []
        with torch.no_grad():
            for i in range(E):
                s = i * G
                self.subs.append(
                    (dense.fc1.weight[s : s + G].clone(), dense.fc1.bias[s : s + G].clone(),
                     dense.fc2.weight[:, s : s + G].clone(), dense.fc2.bias.clone())
                )
        self.router = nn.Linear(DIM, E, bias=False)

    def _sub_out(self, x):
        outs = []
        for W1, b1, W2, b2 in self.subs:
            outs.append(F.relu(x @ W1.T + b1) @ W2.T + b2)
        return torch.stack(outs, dim=1)

    def forward(self, x, stats=None):
        probs = F.softmax(self.router(x), -1)
        topv, topi = probs.topk(2, dim=-1)
        w = topv / topv.sum(-1, keepdim=True)
        mix = torch.zeros_like(probs)
        mix.scatter_(1, topi, w)
        out = (self._sub_out(x) * mix.unsqueeze(-1)).sum(1)
        if stats is not None:
            stats["probs"] = probs            # 不 detach：aux 损失要能反传
            stats["top"] = topi.detach()
        return out

    def oracle(self, x):
        return self._sub_out(x).mean(1)   # 8 组全用 = 原稠密输出


# ---------------- 工具 ----------------
def switch_aux(stats, E):
    P = stats["probs"].mean(0)
    f = torch.bincount(stats["top"][:, 0], minlength=E).float() / stats["top"].shape[0]
    return E * (f * P).sum()


def evaluate(model):
    is_moe = isinstance(model, (MoE, TwoStage))
    model.eval()
    with torch.no_grad():
        st = {} if is_moe else None
        out = model(Xte, stats=st) if is_moe else model(Xte)
        acc = (out.argmax(1) == Yte).float().mean().item()
    model.train()
    return acc, (st if st else None)


def shares_entropy(model):
    acc, st = evaluate(model)
    probs = st["probs"]
    share = torch.bincount(st["top"][:, 0], minlength=model.E).float()
    share = (share / share.sum()).tolist()
    ent = (-(probs * probs.clamp_min(1e-9).log()).sum(-1)).mean().item() / math.log(model.E)
    return acc, share, ent


def expert_dist(model):
    """专家两两 L2 距离的最大值（相对首个专家）。"""
    ws = [p.detach().flatten() for ex in model.experts for p in [ex[0].weight]]
    dmax = 0.0
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            d = (ws[i] - ws[j]).norm().item()
            dmax = max(dmax, d / (ws[i].norm().item() + 1e-9))
    return dmax


def train(model, steps, aux_coef=0.0, lr=1e-3, seed=0, params=None, tag=""):
    torch.manual_seed(seed)
    if params is None:
        params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.Adam(params, lr=lr)
    is_moe = isinstance(model, (MoE, TwoStage))
    hist = {"step": [], "loss": [], "acc": [], "aux": [], "ent": []}
    t0 = time.time()
    for s in range(1, steps + 1):
        opt.zero_grad()
        idx = torch.randint(0, NTR, (256,))
        st = {} if is_moe else None
        out = model(Xtr[idx], stats=st) if is_moe else model(Xtr[idx])
        loss = F.cross_entropy(out, Ytr[idx])
        aux = torch.tensor(0.0)
        if aux_coef > 0 and is_moe:
            aux = switch_aux(st, model.E) if isinstance(model, MoE) else torch.tensor(0.0)
            loss = loss + aux_coef * aux
        loss.backward()
        opt.step()
        if s % 50 == 0:
            acc, st2 = evaluate(model)
            ent = None
            if st2 and "probs" in st2:
                pr = st2["probs"]
                ent = (-(pr * pr.clamp_min(1e-9).log()).sum(-1)).mean().item() / math.log(model.E)
            hist["step"].append(s)
            hist["loss"].append(loss.item())
            hist["acc"].append(acc)
            hist["aux"].append(float(aux.detach()))
            hist["ent"].append(ent)
    dt = time.time() - t0
    print(f"  [{tag}] {steps} steps in {dt:.1f}s, final acc {hist['acc'][-1]:.3f}")
    return hist


# ================= E1: 塌缩 × 均衡税（top-1） =================
print("E1: 塌缩与均衡税（top-2, 8 专家, 3 seeds）")
e1 = {"none": [], "aux": []}
for seed in range(3):
    for mode, coef in [("none", 0.0), ("aux", 0.01)]:
        torch.manual_seed(seed)
        m = MoE(E=8, H=32, topk=2)
        h = train(m, 1000, aux_coef=coef, seed=seed, tag=f"top2-{mode}-s{seed}")
        acc, share, ent = shares_entropy(m)
        dead = sum(1 for s in share if s < 0.01)
        e1[mode].append({"seed": seed, "acc": acc, "share": share, "ent": ent,
                         "dead": dead, "hist": h})

# ================= E2: 四条路线 =================
print("E2: dense / scratch / upcycle / two-stage（top-2，等总步数 1200，3 seeds）")
e2 = {"dense": [], "scratch": [], "upcycle": [], "two_stage": [], "two_stage_oracle": []}
for seed in range(3):
    # dense 1200
    d = Dense()
    hd = train(d, 1200, seed=seed, tag=f"dense-s{seed}")
    acc_d, _ = evaluate(d)
    e2["dense"].append({"acc": acc_d, "hist": hd})

    # scratch MoE 1200（与 upcycle 同架构：8×完整 FFN，top-2）
    m = MoE(H=64)
    hs = train(m, 1200, seed=seed, tag=f"scratch-s{seed}")
    acc_s, share_s, ent_s = shares_entropy(m)
    e2["scratch"].append({"acc": acc_s, "share": share_s, "ent": ent_s, "hist": hs})

    # upcycle: dense 600 → 复制两半给专家 → 联合 600
    d0 = Dense()
    h0 = train(d0, 600, seed=seed, tag=f"upcycle-base-s{seed}")
    up = MoE(H=64)
    with torch.no_grad():
        for ex in up.experts:                  # 标准的 sparse upcycling：整份复制稠密 FFN
            ex[0].weight.copy_(d0.fc1.weight)
            ex[0].bias.copy_(d0.fc1.bias)
            ex[2].weight.copy_(d0.fc2.weight)
            ex[2].bias.copy_(d0.fc2.bias)
    hu = train(up, 600, seed=seed + 1000, tag=f"upcycle-joint-s{seed}")
    acc_u, share_u, ent_u = shares_entropy(up)
    e2["upcycle"].append({"acc": acc_u, "share": share_u, "ent": ent_u,
                          "hist": h0, "hist2": hu})

    # two-stage: dense 600 → 切 8 组冻结 → 只训路由 600
    ts = TwoStage(d0)
    ht = train(ts, 600, seed=seed + 2000, params=[ts.router.weight], tag=f"twostage-s{seed}")
    acc_t, share_t, ent_t = shares_entropy(ts)
    with torch.no_grad():
        acc_or = (ts.oracle(Xte).argmax(1) == Yte).float().mean().item()
    e2["two_stage"].append({"acc": acc_t, "share": share_t, "ent": ent_t,
                            "hist": ht, "base_hist": h0})
    e2["two_stage_oracle"].append(acc_or)

# ================= E3: 对称性 =================
print("E3: 全同专家 × 复制，可训路由 vs 冻结均匀路由")
e3 = {}
for mode in ["trainable", "frozen_uniform"]:
    torch.manual_seed(0)
    d0 = Dense()
    train(d0, 600, seed=0, tag=f"sym-base-{mode}")
    m = MoE(H=64)
    with torch.no_grad():
        for ex in m.experts:                       # 全部整份复制 → 完全同质
            ex[0].weight.copy_(d0.fc1.weight)
            ex[0].bias.copy_(d0.fc1.bias)
            ex[2].weight.copy_(d0.fc2.weight)
            ex[2].bias.copy_(d0.fc2.bias)
    if mode == "frozen_uniform":
        m.router.weight.requires_grad_(False)
        with torch.no_grad():
            m.router.weight.zero_()                # 零路由 → 均匀 → top-8 等价平均
        m.topk = 8
        params = [p for p in m.parameters() if p.requires_grad]
    else:
        torch.manual_seed(42)
        nn.init.normal_(m.router.weight, std=0.02)
        params = None

    divs, accs = [], []
    torch.manual_seed(0)
    opt = torch.optim.Adam(params if params else [p for p in m.parameters() if p.requires_grad], lr=1e-3)
    for s in range(1, 601):
        opt.zero_grad()
        idx = torch.randint(0, NTR, (256,))
        st = {}
        loss = F.cross_entropy(m(Xtr[idx], stats=st), Ytr[idx])
        loss.backward()
        opt.step()
        if s % 50 == 0:
            acc, _ = evaluate(m)
            divs.append(expert_dist(m))
            accs.append(acc)
    acc, share, ent = shares_entropy(m)
    e3[mode] = {"div": divs, "acc": accs, "share": share, "final_acc": acc, "ent": ent}
    print(f"  symmetry {mode}: final div {divs[-1]:.4f}, acc {acc:.3f}")

# ================= 汇总与出图 =================
def agg(lst, key, stat="acc"):
    return [x[key] for x in lst]


summary = {
    "E1": {m: {"acc_mean": sum(x["acc"] for x in e1[m]) / 3,
                    "dead_mean": sum(x["dead"] for x in e1[m]) / 3,
                    "ent_mean": sum(x["ent"] for x in e1[m]) / 3,
                    "accs": [x["acc"] for x in e1[m]],
                    "deads": [x["dead"] for x in e1[m]],
                    "share": [x["share"] for x in e1[m]]}
                for m in e1},
    "E2": {k: {"acc_mean": sum(x if isinstance(x, float) else x["acc"] for x in e2[k]) / 3,
               "accs": [x if isinstance(x, float) else x["acc"] for x in e2[k]],
               "share0": e2[k][0]["share"] if k not in ("dense", "two_stage_oracle") else None,
               "ent0": e2[k][0]["ent"] if k not in ("dense", "two_stage_oracle") else None}
           for k in ["dense", "scratch", "upcycle", "two_stage", "two_stage_oracle"]},
    "E3": {m: {"final_div": e3[m]["div"][-1], "final_acc": e3[m]["final_acc"],
               "share": e3[m]["share"]} for m in e3},
}
with open(f"{OUT}/results.json", "w", encoding="utf-8") as f:
    json.dump({"summary": summary,
               "curves": {"e1": {m: [x["hist"] for x in e1[m]] for m in e1},
                          "e2": {k: [(x["hist"] if isinstance(x, dict) else None) for x in e2[k]]
                                 for k in ["dense", "scratch", "upcycle", "two_stage"]},
                          "e2_up": [x["hist2"] for x in e2["upcycle"]],
                          "e3": {m: {"div": e3[m]["div"], "acc": e3[m]["acc"]} for m in e3}}},
              f, ensure_ascii=False, indent=1)


def style_ax(ax, title, xlabel="训练步数", ylabel=None):
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3)


# fig1: 塌缩直方图
fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
colors = ["#4c72b0", "#dd8452"]
for ax, mode, cn in zip(axes, ["none", "aux"], ["不加均衡损失", "加均衡损失 (aux=0.01)"]):
    share = torch.tensor(summary["E1"][mode]["share"]).mean(0)
    ax.bar(range(8), share.tolist(), color=colors[0] if mode == "none" else colors[1])
    ax.axhline(1 / 8, ls="--", c="gray", lw=1)
    ax.text(0.02, 0.95, f"死专家(<1%): {summary['E1'][mode]['dead_mean']:.1f} 个\n"
                        f"准确率: {summary['E1'][mode]['acc_mean']:.1%}",
            transform=ax.transAxes, va="top", fontsize=9)
    style_ax(ax, cn, "专家编号", "token 份额")
fig.tight_layout()
fig.savefig(f"{OUT}/fig1_collapse.png", dpi=150)
plt.close(fig)

# fig2: 四条路线 acc 曲线
fig, ax = plt.subplots(figsize=(7.5, 4))
labels = {"dense": "稠密基线", "scratch": "从零联合训练", "upcycle": "基座升级+联合(upcycle)",
          "two_stage": "冻结专家只训路由"}
for k, c in zip(["dense", "scratch", "upcycle", "two_stage"], ["gray", "#4c72b0", "#dd8452", "#55a868"]):
    h = e2[k][0]["hist"] if k in ("dense", "scratch") else e2[k][0].get("hist")
    if k == "upcycle":
        h1 = e2[k][0]["hist"]
        h2 = e2[k][0]["hist2"]
        xs = h1["step"] + [s + 600 for s in h2["step"]]
        ys = h1["acc"] + h2["acc"]
        ax.plot(xs, ys, label=labels[k], c=c, lw=2)
    elif k == "two_stage":
        h1 = e2[k][0]["base_hist"]
        h2 = e2[k][0]["hist"]
        xs = h1["step"] + [s + 600 for s in h2["step"]]
        ys = h1["acc"] + h2["acc"]
        ax.plot(xs, ys, label=labels[k], c=c, lw=2)
    else:
        ax.plot(h["step"], h["acc"], label=labels[k], c=c, lw=2)
ax.axvline(600, c="k", ls=":", lw=1)
ax.text(610, 0.52, "600 步：稠密基座就绪，分叉", fontsize=8)
ax.set_ylim(0.4, 1.0)
style_ax(ax, "四条训练路线的测试准确率（seed 0）", "训练步数", "测试准确率")
ax.legend(fontsize=8, loc="lower right")
fig.tight_layout()
fig.savefig(f"{OUT}/fig2_routes.png", dpi=150)
plt.close(fig)

# fig3: 路由熵（E1 aux vs none）
fig, ax = plt.subplots(figsize=(7, 3.8))
for mode, c, lb in [("none", "#c44e52", "不加均衡"), ("aux", "#4c72b0", "加均衡")]:
    hs = e1[mode]
    steps = hs[0]["hist"]["step"]
    ent = torch.tensor([h["hist"]["ent"] for h in hs]).mean(0)
    ax.plot(steps, ent.tolist(), c=c, lw=2, label=lb)
style_ax(ax, "路由熵：塌缩 = 熵掉向 0", "训练步数", "归一化路由熵 (1=均匀)")
ax.legend()
fig.tight_layout()
fig.savefig(f"{OUT}/fig3_entropy.png", dpi=150)
plt.close(fig)

# fig4: 对称性
fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
steps = list(range(50, 601, 50))
axes[0].plot(steps, e3["trainable"]["div"], c="#dd8452", lw=2, label="可训路由")
axes[0].plot(steps, e3["frozen_uniform"]["div"], c="#4c72b0", lw=2, label="冻结均匀路由")
style_ax(axes[0], "专家间权重的最大相对距离", "训练步数", "L2 距离")
axes[0].legend()
axes[1].bar(range(8), e3["trainable"]["share"], alpha=0.85, color="#dd8452", label="可训路由")
axes[1].bar(range(8), e3["frozen_uniform"]["share"], width=0.5, color="#4c72b0", label="冻结均匀")
style_ax(axes[1], "最终 token 份额", "专家编号", "份额")
axes[1].legend()
fig.tight_layout()
fig.savefig(f"{OUT}/fig4_symmetry.png", dpi=150)
plt.close(fig)

print("\n===== SUMMARY =====")
print(json.dumps(summary, ensure_ascii=False, indent=1))
print(f"plots -> {OUT}/")
