#!/usr/bin/env python3
"""
Tistory 포스트 발행 스크립트
OAuth 2.0 인증 + Tistory API로 포스트 작성 및 예약 발행
"""

import json
import sys
import os
import argparse
import time
import requests
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
CONFIG_FILE = BASE_DIR / "config.yaml"


def load_config():
    import yaml
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_token(access_token):
    """access_token을 config.yaml에 저장"""
    import yaml
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    config["tistory"]["access_token"] = access_token
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False)
    print("[INFO] access_token 저장 완료", file=sys.stderr)


def oauth_authorize(config):
    """OAuth 2.0 인증 URL 출력 및 code 입력 받기"""
    client_id = config["tistory"]["client_id"]
    redirect_uri = "https://www.tistory.com/auth/login"
    auth_url = (
        f"https://www.tistory.com/oauth/authorize"
        f"?client_id={client_id}"
        f"&redirect_uri={redirect_uri}"
        f"&response_type=code"
    )
    print(f"\n[OAuth] 아래 URL을 브라우저에서 열어 로그인하세요:\n{auth_url}\n")
    code = input("리다이렉트된 URL에서 'code=' 뒤의 값을 입력하세요: ").strip()
    return code


def get_access_token(config, code):
    """Authorization code로 access_token 획득"""
    url = "https://www.tistory.com/oauth/access_token"
    params = {
        "client_id": config["tistory"]["client_id"],
        "client_secret": config["tistory"]["client_secret"],
        "redirect_uri": "https://www.tistory.com/auth/login",
        "code": code,
        "grant_type": "authorization_code",
    }
    resp = requests.get(url, params=params, timeout=10)
    # 응답 형식: access_token=TOKEN
    token = dict(p.split("=") for p in resp.text.split("&")).get("access_token", "")
    if not token:
        print(f"[ERROR] 토큰 획득 실패: {resp.text}", file=sys.stderr)
        sys.exit(1)
    return token


def attach_image(config, image_path):
    """이미지를 Tistory에 업로드하고 URL 반환"""
    token = config["tistory"]["access_token"]
    blog_name = config["tistory"]["blog_name"]
    url = "https://www.tistory.com/apis/post/attach"

    with open(image_path, "rb") as f:
        files = {"uploadedfile": (Path(image_path).name, f, "image/png")}
        params = {
            "access_token": token,
            "blogName": blog_name,
            "output": "json",
        }
        resp = requests.post(url, params=params, files=files, timeout=30)

    if resp.status_code != 200:
        print(f"[WARN] 이미지 업로드 실패: {resp.text}", file=sys.stderr)
        return None

    data = resp.json()
    return data.get("tistory", {}).get("url", None)


def post_write(config, title, content, tags, image_url=None, reserve_hours=2):
    """Tistory 포스트 작성 (예약 발행)"""
    token = config["tistory"]["access_token"]
    blog_name = config["tistory"]["blog_name"]
    url = "https://www.tistory.com/apis/post/write"

    # 예약 발행 시간 (Unix timestamp)
    publish_time = int((datetime.now() + timedelta(hours=reserve_hours)).timestamp())

    # 이미지가 있으면 본문 상단에 삽입
    if image_url:
        content = f'<img src="{image_url}" alt="{title}" />\n\n' + content

    params = {
        "access_token": token,
        "output": "json",
        "blogName": blog_name,
        "title": title,
        "content": content,
        "visibility": "3",        # 0: 비공개, 3: 공개
        "categoryId": "0",        # 기본 카테고리
        "tag": ",".join(tags),
        "acceptComment": "1",
        "published": str(publish_time),
    }

    resp = requests.post(url, data=params, timeout=30)

    if resp.status_code != 200:
        print(f"[ERROR] 포스트 작성 실패 ({resp.status_code}): {resp.text}", file=sys.stderr)
        sys.exit(1)

    data = resp.json()
    tistory_data = data.get("tistory", {})
    post_url = tistory_data.get("url", "")
    post_id = tistory_data.get("postId", "")

    return {
        "url": post_url,
        "post_id": post_id,
        "published_at": datetime.fromtimestamp(publish_time).isoformat(),
    }


def main():
    parser = argparse.ArgumentParser(description="Tistory 포스트 발행")
    subparsers = parser.add_subparsers(dest="command")

    # auth 명령 (최초 1회 OAuth 설정)
    subparsers.add_parser("auth", help="OAuth 인증 설정")

    # post 명령
    post_parser = subparsers.add_parser("post", help="포스트 발행")
    post_parser.add_argument("--title", required=True, help="포스트 제목")
    post_parser.add_argument("--content", required=True, help="포스트 본문 (HTML 또는 텍스트)")
    post_parser.add_argument("--tags", default="", help="태그 (쉼표 구분)")
    post_parser.add_argument("--image", default=None, help="썸네일 이미지 경로")
    post_parser.add_argument("--reserve-hours", type=int, default=2, help="예약 발행 시간 오프셋")

    args = parser.parse_args()
    config = load_config()

    if args.command == "auth":
        code = oauth_authorize(config)
        token = get_access_token(config, code)
        save_token(token)
        print(f"[SUCCESS] 인증 완료! access_token: {token[:20]}...")

    elif args.command == "post":
        if not config["tistory"].get("access_token"):
            print("[ERROR] access_token이 없습니다. 먼저 'auth' 명령으로 인증하세요.", file=sys.stderr)
            sys.exit(1)

        tags = [t.strip() for t in args.tags.split(",") if t.strip()]

        # 이미지 업로드
        image_url = None
        if args.image and Path(args.image).exists():
            print("[INFO] 이미지 업로드 중...", file=sys.stderr)
            image_url = attach_image(config, args.image)
            if image_url:
                print(f"[INFO] 이미지 업로드 완료: {image_url}", file=sys.stderr)

        print("[INFO] 포스트 작성 중...", file=sys.stderr)
        result = post_write(
            config=config,
            title=args.title,
            content=args.content,
            tags=tags,
            image_url=image_url,
            reserve_hours=args.reserve_hours,
        )

        print(json.dumps(result, ensure_ascii=False))

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
