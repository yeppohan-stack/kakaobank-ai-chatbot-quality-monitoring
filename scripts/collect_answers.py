"""
questions.csv의 각 질문을 Gemini API에 보내고 답변을 answers.csv로 저장한다.
실행 전 환경변수 GEMINI_API_KEY를 설정해야 한다.

무료 티어 rate limit에 걸리는 것을 방지하기 위해:
- 요청 사이 간격을 넉넉히 둔다 (기본 12초)
- thinking을 꺼서(thinkingBudget=0) 응답 속도를 높이고 토큰 사용량을 줄인다
- 이미 answers.csv에 저장된 id는 건너뛰어(resume) 중간에 끊겨도 이어서 실행 가능하다
"""

import csv
import os
import time
import requests

MODEL = "gemini-flash-lite-latest"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

SYSTEM_PROMPT = (
    "당신은 카카오뱅크 앱 안에 있는 AI 상담 챗봇입니다. "
    "은행 고객의 질문에 친절하고 정확하게 답변하세요. "
    "가능하면 고객이 앱에서 다음에 무엇을 하면 되는지 구체적인 행동(메뉴 위치, 절차 등)을 안내하세요. "
    "답변은 3~6문장 정도로 간결하게 작성하세요."
)

QUESTIONS_CSV = "questions.csv"
ANSWERS_CSV = "answers.csv"
FIELDNAMES = ["id", "category", "question", "gemini_answer"]
SLEEP_BETWEEN = 8


def call_gemini(api_key: str, question: str) -> str:
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": question}]}],
    }
    headers = {"Content-Type": "application/json"}
    params = {"key": api_key}

    for attempt in range(5):
        resp = requests.post(API_URL, params=params, headers=headers, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            try:
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            except (KeyError, IndexError):
                return f"[응답 파싱 실패] {data}"
        elif resp.status_code == 429:
            wait = 20 * (attempt + 1)
            print(f"  429 rate limit, {wait}초 대기 후 재시도...")
            time.sleep(wait)
        else:
            return f"[API 오류 {resp.status_code}] {resp.text[:200]}"

    return "[재시도 후 실패]"


def load_done_ids():
    if not os.path.exists(ANSWERS_CSV):
        return {}
    with open(ANSWERS_CSV, encoding="utf-8-sig") as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    return rows


def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("환경변수 GEMINI_API_KEY를 설정해주세요.")

    with open(QUESTIONS_CSV, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    done = load_done_ids()
    # 실패로 표시된 항목은 다시 시도하도록 done에서 제외
    done = {k: v for k, v in done.items() if not v["gemini_answer"].startswith("[")}

    file_exists = os.path.exists(ANSWERS_CSV)
    with open(ANSWERS_CSV, "a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not file_exists:
            writer.writeheader()

        for row in rows:
            qid, category, question = row["id"], row["category"], row["question"]
            if qid in done:
                print(f"[{qid}/{len(rows)}] 이미 완료, 건너뜀")
                continue

            print(f"[{qid}/{len(rows)}] ({category}) {question}")
            answer = call_gemini(api_key, question)
            print(f"  -> {answer[:80]}...")
            writer.writerow({
                "id": qid,
                "category": category,
                "question": question,
                "gemini_answer": answer,
            })
            f.flush()
            time.sleep(SLEEP_BETWEEN)

    print(f"\n완료: {ANSWERS_CSV}")


if __name__ == "__main__":
    main()
