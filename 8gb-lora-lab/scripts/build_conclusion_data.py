# -*- coding: utf-8 -*-
"""4.2 实验：在 264 条基础上追加 20 条"结论前置 + 引用 + 一句比对"样本（v5，共 284 条）。
只改数据格式，不改超参。防泄露：与训练集/EVAL/冻结探针全部过归一化 + 3-gram 门。
输出：data/company_policy_concl_sft.json
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MANUAL = "《员工手册》"

# (instruction, 标题, 条号, 条文要点, 前置结论, 一句比对/推理)
CONCLUSION_SAMPLES = [
    ("周六上班吗？", "工作时间", 1, "每周双休", "不需要", "周六周日属休息日，正常休息"),
    ("弹性上班能10点半到吗？", "弹性打卡", 2, "弹性打卡区间为9:00至10:00", "不能", "10:30超出弹性区间"),
    ("这个月迟到5次会被处罚吗？", "迟到早退", 3, "每月迟到不超过3次且每次不超30分钟不予处罚",
     "会被处罚", "5次已超出次数限制，超出部分按事假处理"),
    ("旷工2天会被开除吗？", "旷工处理", 4, "连续旷工3天才可依法解除劳动合同",
     "不会", "2天未达解除标准，但按旷工1天扣发3倍日薪"),
    ("请病假会按事假扣工资吗？", "病假", 7, "病假工资按基本工资的80%发放",
     "不会", "病假按80%发放，不同于无薪事假"),
    ("事假可以当天请吗？", "事假", 8, "须提前1个工作日申请，紧急情况事后1个工作日内补办",
     "一般不可以", "除非紧急情况，否则须提前1个工作日"),
    ("国庆加班一天拿几倍工资？", "加班费", 13, "法定节假日加班为工资的3倍",
     "3倍", "国庆属法定节假日，按3倍计算"),
    ("加班换调休能攒到年底吗？", "调休", 14, "调休额度按季度结算，当季度末清零",
     "不能", "不跨季度累计，攒不到年底"),
    ("每月10号能拿到工资吗？", "发薪日", 16, "每月15日发放上月工资",
     "不能", "10号早于15日"),
    ("10月入职还有年终奖吗？", "年终奖", 17, "入职不满1年的按实际在职月份折算",
     "有", "按在职月份折算发放"),
    ("请年假当天有餐补吗？", "餐补", 18, "每个工作日提供25元餐补",
     "没有", "请年假当天不属于出勤工作日"),
    ("社保按最低基数交吗？", "五险一金", 19, "社保按当地规定的最高缴费基数缴纳",
     "不是", "按最高基数而非最低基数"),
    ("体检要自己花钱吗？", "体检", 20, "每年为在职满6个月的员工提供一次免费健康体检",
     "不需要", "满6个月后免费"),
    ("住酒店超标的部分能报吗？", "差旅标准", 21, "一线城市每晚不超过500元，其他城市不超过350元",
     "不能", "超出标准部分需自理"),
    ("出差能坐一等座吗？", "差旅标准", 21, "出差可乘坐高铁二等座或飞机经济舱",
     "不能", "一等座超出标准"),
    ("报销正好10000元谁审批？", "报销审批", 23, "2000元至10000元由部门总监审批，超过10000元由财务总监审批",
     "由部门总监审批", "10000元整属2000至10000元区间"),
    ("发票抬头少一个字行吗？", "发票要求", 24, "发票抬头必须为公司全称「星途科技有限公司」",
     "不行", "少字就不是公司全称，不予报销"),
    ("把代码传到GitHub私有仓库行吗？", "保密义务", 25, "不得泄露公司源代码",
     "不行", "私有仓库同样属于对外传输"),
    ("工作文件存自己电脑桌面行吗？", "数据分级", 27, "机密资料必须加密存储于公司服务器",
     "不行", "个人电脑桌面不符合存储要求"),
    ("试用期结束要考核吗？", "试用期", 31, "试用期考核不合格的可延长一次（最长1个月）或依法解除劳动合同",
     "需要考核", "考核不合格会影响转正"),
]


def norm(s: str) -> str:
    return re.sub(r"[\s，。？、,.?！：:；;「」（）()]", "", s).lower()


def grams(s: str, n: int = 3):
    s = norm(s)
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def max_jaccard(q: str, pool: list) -> tuple[float, str]:
    gq = grams(q)
    best = (0.0, "")
    for other in pool:
        go = grams(other)
        if not gq or not go:
            continue
        j = len(gq & go) / len(gq | go)
        if j > best[0]:
            best = (j, other)
    return best


def main():
    rows = json.loads((DATA / "company_policy_sft.json").read_text(encoding="utf-8"))
    eval_rows = json.loads((DATA / "eval_questions.json").read_text(encoding="utf-8"))

    sys.path.insert(0, str(ROOT / "scripts"))
    from probes import PROBES  # noqa: E402

    pool = [r["instruction"] for r in rows]
    pool_eval = [e["question"] for e in eval_rows]
    pool_probe = [p[1] for p in PROBES]

    assert len(CONCLUSION_SAMPLES) == 20
    new_rows = []
    for instr, title, no, body, conclusion, comparison in CONCLUSION_SAMPLES:
        answer = f"{conclusion}。依据{MANUAL}「{title}」（第{no}条），{body}；{comparison}。"
        new_rows.append({"instruction": instr, "input": "", "output": answer})

    # 门：与训练集 / EVAL / 冻结探针
    for r in new_rows:
        for name, p in [("训练集", pool), ("评测集", pool_eval), ("冻结探针", pool_probe)]:
            j, hit = max_jaccard(r["instruction"], p)
            assert j <= 0.7, f"与{name}近重复 {j:.2f}: {r['instruction']} ~ {hit}"

    merged = rows + new_rows
    (DATA / "company_policy_concl_sft.json").write_text(
        json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"v5 数据集: {len(merged)} 条 = 264 + {len(new_rows)} 条结论前置样本")
    print("样例:", new_rows[0]["instruction"], "->", new_rows[0]["output"])


if __name__ == "__main__":
    main()
