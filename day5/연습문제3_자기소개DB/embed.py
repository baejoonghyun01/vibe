"""자기소개 표 4개(profile_*)의 content 를 Gemini 임베딩으로 벡터화해서 embedding 열에 저장합니다.

사용법
  python embed.py --limit 2                 # 표마다 2행만 먼저 시험
  python embed.py                           # embedding 이 비어 있는 모든 행
  python embed.py --search "취미가 뭐야?"     # 저장된 벡터로 비슷한 문장 찾기

먼저 profile.sql 을 Supabase SQL Editor 에서 실행해 표를 만들어야 합니다.
필요한 값은 같은 폴더의 .env 에 넣습니다 (.env.example 참고, Git에 올라가지 않음).
설치할 패키지는 없습니다 (파이썬 기본 기능만 사용).
"""

import argparse
import json
import math
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

if sys.stdout:
    sys.stdout.reconfigure(encoding="utf-8")

TABLES = ["profile_basic", "profile_education", "profile_hobby", "profile_role_model"]
DIM = 768          # profile.sql 의 vector(768) 과 같아야 함
BATCH = 50         # Gemini 한 번 요청에 넣을 문장 수
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


def load_env():
    path = Path(__file__).with_name(".env")
    if not path.exists():
        sys.exit(".env 파일이 없습니다. .env.example 을 복사해 .env 로 만들고 값을 채우세요.")
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    missing = [k for k in ("GEMINI_API_KEY", "SUPABASE_URL", "SUPABASE_SECRET_KEY") if not env.get(k)]
    if missing:
        sys.exit(f".env 에 값이 비어 있습니다: {', '.join(missing)}")
    if env["SUPABASE_SECRET_KEY"].startswith("sb_publishable_"):
        sys.exit("SUPABASE_SECRET_KEY 에 공개용 키가 들어 있습니다. 벡터 저장에는 비밀 키(sb_secret_...)가 필요합니다.")
    return env


class ApiError(Exception):
    pass


def http(method, url, headers, body=None, retries=4):
    data = json.dumps(body).encode() if body is not None else None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                text = res.read().decode()
                return json.loads(text) if text else None
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 503) and attempt < retries - 1:
                wait = 2 ** attempt * 5
                print(f"  요청이 많아 {wait}초 기다렸다가 다시 시도합니다 ({e.code})")
                time.sleep(wait)
                continue
            # 키가 오류 메시지에 섞여 나오지 않도록 주소의 쿼리는 빼고 출력
            raise ApiError(f"{method} {url.split('?')[0]} 실패 ({e.code}): {detail}")
        except urllib.error.URLError as e:
            raise ApiError(f"{method} {url.split('?')[0]} 연결 실패: {e.reason}")
        except (TimeoutError, OSError) as e:
            raise ApiError(f"{method} {url.split('?')[0]} 응답 없음: {e}")


def to_pgvector(v):
    # pgvector 는 "[0.1,0.2,...]" 글자 형식으로 받습니다
    return "[" + ",".join(f"{x:.7f}" for x in v) + "]"


class Supabase:
    def __init__(self, url, key):
        self.base = url.rstrip("/").removesuffix("/rest/v1") + "/rest/v1"
        self.headers = {"apikey": key}
        if key.startswith("eyJ"):  # 예전 방식 service_role 키
            self.headers["Authorization"] = f"Bearer {key}"

    def rows_without_embedding(self, table, limit=None):
        url = f"{self.base}/{table}?select=id,title,content&embedding=is.null&order=id"
        if limit:
            url += f"&limit={limit}"
        return http("GET", url, self.headers)

    def save_embedding(self, table, row_id, vector):
        http("PATCH", f"{self.base}/{table}?id=eq.{row_id}", self.headers, {"embedding": to_pgvector(vector)})

    def match(self, vector, count=3):
        return http("POST", f"{self.base}/rpc/match_profile", self.headers,
                    {"query_embedding": to_pgvector(vector), "match_count": count})


class Gemini:
    def __init__(self, key, model):
        self.headers = {"x-goog-api-key": key}
        self.model = model

    def embed(self, texts, task):
        """task: 저장할 문장은 RETRIEVAL_DOCUMENT, 검색 질문은 RETRIEVAL_QUERY"""
        body = {"requests": [{
            "model": f"models/{self.model}",
            "content": {"parts": [{"text": t}]},
            "taskType": task,
            "outputDimensionality": DIM,
        } for t in texts]}
        res = http("POST", f"{GEMINI_BASE}/models/{self.model}:batchEmbedContents", self.headers, body)
        # 3072보다 작은 차원으로 줄이면 길이를 1로 맞춰야 유사도가 정확함
        return [normalize(e["values"]) for e in res["embeddings"]]


def normalize(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def run_embed(db, ai, limit):
    jobs = [(t, r) for t in TABLES for r in db.rows_without_embedding(t, limit)]
    if not jobs:
        print("벡터화할 행이 없습니다 (모든 행에 embedding 이 이미 있음).")
        return
    print(f"{len(jobs)}행을 벡터화합니다 (모델 {ai.model}, {DIM}차원)")
    done = 0
    for i in range(0, len(jobs), BATCH):
        chunk = jobs[i:i + BATCH]
        vectors = ai.embed([r["content"] for _, r in chunk], "RETRIEVAL_DOCUMENT")
        for (table, row), vec in zip(chunk, vectors):
            if len(vec) != DIM:
                raise ApiError(f"벡터 길이가 {len(vec)}입니다. {DIM}이어야 합니다.")
            db.save_embedding(table, row["id"], vec)
            done += 1
            print(f"  [{done}/{len(jobs)}] {table} id={row['id']} {row['title']}")
    print(f"완료: {done}행 저장")


def run_search(db, ai, question):
    [vec] = ai.embed([question], "RETRIEVAL_QUERY")
    print(f"질문: {question}\n")
    for r in db.match(vec, 3):
        print(f"  {r['similarity']:.3f}  [{r['source']}] {r['title']}: {r['content']}")


def main():
    p = argparse.ArgumentParser(description="자기소개 표 content 벡터화 (Gemini)")
    p.add_argument("--limit", type=int, help="표마다 이번에 처리할 최대 행 수 (시험용)")
    p.add_argument("--search", help="이 질문과 비슷한 문장 3개 찾기")
    args = p.parse_args()

    env = load_env()
    db = Supabase(env["SUPABASE_URL"], env["SUPABASE_SECRET_KEY"])
    ai = Gemini(env["GEMINI_API_KEY"], env.get("GEMINI_EMBED_MODEL") or "gemini-embedding-001")

    try:
        if args.search:
            run_search(db, ai, args.search)
        else:
            run_embed(db, ai, args.limit)
    except ApiError as e:
        if "PGRST205" in str(e) or "PGRST202" in str(e):
            sys.exit("Supabase에 표나 함수가 없습니다. profile.sql 을 SQL Editor 에서 먼저 실행하세요.\n" + str(e))
        sys.exit(str(e))


if __name__ == "__main__":
    main()
