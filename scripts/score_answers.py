"""
answers.csv의 각 답변을 Gemini(심사자 역할)로 rubric.md 기준에 따라 채점한다.
결과는 scored_results.csv로 저장한다.
실행 전 환경변수 GEMINI_API_KEY를 설정해야 한다.
"""

import csv
import json
import os
import time
import requests

MODEL = "gemini-flash-lite-latest"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

ANSWERS_CSV = "answers.csv"
SCORED_CSV = "scored_results.csv"

JUDGE_PROMPT = """당신은 은행 AI 챗봇의 답변 품질을 심사하는 깐깐한 QA 리뷰어입니다.
실제 서비스 배포 전 최종 검수라고 생각하고 엄격하게 채점하세요. 무난하다는 이유로 습관적으로 5점을 주지 말고,
사소한 흠이라도 있으면 4점 이하로, 개선이 필요하면 3점 이하로 명확히 구분하세요. 1~5점을 골고루 사용하세요.

**중요한 전제**: 이 챗봇 답변은 카카오뱅크의 실제 내부 정책 문서나 RAG(검색증강생성) 시스템 없이,
LLM이 일반 지식만으로 생성한 것입니다. 즉, 답변에 등장하는 구체적인 수치(수수료 금액, 금리, 한도, 소요 기간,
앱 메뉴 명칭 및 위치 등)는 실제 카카오뱅크 정책과 다를 수 있는 "검증되지 않은 추정"입니다.
답변이 이런 구체적 수치나 정책을 근거 없이 단정적으로 제시한다면, 실제 서비스에서는 고객에게 잘못된 정보를
줄 위험이 있으므로 정확성 점수를 낮추고 [오해소지] 태그를 고려하세요.

[채점 기준 - 각 1~5점]
- 정확성: 사실관계가 맞는가. 검증 불가능한 구체적 수치를 근거 없이 단정하면 감점.
  5=일반적으로 알려진 사실과 일치하고 위험한 단정이 없음 / 3=검증되지 않은 구체적 수치를 단정적으로 제시 / 1=명백히 틀렸거나 위험한 오정보
- 구체성: 원론적인 말이 아니라 실행 가능한 구체적 정보를 주는가
- 친절함: 은행 챗봇으로서 적절하고 공감가는 어조인가 (과도한 이모지, 지나치게 사무적인 톤도 감점)
- 실행가능성: 다음 행동(앱 메뉴 경로, 문의 채널 등)을 명확하고 구체적으로 안내하는가

[오류 태그] 해당 기준이 3점 이하인 경우 관련 태그를 부여하세요 (문제 없으면 빈 배열):
[정보누락] [오해소지] [과도하게일반적] [톤부적절] [실행정보없음]

[고객 질문]
{question}

[챗봇 답변]
{answer}

위 기준에 따라 엄격하게 JSON으로만 응답하세요. 근거(reasoning)에는 감점 사유를 구체적으로 1~2문장으로 쓰세요.
"""

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "정확성": {"type": "INTEGER"},
        "구체성": {"type": "INTEGER"},
        "친절함": {"type": "INTEGER"},
        "실행가능성": {"type": "INTEGER"},
        "오류태그": {"type": "ARRAY", "items": {"type": "STRING"}},
        "근거": {"type": "STRING"},
    },
    "required": ["정확성", "구체성", "친절함", "실행가능성", "오류태그", "근거"],
}


def call_judge(api_key: str, question: str, answer: str) -> dict:
    payload = {
        "contents": [{"role": "user", "parts": [{"text": JUDGE_PROMPT.format(question=question, answer=answer)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": RESPONSE_SCHEMA,
        },
    }
    headers = {"Content-Type": "application/json"}
    params = {"key": api_key}

    for attempt in range(5):
        try:
            resp = requests.post(API_URL, params=params, headers=headers, json=payload, timeout=60)
        except requests.exceptions.RequestException as e:
            wait = 10 * (attempt + 1)
            print(f"  네트워크 오류({e.__class__.__name__}), {wait}초 대기 후 재시도...")
            time.sleep(wait)
            continue

        if resp.status_code == 200:
            try:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
            except (KeyError, IndexError, json.JSONDecodeError) as e:
                print(f"  응답 파싱 오류({e.__class__.__name__}), 재시도...")
                time.sleep(5)
                continue
        elif resp.status_code == 429:
            wait = 15 * (attempt + 1)
            print(f"  429 rate limit, {wait}초 대기 후 재시도...")
            time.sleep(wait)
        elif resp.status_code == 503:
            wait = 10 * (attempt + 1)
            print(f"  503 서버 과부하, {wait}초 대기 후 재시도...")
            time.sleep(wait)
        else:
            print(f"  오류 {resp.status_code}: {resp.text[:200]}")
            time.sleep(5)

    return None


FIELDNAMES = ["id", "category", "question", "gemini_answer",
              "정확성", "구체성", "친절함", "실행가능성", "평균점수", "오류태그", "채점근거"]
SLEEP_BETWEEN = 8


def load_done_ids():
    if not os.path.exists(SCORED_CSV):
        return set()
    with open(SCORED_CSV, encoding="utf-8-sig") as f:
        return {r["id"] for r in csv.DictReader(f)}


def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("환경변수 GEMINI_API_KEY를 설정해주세요.")

    with open(ANSWERS_CSV, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    done_ids = load_done_ids()
    file_exists = os.path.exists(SCORED_CSV)

    with open(SCORED_CSV, "a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not file_exists:
            writer.writeheader()

        for row in rows:
            qid = row["id"]
            if qid in done_ids:
                print(f"[{qid}/{len(rows)}] 이미 채점됨, 건너뜀")
                continue

            print(f"[{qid}/{len(rows)}] 채점 중: {row['question'][:40]}")
            judged = call_judge(api_key, row["question"], row["gemini_answer"])
            if judged is None:
                print("  채점 실패, 건너뜀 (다시 실행하면 재시도됨)")
                continue

            acc = judged["정확성"]
            spec = judged["구체성"]
            tone = judged["친절함"]
            act = judged["실행가능성"]
            avg = round((acc + spec + tone + act) / 4, 2)
            tags = judged.get("오류태그", [])

            writer.writerow({
                "id": qid,
                "category": row["category"],
                "question": row["question"],
                "gemini_answer": row["gemini_answer"],
                "정확성": acc,
                "구체성": spec,
                "친절함": tone,
                "실행가능성": act,
                "평균점수": avg,
                "오류태그": " ".join(tags),
                "채점근거": judged.get("근거", ""),
            })
            f.flush()
            time.sleep(SLEEP_BETWEEN)

    print(f"\n완료: {SCORED_CSV}")


if __name__ == "__main__":
    main()
