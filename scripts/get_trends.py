#!/usr/bin/env python3
"""
트렌드 키워드 수집 및 스코어링 (카테고리 특화 버전)

집중 카테고리 (높은 광고 단가 순):
  금융/재테크, 부동산, 건강/의료, 육아, 생활/절약, AI/테크

파이프라인:
  1. SerpAPI  → KR 실시간 트렌드 수집 (검색량 포함)
  2. 필터링   → 한국어, 최소 검색량, 스포츠/즉각정보 제거
  3. 카테고리 매칭 → 6개 카테고리 외 전부 제외
  4. Naver DataLab → 카테고리별 오늘 트렌드 강도 측정
  5. 스코어링 → 검색량(40%) + 네이버 카테고리 트렌드(30%) + CPC 가중치(30%)
  6. 출력     → 키워드 확정 OR 카테고리 폴백 (Claude가 주제 선정)
"""

import json
import sys
import re
import requests
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
CONFIG_FILE = BASE_DIR / "config.yaml"
HISTORY_FILE = BASE_DIR / "data" / "posts_history.json"


# ─────────────────────────────────────────────
# 카테고리 정의
# ─────────────────────────────────────────────
CATEGORIES = {
    "금융/재테크": {
        "match": [
            "재테크", "주식", "ETF", "청약", "금리", "적금", "펀드", "연금",
            "세금", "절세", "ISA", "IRP", "배당", "코인", "비트코인",
            "환율", "달러", "투자", "증권", "채권", "파킹통장",
        ],
        "seeds": ["재테크", "주식", "청약", "금리", "ETF"],
        "cpc_weight": 1.0,
    },
    "부동산": {
        "match": [
            "아파트", "전세", "청약", "부동산", "임대", "집값", "월세",
            "분양", "재개발", "재건축", "빌라", "오피스텔", "공시지가",
            "취득세", "양도세",
        ],
        "seeds": ["아파트", "전세", "청약", "부동산", "월세"],
        "cpc_weight": 1.0,
    },
    "건강/의료": {
        "match": [
            "건강", "다이어트", "영양제", "건강검진", "보험", "의료",
            "병원", "약", "운동", "헬스", "비타민", "질병", "증상",
            "실손", "암보험", "당뇨", "고혈압", "수면", "면역",
        ],
        "seeds": ["건강검진", "다이어트", "영양제", "실손보험", "건강"],
        "cpc_weight": 1.0,
    },
    "육아": {
        "match": [
            "육아", "임신", "출산", "어린이집", "유아", "아기", "태교",
            "육아휴직", "유치원", "초등", "분유", "기저귀", "이유식",
            "산후조리", "신생아",
        ],
        "seeds": ["육아", "임신", "출산", "어린이집", "이유식"],
        "cpc_weight": 0.85,
    },
    "생활/절약": {
        "match": [
            "절약", "카드", "지원금", "생활비", "공과금", "할인",
            "쿠폰", "혜택", "정부지원", "복지", "무료", "청구할인",
            "가스비", "전기요금", "통신비", "구독",
        ],
        "seeds": ["카드혜택", "정부지원금", "생활비절약", "공과금", "절약"],
        "cpc_weight": 0.85,
    },
    "AI/테크": {
        "match": [
            "AI", "인공지능", "챗GPT", "스마트폰", "갤럭시", "아이폰",
            "앱", "IT", "테크", "반도체", "클라우드", "애플", "삼성",
            "GPT", "딥시크", "빅테크", "자율주행",
        ],
        "seeds": ["AI", "챗GPT", "갤럭시", "인공지능", "스마트폰"],
        "cpc_weight": 0.9,
    },
}

# 즉각 정보형 키워드 (블로그 유입 없음) - 카테고리 통과해도 제거
INSTANT_INFO_PATTERNS = [
    r"오늘\s*(날씨|기온|미세먼지|환율|주가|금값)",
    r"현재\s*(날씨|환율|주가|금리|시각|시세)",
    r"실시간\s*(주가|환율|날씨)",
    r"\d+월\s*\d+일",
]

# 스포츠/경기 결과 패턴
SPORTS_PATTERNS = [
    r".+\s+(대|vs|VS)\s+.+",
    r".+(경기|결과|승리|패배|득점)",
    r"(콜드게임|연장전|홈런|노히트)",
]


# ─────────────────────────────────────────────
# 유틸
# ─────────────────────────────────────────────
def load_config():
    import yaml
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def load_history():
    if not HISTORY_FILE.exists():
        return {"posts": [], "last_updated": None}
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def get_recent_keywords(history, exclude_days=7):
    cutoff = datetime.now() - timedelta(days=exclude_days)
    used = set()
    for post in history.get("posts", []):
        try:
            if datetime.fromisoformat(post.get("posted_at", "")) >= cutoff:
                used.add(post.get("keyword", "").strip())
        except ValueError:
            continue
    return used

