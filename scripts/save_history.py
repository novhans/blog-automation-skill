#!/usr/bin/env python3
"""
포스트 발행 기록 관리 스크립트
posts_history.json 업데이트 및 조회
"""

import json
import sys
import argparse
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
HISTORY_FILE = BASE_DIR / "data" / "posts_history.json"


def load_history():
    if not HISTORY_FILE.exists():
        return {"posts": [], "last_updated": None}
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_history(history):
    history["last_updated"] = datetime.now().isoformat()
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def add_post(keyword, title, tistory_url=None, naver_url=None, platform="both"):
    """새 포스트 기록 추가"""
    history = load_history()
    entry = {
        "keyword": keyword,
        "title": title,
        "posted_at": datetime.now().isoformat(),
        "platform": platform,
        "tistory_url": tistory_url,
        "naver_url": naver_url,
    }
    history["posts"].append(entry)
    save_history(history)
    print(json.dumps({"status": "ok", "entry": entry}, ensure_ascii=False))


def list_recent(days=7):
    """최근 N일 발행 기록 조회"""
    history = load_history()
    cutoff = datetime.now() - timedelta(days=days)
    recent = []
    for post in history["posts"]:
        try:
            post_date = datetime.fromisoformat(post["posted_at"])
            if post_date >= cutoff:
                recent.append(post)
        except (ValueError, KeyError):
            continue
    print(json.dumps({"posts": recent, "count": len(recent)}, ensure_ascii=False, indent=2))


def get_used_keywords(days=7):
    """최근 N일 사용된 키워드 목록 반환"""
    history = load_history()
    cutoff = datetime.now() - timedelta(days=days)
    keywords = set()
    for post in history["posts"]:
        try:
            post_date = datetime.fromisoformat(post["posted_at"])
            if post_date >= cutoff:
                keywords.add(post.get("keyword", "").strip())
        except (ValueError, KeyError):
            continue
    print(json.dumps({"keywords": list(keywords), "count": len(keywords)}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="포스트 발행 기록 관리")
    subparsers = parser.add_subparsers(dest="command")

    # add 명령
    add_parser = subparsers.add_parser("add", help="포스트 기록 추가")
    add_parser.add_argument("--keyword", required=True, help="사용된 키워드")
    add_parser.add_argument("--title", required=True, help="포스트 제목")
    add_parser.add_argument("--tistory-url", default=None, help="Tistory 포스트 URL")
    add_parser.add_argument("--naver-url", default=None, help="네이버 포스트 URL")
    add_parser.add_argument("--platform", default="both", choices=["tistory", "naver", "both"])

    # list 명령
    list_parser = subparsers.add_parser("list", help="최근 포스트 목록 조회")
    list_parser.add_argument("--days", type=int, default=7, help="조회 기간 (일)")

    # keywords 명령
    kw_parser = subparsers.add_parser("keywords", help="사용된 키워드 조회")
    kw_parser.add_argument("--days", type=int, default=7, help="조회 기간 (일)")

    args = parser.parse_args()

    if args.command == "add":
        add_post(
            keyword=args.keyword,
            title=args.title,
            tistory_url=args.tistory_url,
            naver_url=args.naver_url,
            platform=args.platform,
        )
    elif args.command == "list":
        list_recent(days=args.days)
    elif args.command == "keywords":
        get_used_keywords(days=args.days)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
