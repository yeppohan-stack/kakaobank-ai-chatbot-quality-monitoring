"""
scored_results.csv를 읽어 2개의 차트를 charts/ 폴더에 저장한다.
1) 카테고리별 평균 점수 막대그래프
2) 오류 유형별 발생 비율 막대그래프
"""

import csv
from collections import Counter, defaultdict

import matplotlib.pyplot as plt

plt.rcParams["font.family"] = "Malgun Gothic"  # 한글 깨짐 방지 (Windows 기본 폰트)
plt.rcParams["axes.unicode_minus"] = False

SCORED_CSV = "scored_results.csv"


def load_rows():
    with open(SCORED_CSV, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def chart_category_scores(rows):
    sums = defaultdict(float)
    counts = defaultdict(int)
    for r in rows:
        sums[r["category"]] += float(r["평균점수"])
        counts[r["category"]] += 1

    categories = sorted(sums.keys())
    avgs = [sums[c] / counts[c] for c in categories]

    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.bar(categories, avgs, color="#4E79A7")
    ax.set_ylim(0, 5)
    ax.set_ylabel("평균 점수 (5점 만점)")
    ax.set_title("카테고리별 답변 평균 점수")
    ax.axhline(3, color="red", linestyle="--", linewidth=1, label="개선 필요 기준선(3점)")
    ax.legend()
    for bar, val in zip(bars, avgs):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.05, f"{val:.2f}", ha="center")
    plt.xticks(rotation=20)
    plt.tight_layout()
    plt.savefig("charts/category_scores.png", dpi=150)
    plt.close()
    print("저장: charts/category_scores.png")


def chart_error_tags(rows):
    tag_counter = Counter()
    for r in rows:
        tags = r["오류태그"].split() if r["오류태그"] else []
        tag_counter.update(tags)

    if not tag_counter:
        print("오류 태그가 없어 오류 유형 차트를 생략합니다 (모든 답변이 3점 이상).")
        return

    tags, counts = zip(*tag_counter.most_common())

    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.barh(tags, counts, color="#E15759")
    ax.set_xlabel("발생 건수")
    ax.set_title("오류 유형별 발생 빈도")
    ax.invert_yaxis()
    for bar, val in zip(bars, counts):
        ax.text(val + 0.05, bar.get_y() + bar.get_height() / 2, str(val), va="center")
    plt.tight_layout()
    plt.savefig("charts/error_tags.png", dpi=150)
    plt.close()
    print("저장: charts/error_tags.png")


def main():
    rows = load_rows()
    chart_category_scores(rows)
    chart_error_tags(rows)


if __name__ == "__main__":
    main()
