#!/usr/bin/env python3
"""
네이버 블로그 포스트 발행 스크립트 (Playwright 자동화)

⚠️  주의사항: 네이버 블로그 자동화는 네이버 이용약관(제4조)에 위배될 수 있습니다.
    자동화 도구를 이용한 서비스 접근은 계정 제재 위험이 있습니다.
    이 스크립트는 교육/연구 목적으로만 제공되며, 사용자가 법적 책임을 집니다.
"""

import json
import sys
import argparse
import time
import logging
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
CONFIG_FILE = BASE_DIR / "config.yaml"
LOG_FILE = BASE_DIR / "logs" / "naver.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stderr),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ]
)
logger = logging.getLogger(__name__)


def load_config():
    import yaml
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_naver_credentials(config):
    """환경변수 우선, 없으면 config에서 로드"""
    import os
    naver_id = os.environ.get("NAVER_ID") or config.get("naver", {}).get("id", "")
    naver_pw = os.environ.get("NAVER_PW") or config.get("naver", {}).get("password", "")
    if not naver_id or not naver_pw:
        logger.error("NAVER_ID 또는 NAVER_PW가 설정되지 않았습니다.")
        sys.exit(1)
    return naver_id, naver_pw


def post_to_naver_blog(title, content, tags, image_path=None, reserve_hours=2):
    """Playwright로 네이버 블로그에 포스트 발행"""
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    except ImportError:
        logger.error("playwright가 설치되지 않았습니다. setup.sh를 먼저 실행하세요.")
        sys.exit(1)

    config = load_config()
    naver_id, naver_pw = get_naver_credentials(config)

    logger.warning("⚠️  [법적 주의] 네이버 자동화 시작 - 이용약관 위반 위험 인지함")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = context.new_page()

        try:
            # 1. 네이버 로그인
            logger.info("네이버 로그인 중...")
            page.goto("https://nid.naver.com/nidlogin.login", timeout=30000)
            page.fill("#id", naver_id)
            page.fill("#pw", naver_pw)
            page.click(".btn_login")
            page.wait_for_url("https://www.naver.com/**", timeout=15000)
            logger.info("로그인 성공")
            time.sleep(2)

            # 2. 블로그 글쓰기 페이지 이동
            logger.info("블로그 글쓰기 페이지 이동...")
            page.goto(f"https://blog.naver.com/{naver_id}", timeout=30000)
            time.sleep(2)

            # 블로그 글쓰기 버튼 클릭
            page.goto("https://blog.naver.com/PostWriteForm.naver", timeout=30000)
            time.sleep(3)

            # 3. 제목 입력 (iframe 내부 에디터)
            logger.info("제목 입력 중...")
            try:
                # 에디터 iframe 대기
                page.wait_for_selector("iframe#mainFrame", timeout=10000)
                frame = page.frame("mainFrame")
                if frame is None:
                    raise Exception("mainFrame을 찾을 수 없습니다")

                title_input = frame.wait_for_selector(".se-title-input", timeout=10000)
                title_input.click()
                title_input.fill(title)
                time.sleep(1)

                # 4. 본문 입력
                logger.info("본문 입력 중...")
                body_area = frame.wait_for_selector(".se-main-container", timeout=10000)
                body_area.click()
                frame.keyboard.type(content, delay=10)
                time.sleep(2)

                # 5. 이미지 업로드 (선택)
                if image_path and Path(image_path).exists():
                    logger.info(f"이미지 업로드: {image_path}")
                    try:
                        # 이미지 버튼 클릭
                        img_btn = frame.wait_for_selector("[data-action='image']", timeout=5000)
                        img_btn.click()
                        time.sleep(1)
                        # 파일 업로드 dialog
                        with page.expect_file_chooser() as fc:
                            frame.click("[data-action='image']")
                        file_chooser = fc.value
                        file_chooser.set_files(str(image_path))
                        time.sleep(3)
                    except Exception as img_err:
                        logger.warning(f"이미지 업로드 실패 (계속 진행): {img_err}")

                # 6. 태그 입력
                if tags:
                    logger.info("태그 입력 중...")
                    try:
                        tag_input = frame.wait_for_selector(".se-tag-input", timeout=5000)
                        tag_input.click()
                        for tag in tags[:10]:
                            tag_input.fill(tag)
                            frame.keyboard.press("Enter")
                            time.sleep(0.5)
                    except Exception as tag_err:
                        logger.warning(f"태그 입력 실패 (계속 진행): {tag_err}")

                # 7. 예약 발행 설정
                reserve_time = datetime.now() + timedelta(hours=reserve_hours)
                logger.info(f"예약 발행 설정: {reserve_time.strftime('%Y-%m-%d %H:%M')}")

                try:
                    # 발행 버튼 클릭
                    publish_btn = frame.wait_for_selector(".se-publish-btn", timeout=5000)
                    publish_btn.click()
                    time.sleep(1)

                    # 예약 발행 옵션 선택
                    reserve_radio = frame.wait_for_selector("[data-type='reserve']", timeout=5000)
                    reserve_radio.click()
                    time.sleep(0.5)

                    # 날짜/시간 입력
                    date_str = reserve_time.strftime("%Y.%m.%d")
                    time_str = reserve_time.strftime("%H:%M")
                    frame.fill("[name='reserveDate']", date_str)
                    frame.fill("[name='reserveTime']", time_str)
                    time.sleep(0.5)

                    # 발행 확인
                    confirm_btn = frame.wait_for_selector(".btn_publish", timeout=5000)
                    confirm_btn.click()
                    time.sleep(3)

                except Exception as pub_err:
                    # 예약 실패 시 즉시 발행으로 폴백
                    logger.warning(f"예약 발행 실패, 즉시 발행으로 대체: {pub_err}")
                    try:
                        immediate_btn = frame.wait_for_selector(".btn_publish_now", timeout=5000)
                        immediate_btn.click()
                        time.sleep(3)
                    except Exception:
                        logger.error("발행 실패")
                        browser.close()
                        return None

            except PlaywrightTimeout as te:
                logger.error(f"타임아웃 오류: {te}")
                browser.close()
                return None

            # 8. 발행 후 URL 수집
            current_url = page.url
            logger.info(f"발행 완료: {current_url}")

            result = {
                "url": current_url,
                "published_at": reserve_time.isoformat() if reserve_hours > 0 else datetime.now().isoformat(),
                "platform": "naver",
            }
            browser.close()
            return result

        except Exception as e:
            logger.error(f"예기치 않은 오류: {e}")
            browser.close()
            return None


def main():
    parser = argparse.ArgumentParser(description="네이버 블로그 포스트 발행")
    parser.add_argument("--title", required=True, help="포스트 제목")
    parser.add_argument("--content", required=True, help="포스트 본문")
    parser.add_argument("--tags", default="", help="태그 (쉼표 구분)")
    parser.add_argument("--image", default=None, help="썸네일 이미지 경로")
    parser.add_argument("--reserve-hours", type=int, default=2, help="예약 발행 시간 오프셋")

    args = parser.parse_args()
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]

    result = post_to_naver_blog(
        title=args.title,
        content=args.content,
        tags=tags,
        image_path=args.image,
        reserve_hours=args.reserve_hours,
    )

    if result:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(json.dumps({"status": "error", "url": None}), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
