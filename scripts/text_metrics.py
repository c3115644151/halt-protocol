#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
text_metrics.py — 中文文本的可数指标计算器

用途：为 ai-blindspots 文档中 B6 / E1 / E2 / E4 / E5 五条提供硬数字。
它不是判定器，只输出数字。怎么解释由人决定。

用法：
    python3 text_metrics.py v1.txt
    python3 text_metrics.py v1.txt v2.txt      # 两版对比，自动标出变化方向

无第三方依赖，仅标准库。
"""
import sys
import re
from collections import Counter

# ---------- 词表 ----------

# 连接词 / 过渡词（E1、E4 相关）
CONNECTIVES = [
    "因此", "所以", "然而", "但是", "不过", "此外", "同时", "综上", "总之",
    "首先", "其次", "再次", "最后", "进而", "从而", "另外", "也就是说",
    "换句话说", "值得注意的是", "不难看出", "由此可见", "另一方面",
    "不仅", "而且", "更为重要的是", "在此基础上",
]

# 对冲 / 不确定性标记（F3 相关）
HEDGES = [
    "可能", "大概", "也许", "或许", "我不确定", "不确定", "依据不足",
    "推测", "估计", "看起来", "似乎", "未必", "有待", "尚不明确",
]

# 情绪形容词（E3 相关）
EMOTION_ADJ = [
    "令人惊讶", "令人震惊", "触目惊心", "值得深思", "发人深省",
    "不难想象", "可圈可点", "令人振奋", "令人担忧", "至关重要",
    "意义深远", "影响深远",
]

# 抽象名词后缀 / 抽象高频词（E5 相关）
ABSTRACT_MARKERS = [
    "性", "化", "度", "力", "感", "机制", "体系", "维度", "框架", "层面",
    "逻辑", "生态", "路径", "赋能", "协同", "闭环", "范式", "底层", "系统性",
    "结构化", "方法论", "价值链", "认知", "格局", "势能", "抓手",
]

SENT_END = "。！？!?"


def split_sentences(text: str):
    """按中文句末标点切句，保留非空句。"""
    parts = re.split(r"[。！？!?\n]+", text)
    return [p.strip() for p in parts if p.strip()]


def count_occurrences(text: str, words) -> int:
    """返回 words 中出现的总次数（重叠计数）。"""
    return sum(text.count(w) for w in words)


def present_words(text: str, words):
    """返回文本中实际出现的词表项。"""
    return [w for w in words if w in text]


def char_bigram_ttr(text: str) -> float:
    """
    字符二元组多样性（Type-Token Ratio）。
    中文无分词依赖时，用 2-gram 近似词汇多样性；降代表用词收窄、趋同。
    """
    clean = re.sub(r"[\s，。！？；：、,.!?;:\"'“”‘’（）()【】]", "", text)
    if len(clean) < 2:
        return 0.0
    grams = [clean[i:i + 2] for i in range(len(clean) - 1)]
    return len(set(grams)) / len(grams)


def abstract_density(text: str) -> float:
    """每千字的抽象标记出现次数。"""
    n = max(len(text), 1)
    return count_occurrences(text, ABSTRACT_MARKERS) / n * 1000


def connective_density(text: str) -> float:
    """每千字的连接词出现次数。升代表趋于模板化行文。"""
    n = max(len(text), 1)
    return count_occurrences(text, CONNECTIVES) / n * 1000


def period_density(text: str) -> float:
    """每千字的句号数。升代表句子更碎、更砸结论。"""
    n = max(len(text), 1)
    return text.count("。") / n * 1000


def assertion_runs(sentences):
    """
    连续断言句链条：句长 >= 10 且不含连接词、对冲词、情绪词 的句子。
    返回最长连续长度。
    """
    max_run = 0
    cur = 0
    for s in sentences:
        has_marker = any(w in s for w in CONNECTIVES) or any(w in s for w in HEDGES)
        is_assertion = len(s) >= 10 and not has_marker
        if is_assertion:
            cur += 1
            max_run = max(max_run, cur)
        else:
            cur = 0
    return max_run


def metrics(text: str) -> dict:
    sents = split_sentences(text)
    lengths = [len(s) for s in sents]
    n = len(lengths)
    mean_len = sum(lengths) / n if n else 0.0
    if n > 1:
        var = sum((x - mean_len) ** 2 for x in lengths) / n
    else:
        var = 0.0

    filler_hits = present_words(text, CONNECTIVES)
    ending_cliches = [w for w in ["总之", "综上所述", "希望这能帮到你", "总的来说", "以上就是"] if w in text]

    return {
        "字符数": len(text),
        "句数": n,
        "平均句长": round(mean_len, 2),
        "句长方差": round(var, 2),
        "句长最短": min(lengths) if lengths else 0,
        "句长最长": max(lengths) if lengths else 0,
        "句号密度‰": round(period_density(text), 2),
        "连接词密度‰": round(connective_density(text), 2),
        "二元组多样性TTR": round(char_bigram_ttr(text), 4),
        "抽象标记密度‰": round(abstract_density(text), 2),
        "最长连续断言链": assertion_runs(sents),
        "对冲词数": count_occurrences(text, HEDGES),
        "情绪形容词数": count_occurrences(text, EMOTION_ADJ),
        "连接词清单": "、".join(filler_hits) if filler_hits else "无",
        "结尾升华句": "、".join(ending_cliches) if ending_cliches else "无",
    }


# 指标恶化方向：+1 表示上升为坏，-1 表示下降为坏
DIRECTION = {
    "句长方差": -1,
    "句号密度‰": +1,
    "连接词密度‰": +1,
    "二元组多样性TTR": -1,
    "抽象标记密度‰": +1,
    "最长连续断言链": +1,
    "对冲词数": -1,
}


def report_single(name: str, m: dict):
    print(f"\n=== {name} ===")
    width = max(len(k) for k in m)
    for k, v in m.items():
        print(f"{k.ljust(width)} : {v}")


def report_compare(name1, m1, name2, m2):
    print(f"\n=== 对比 {name1} → {name2} ===")
    print(f"{'指标'.ljust(16)}{'前'.rjust(12)}{'后'.rjust(12)}   变化")
    print("-" * 58)
    worsened = []
    improved = []
    for k, direction in DIRECTION.items():
        a, b = m1[k], m2[k]
        if not isinstance(a, (int, float)):
            continue
        diff = b - a
        if abs(diff) < 1e-9:
            flag = "持平"
        else:
            up = diff > 0
            bad = (up and direction > 0) or ((not up) and direction < 0)
            flag = "▲ 恶化" if bad else "▼ 改善"
            (worsened if bad else improved).append(k)
        print(f"{k.ljust(16)}{str(a).rjust(12)}{str(b).rjust(12)}   {flag}")

    print("-" * 58)
    if worsened:
        print(f"恶化指标（{len(worsened)}）：{'、'.join(worsened)}")
    if improved:
        print(f"改善指标（{len(improved)}）：{'、'.join(improved)}")
    print("\n判定提示：B6 的触发条件是「句长方差下降、二元组多样性下降、")
    print("连接词密度上升」中有两项成立。看上面哪几行标了 ▲ 恶化。")
    print("注意：数字只描述变化，不判断好坏。变平不等于变差，需要人来看。")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not args:
        print(__doc__)
        sys.exit(1)

    texts = []
    for path in args:
        try:
            with open(path, encoding="utf-8") as f:
                texts.append((path, f.read()))
        except OSError as e:
            print(f"读取失败 {path}: {e}", file=sys.stderr)
            sys.exit(2)

    results = [(name, metrics(t)) for name, t in texts]

    if len(results) == 1:
        report_single(*results[0])
    elif len(results) == 2:
        (n1, m1), (n2, m2) = results
        report_single(n1, m1)
        report_single(n2, m2)
        report_compare(n1, m1, n2, m2)
    else:
        for name, m in results:
            report_single(name, m)
        base = results[0]
        for name, m in results[1:]:
            report_compare(base[0], base[1], name, m)


if __name__ == "__main__":
    main()