def is_korean_enough(text, min_ratio=0.3):
    korean = len(re.findall(r'[가-힣]', text))
    total = len(text.replace(" ", ""))
    return total > 0 and (korean / total) >= min_ratio

def is_sports(text):
    return any(re.search(p, text) for p in SPORTS_PATTERNS)

def is_instant_info(text):
    return any(re.search(p, text) for p in INSTANT_INFO_PATTERNS)

def match_category(keyword):
    """키워드가 속하는 카테고리명 반환 (없으면 None)"""
    kw_upper = keyword.upper()
    for cat_name, cat_data in CATEGORIES.items():
        for match_kw in cat_data["match"]:
            if match_kw.upper() in kw_upper:
                return cat_name
    return None


# ─────────────────────────────────────────────
# 1. SerpAPI 트렌드 수집
# ─────────────────────────────────────────────
def get_serpapi_trends(api_key, geo="KR", hl="ko", hours=24):
    try:
        from serpapi import GoogleSearch
    except ImportError:
        print("[WARN] google-search-results 미설치", file=sys.stderr)
        return []
    try:
        items = []
        for item in GoogleSearch({
            "engine": "google_trends_trending_now",
            "geo": geo, "hl": hl, "hours": hours, "api_key": api_key,
        }).get_dict().get("trending_searches", []):
            q = item.get("query", "").strip()
            v = item.get("search_volume", 0) or 0
            if q:
                items.append({"keyword": q, "search_volume": v})
        print(f"[INFO] SerpAPI 수집: {len(items)}개", file=sys.stderr)
        return items
    except Exception as e:
        print(f"[WARN] SerpAPI 실패: {e}", file=sys.stderr)
        return []


# ─────────────────────────────────────────────
# 2. 필터링 + 카테고리 매칭
# ─────────────────────────────────────────────
def filter_and_match(items, excluded, min_volume=500):
    matched = []
    for item in items:
        kw = item["keyword"]

        if kw in excluded:
            continue
        if not is_korean_enough(kw):
            continue
        if is_sports(kw):
            print(f"  [SKIP 경기] {kw}", file=sys.stderr)
            continue
        if is_instant_info(kw):
            print(f"  [SKIP 즉각정보] {kw}", file=sys.stderr)
            continue
        if item["search_volume"] < min_volume:
            continue

        cat = match_category(kw)
        if cat is None:
            print(f"  [SKIP 카테고리외] {kw}", file=sys.stderr)
            continue

        item["category"] = cat
        item["cpc_weight"] = CATEGORIES[cat]["cpc_weight"]
        matched.append(item)
        print(f"  [✓ {cat}] {kw} (검색량:{item['search_volume']})", file=sys.stderr)

    print(f"[INFO] 카테고리 매칭: {len(matched)}개", file=sys.stderr)
    return matched


# ─────────────────────────────────────────────
# 3. Naver DataLab - 카테고리별 트렌드 강도 측정
# ─────────────────────────────────────────────
def get_category_trends_naver(client_id, client_secret):
    """6개 카테고리 각각의 현재 네이버 트렌드 강도를 반환"""
    url = "https://openapi.naver.com/v1/datalab/search"
    headers = {
        "X-Naver-Client-Id": client_id,
        "X-Naver-Client-Secret": client_secret,
        "Content-Type": "application/json",
    }
    today = datetime.now()
    start = (today - timedelta(days=14)).strftime("%Y-%m-%d")
    end = today.strftime("%Y-%m-%d")

    category_scores = {}

    for cat_name, cat_data in CATEGORIES.items():
        seeds = cat_data["seeds"][:5]
        try:
            resp = requests.post(url, headers=headers, json={
                "startDate": start,
                "endDate": end,
                "timeUnit": "date",
                "keywordGroups": [
                    {"groupName": s, "keywords": [s]} for s in seeds
                ],
            }, timeout=10)

            if resp.status_code != 200:
                category_scores[cat_name] = 0
                continue

            results = resp.json().get("results", [])
            # 최근 7일 평균 ratio (각 시드의 평균 → 카테고리 평균)
            seed_avgs = []
            for r in results:
                recent = r.get("data", [])[-7:]
                if recent:
                    seed_avgs.append(sum(x.get("ratio", 0) for x in recent) / len(recent))
            category_scores[cat_name] = sum(seed_avgs) / len(seed_avgs) if seed_avgs else 0

        except Exception as e:
            print(f"[WARN] DataLab {cat_name} 실패: {e}", file=sys.stderr)
            category_scores[cat_name] = 0

    # 정규화 (0.0 ~ 1.0)
    max_score = max(category_scores.values(), default=1) or 1
    normalized = {k: v / max_score for k, v in category_scores.items()}

    print("\n[INFO] 네이버 카테고리 트렌드:", file=sys.stderr)
    for cat, score in sorted(normalized.items(), key=lambda x: -x[1]):
        bar = "█" * int(score * 10)
        print(f"  {bar:<10} {score:.2f}  {cat}", file=sys.stderr)

    return normalized


