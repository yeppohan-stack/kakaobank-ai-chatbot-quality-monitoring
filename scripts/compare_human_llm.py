"""
사람 채점(human_scores.csv) vs LLM 채점(scored_results.csv) 일치율 비교.
- 평균 절대 오차(MAE): 항목별 + 평균점수 기준
- 1점 이상 차이 나는 케이스 목록 (개별 항목 기준)
- 21번(착오송금) 문항 상세 비교
- 카테고리별 평균/표준편차 (전체 42건, 통계적 한계 섹션용)
"""
import csv

CRITERIA = ["정확성", "구체성", "친절함", "실행가능성"]

def load_csv(path, id_key="id"):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    return {r[id_key]: r for r in rows}

llm = load_csv("scored_results.csv")
human = load_csv("human_scores.csv")

ids = list(human.keys())
print(f"샘플 수: {len(ids)}")
print()

# 항목별 + 평균점수 절대오차
diffs = {c: [] for c in CRITERIA}
avg_diffs = []
rows_detail = []
for i in ids:
    l = llm[i]
    h = human[i]
    row = {"id": i, "category": l["category"], "question": l["question"]}
    for c in CRITERIA:
        d = float(h[c]) - float(l[c])
        diffs[c].append(d)
        row[f"{c}_llm"] = l[c]
        row[f"{c}_human"] = h[c]
        row[f"{c}_diff"] = d
    avg_d = float(h["평균점수"]) - float(l["평균점수"])
    avg_diffs.append(avg_d)
    row["평균_llm"] = l["평균점수"]
    row["평균_human"] = h["평균점수"]
    row["평균_diff"] = avg_d
    rows_detail.append(row)

print("=== 평균점수 기준 평균 절대 오차(MAE) ===")
mae_avg = sum(abs(d) for d in avg_diffs) / len(avg_diffs)
print(f"MAE = {mae_avg:.3f}")
print()

print("=== 항목별 평균 절대 오차(MAE) ===")
for c in CRITERIA:
    mae = sum(abs(d) for d in diffs[c]) / len(diffs[c])
    print(f"{c}: MAE = {mae:.3f}")
print()

print("=== 항목별(또는 평균점수) 1점 이상 차이 나는 케이스 ===")
for row in rows_detail:
    flags = []
    for c in CRITERIA:
        if abs(row[f"{c}_diff"]) >= 1:
            flags.append(f"{c}(LLM {row[f'{c}_llm']} → 사람 {row[f'{c}_human']}, 차이 {row[f'{c}_diff']:+.0f})")
    if abs(row["평균_diff"]) >= 1:
        flags.append(f"평균점수(LLM {row['평균_llm']} → 사람 {row['평균_human']}, 차이 {row['평균_diff']:+.2f})")
    if flags:
        print(f"- ID {row['id']} [{row['category']}] {row['question']}")
        for f in flags:
            print(f"    · {f}")
print()

print("=== 21번(착오송금) 상세 ===")
r21 = rows_detail[[r["id"] for r in rows_detail].index("21")] if "21" in [r["id"] for r in rows_detail] else None
if r21:
    for c in CRITERIA:
        print(f"{c}: LLM {r21[f'{c}_llm']} vs 사람 {r21[f'{c}_human']} (차이 {r21[f'{c}_diff']:+.0f})")
    print(f"평균점수: LLM {r21['평균_llm']} vs 사람 {r21['평균_human']} (차이 {r21['평균_diff']:+.2f})")
print()

# 카테고리별 평균/표준편차 (전체 42건, LLM 채점 기준)
print("=== 카테고리별 평균/표준편차 (전체 42건, LLM 채점) ===")
all_llm = list(csv.DictReader(open("scored_results.csv", encoding="utf-8-sig")))
from collections import defaultdict
bycat = defaultdict(list)
for r in all_llm:
    bycat[r["category"]].append(float(r["평균점수"]))

import statistics
for cat, vals in sorted(bycat.items(), key=lambda kv: sum(kv[1]) / len(kv[1])):
    mean = sum(vals) / len(vals)
    sd = statistics.stdev(vals) if len(vals) > 1 else 0.0
    print(f"{cat}: N={len(vals)}, 평균={mean:.2f}, 표준편차={sd:.2f}, 범위=[{min(vals):.2f}, {max(vals):.2f}]")
