# -*- coding: utf-8 -*-
"""
构建「20 张图片认猫」多模态微调数据集（Oxford-IIIT Pet）。

我家猫 = 英短（British Shorthair），干扰品种 = 孟加拉豹猫 + 俄罗斯蓝猫。

生成：
  data/cat_breed_20_sft.json   —— 训练集（alpaca + images 列，恰好 20 张唯一图）
  data/cat_breed_eval.json     —— 评测集（官方 test.txt 留出 30 张，60 多分类 + 5 特征题）

用法：先解压数据到 data/pets/{images,annotations}，再运行本脚本。
"""
import json
import pathlib
import random

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PETS = DATA / "pets"
IMAGES_DIR = PETS / "images"
ANN_DIR = PETS / "annotations"

# 我家猫 + 两个干扰品种（英文文件名前缀 -> 中文标签）
BREEDS = {
    "British_Shorthair": "英短",
    "Bengal": "孟加拉豹猫",
    "Russian_Blue": "俄罗斯蓝猫",
}
# 训练配额（合计恰好 20 张唯一图）/ 评测配额（30 张留出图）
TRAIN_QUOTA = {"British_Shorthair": 8, "Bengal": 6, "Russian_Blue": 6}
EVAL_QUOTA = {"British_Shorthair": 10, "Bengal": 10, "Russian_Blue": 10}

# 训练问法（3 个/图）—— 评测问法必须与这些逐字不同
TRAIN_QUESTIONS = [
    "<image>这是什么猫的品种？只回答品种名。",
    "<image>图里这只猫是什么品种？只回答品种名。",
    "<image>请识别图片中猫的品种，只输出品种名。",
]
# 英短特征题（训练侧，只挂在 8 张英短训练图上，不计入 20 张口径）
FEATURE_TRAIN_Q = "<image>这只猫有什么外形特征？"
FEATURE_TRAIN_A = "圆脸、短毛、体型敦实，常见蓝灰色被毛。"

# 评测问法（与训练逐字不同，断言保证）
EVAL_QUESTIONS = [
    "这是什么品种的猫？",
    "这只猫咪属于哪个品种？只说名字。",
]
# 特征评测题（5 道，挂在留出英短图上）
EVAL_FEATURE_Q = "描述一下这只猫的外观特点。"
EVAL_FEATURE_KEYS = ["圆脸", "短毛", "敦实", "壮实", "蓝灰", "英短", "英国短毛"]

# 判分键表：三品种互斥（首个匹配判预测）
SCORE_KEYS = {
    "英短": ["英短", "英国短毛", "British Shorthair", "British"],
    "孟加拉豹猫": ["孟加拉", "豹猫", "Bengal"],
    "俄罗斯蓝猫": ["俄罗斯蓝", "俄蓝", "Russian Blue", "Russian"],
}


def parse_split(path: pathlib.Path) -> list[tuple[str, int, int]]:
    """解析 trainval.txt/test.txt：返回 (文件名stem, class_id, species)。"""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, cls, species, _breed = line.split()
        rows.append((name, int(cls), int(species)))
    return rows


def pick(pool: list[tuple[str, int, int]], breed: str, n: int,
         rng: random.Random) -> list[str]:
    """从官方切分池里按品种抽 n 张图（文件名 stem）。"""
    cands = sorted(name for name, _cls, species in pool
                   if species == 1 and name.startswith(breed + "_"))
    assert len(cands) >= n, f"{breed} 池只有 {len(cands)} 张，需要 {n}"
    return rng.sample(cands, n)


def main() -> None:
    assert IMAGES_DIR.is_dir(), f"缺少图片目录 {IMAGES_DIR}，先解压 images.tar.gz"
    trainval = parse_split(ANN_DIR / "trainval.txt")
    test = parse_split(ANN_DIR / "test.txt")
    rng = random.Random(42)

    # ---- 抽样 ----
    train_imgs, eval_imgs = {}, {}
    for breed in BREEDS:
        train_imgs[breed] = pick(trainval, breed, TRAIN_QUOTA[breed], rng)
        eval_imgs[breed] = pick(test, breed, EVAL_QUOTA[breed], rng)

    train_flat = [f"{b}/{n}" for b, ns in train_imgs.items() for n in ns]
    eval_flat = [f"{b}/{n}" for b, ns in eval_imgs.items() for n in ns]
    assert len(train_flat) == 20 == len(set(train_flat)), "训练图必须恰好 20 张唯一图"
    assert len(eval_flat) == 30 == len(set(eval_flat)), "评测图必须 30 张唯一图"
    assert not set(train_flat) & set(eval_flat), "训练/评测图泄漏！"
    # 官方 trainval/test 切分本身不相交（再断言一次 stem 级别）
    tv_stems = {name for name, _c, _s in trainval}
    te_stems = {name for name, _c, _s in test}
    assert not tv_stems & te_stems, "官方切分 trainval/test 有重叠？"

    for breed, names in {**train_imgs, **eval_imgs}.items():
        for n in names:
            p = IMAGES_DIR / f"{n}.jpg"
            assert p.is_file(), f"图片不存在: {p}"

    # ---- 训练集：20 图 × 3 问法 + 8 条英短特征题 = 68 行 ----
    rows = []
    for breed, names in train_imgs.items():
        label = BREEDS[breed]
        for n in names:
            rel = f"pets/images/{n}.jpg"
            for q in TRAIN_QUESTIONS:
                rows.append({"instruction": q, "input": "", "output": label,
                             "images": rel})
    for n in train_imgs["British_Shorthair"]:
        rows.append({"instruction": FEATURE_TRAIN_Q, "input": "",
                     "output": FEATURE_TRAIN_A,
                     "images": f"pets/images/{n}.jpg"})
    rng.shuffle(rows)

    train_qs = {r["instruction"] for r in rows}
    for q in EVAL_QUESTIONS + [EVAL_FEATURE_Q]:
        assert q not in train_qs, f"评测问法与训练逐字重复: {q}"

    # ---- 评测集：30 图 × 2 问法 + 5 特征题 = 65 项 ----
    evals = []
    for breed, names in eval_imgs.items():
        label = BREEDS[breed]
        for n in names:
            for q in EVAL_QUESTIONS:
                evals.append({
                    "image": f"pets/images/{n}.jpg",
                    "question": q,
                    "expect_breed": label,
                    "accept_keys": SCORE_KEYS[label],
                    "kind": "multiclass",
                })
    for n in eval_imgs["British_Shorthair"][:5]:
        evals.append({
            "image": f"pets/images/{n}.jpg",
            "question": EVAL_FEATURE_Q,
            "expect_breed": "英短",
            "accept_keys": EVAL_FEATURE_KEYS,
            "kind": "feature",
        })

    (DATA / "cat_breed_20_sft.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "cat_breed_eval.json").write_text(
        json.dumps(evals, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"训练集: {len(rows)} 行 / {len(train_flat)} 张唯一图 "
          f"(英短{TRAIN_QUOTA['British_Shorthair']} 孟加拉{TRAIN_QUOTA['Bengal']} "
          f"俄蓝{TRAIN_QUOTA['Russian_Blue']}) + {TRAIN_QUOTA['British_Shorthair']} 特征行")
    n_multi = sum(1 for e in evals if e["kind"] == "multiclass")
    print(f"评测集: {len(evals)} 项 = {n_multi} 多分类 + {len(evals) - n_multi} 特征 "
          f"({len(eval_flat)} 张留出图)")
    print("断言全过：20 张唯一训练图、30 张留出图、零泄漏、问法不重复")


if __name__ == "__main__":
    main()