# ─────────────────────────────────────────────
# 4. 최종 스코어링
# ─────────────────────────────────────────────
def score_and_rank(candidates, category_trends):
    max_vol = max((c["search_volume"] for c in candidates), default=1) or 1

    for c in candidates:
        vol   = c["search_volume"] / max_vol                        # 검색량   40%
        naver = category_trends.get(c["category"], 0)              # 네이버   30%
        cpc   = c["cpc_weight"]                                     # CPC 가중  30%
        c["final_score"] = vol * 0.4 + naver * 0.3 + cpc * 0.3

    candidates.sort(key=lambda x: -x["final_score"])

    print("\n[INFO] 최종 스코어링:", file=sys.stderr)
    for i, c in enumerate(candidates[:5]):
        print(
            f"  {'🏆' if i==0 else f'{i+1}위'} [{c['final_score']:.3f}] "
            f"{c['keyword']} ({c['category']}, "
            f"검색량:{c['search_volume']}, "
            f"네이버트렌드:{category_trends.get(c['category'],0):.2f})",
            file=sys.stderr
        )
    return candidates


# ─────────────────────────────────────────────
# 메인
# ─────────────────────────────────────────────
def main():
    config = load_config()
    history = load_history()

    exclude_days = config.get("content", {}).get("keywords_to_exclude_days", 7)
    excluded = get_recent_keywords(history, exclude_days)

    # 1. SerpAPI
    serp_cfg = config.get("serpapi", {})
    raw = []
    if serp_cfg.get("api_key") and serp_cfg["api_key"] != "YOUR_SERPAPI_KEY":
        raw = get_serpapi_trends(
            api_key=serp_cfg["api_key"],
            geo=serp_cfg.get("geo", "KR"),
            hl=serp_cfg.get("hl", "ko"),
            hours=serp_cfg.get("hours", 24),
        )

    # 2. 필터링 + 카테고리 매칭
    matched = filter_and_match(raw, excluded, min_volume=500)

    # 3. Naver DataLab 카테고리 트렌드
    dl_cfg = config.get("naver_datalab", {})
    category_trends = {}
    if dl_cfg.get("client_id") and dl_cfg["client_id"] != "YOUR_NAVER_DATALAB_CLIENT_ID":
        category_trends = get_category_trends_naver(
            dl_cfg["client_id"], dl_cfg["client_secret"]
        )

    # 4. SerpAPI 매칭 키워드 있으면 스코어링
    if matched:
        ranked = score_and_rank(matched, category_trends)
        winner = ranked[0]
        output = {
            "mode": "keyword",
            "keyword": winner["keyword"],
            "category": winner["category"],
            "search_volume": winner["search_volume"],
            "final_score": round(winner["final_score"], 3),
            "naver_category_trend": round(category_trends.get(winner["category"], 0), 3),
            "runner_up": [
                {"keyword": c["keyword"], "category": c["category"]}
                for c in ranked[1:4]
            ],
            "collected_at": datetime.now().isoformat(),
        }

    else:
        # 폴백: SerpAPI에 카테고리 키워드 없음 → 네이버에서 가장 뜨는 카테고리 반환
        # Claude가 그 카테고리 내에서 주제 직접 선정
        if category_trends:
            best_cat = max(category_trends, key=lambda k: category_trends[k])
        else:
            best_cat = "금융/재테크"  # 최고 CPC 카테고리로 기본값

        print(f"\n[INFO] SerpAPI 카테고리 매칭 없음 → 폴백: {best_cat}", file=sys.stderr)
        output = {
            "mode": "category_fallback",
            "keyword": None,
            "category": best_cat,
            "naver_category_trend": round(category_trends.get(best_cat, 0), 3),
            "category_trends": {k: round(v, 3) for k, v in
                                 sorted(category_trends.items(), key=lambda x: -x[1])},
            "collected_at": datetime.now().isoformat(),
        }

    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
