#!/usr/bin/env bash
# blog-automation 초기 설정 스크립트
# 실행: bash setup.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================="
echo "  블로그 자동화 초기 설정 시작"
echo "=========================================="

# 1. 디렉토리 생성
echo "[1/5] 디렉토리 구조 생성..."
mkdir -p scripts data images logs

# 2. Python 패키지 설치
echo "[2/5] Python 패키지 설치..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
echo "  → requirements.txt 설치 완료"

# 3. Playwright 브라우저 설치
echo "[3/5] Playwright Chromium 설치..."
python -m playwright install chromium
echo "  → Chromium 설치 완료"

# 4. config.yaml 확인
echo "[4/5] 설정 파일 확인..."
if grep -q "YOUR_TISTORY_CLIENT_ID" config.yaml; then
    echo ""
    echo "  ⚠️  config.yaml을 편집하여 API 키를 설정하세요:"
    echo ""
    echo "  [Tistory]"
    echo "    https://www.tistory.com/guide/api/manage/register 에서 앱 등록"
    echo "    client_id, client_secret 입력"
    echo ""
    echo "  [네이버 DataLab]"
    echo "    https://developers.naver.com/apps 에서 앱 등록"
    echo "    client_id, client_secret 입력"
    echo ""
    echo "  [네이버 로그인]"
    echo "    환경변수 설정: export NAVER_ID=... && export NAVER_PW=..."
    echo "    또는 config.yaml의 naver.id, naver.password 입력"
    echo ""
    read -p "config.yaml 편집 후 Enter를 눌러 계속하세요..."
fi

# 5. Tistory OAuth 인증 (선택)
echo "[5/5] Tistory OAuth 인증..."
if grep -q '"access_token": ""' config.yaml || grep -q "access_token: ''" config.yaml; then
    read -p "Tistory OAuth 인증을 지금 진행하시겠습니까? [y/N] " do_auth
    if [[ "$do_auth" =~ ^[Yy]$ ]]; then
        python scripts/post_tistory.py auth
    else
        echo "  나중에 수동으로 실행: python scripts/post_tistory.py auth"
    fi
else
    echo "  → access_token이 이미 설정되어 있습니다."
fi

# cron 등록
echo ""
echo "=========================================="
echo "  Cron 자동 실행 설정"
echo "=========================================="
CLAUDE_BIN="/home/worker/.local/bin/claude"

if [ ! -f "$CLAUDE_BIN" ]; then
    # claude CLI 위치 자동 탐지
    CLAUDE_BIN=$(which claude 2>/dev/null || echo "")
    if [ -z "$CLAUDE_BIN" ]; then
        echo "  ⚠️  claude CLI를 찾을 수 없습니다. 경로를 직접 지정하세요."
        CLAUDE_BIN="/usr/local/bin/claude"
    fi
fi

LOG_FILE="$SCRIPT_DIR/logs/cron.log"
CRON_JOB="0 9,14,19 * * * $CLAUDE_BIN --dangerously-skip-permissions -p \"blog-automation 스킬을 실행해줘\" >> $LOG_FILE 2>&1"

echo ""
echo "  등록할 cron 작업:"
echo "  $CRON_JOB"
echo ""
read -p "cron에 등록하시겠습니까? [y/N] " do_cron
if [[ "$do_cron" =~ ^[Yy]$ ]]; then
    # 기존 blog-automation cron이 있으면 제거 후 추가
    (crontab -l 2>/dev/null | grep -v "blog-automation"; echo "$CRON_JOB") | crontab -
    echo "  → cron 등록 완료"
    crontab -l | grep -E "blog-automation|9,14,19"
else
    echo "  → cron 미등록. 수동 실행:"
    echo "    $CLAUDE_BIN --dangerously-skip-permissions -p \"blog-automation 스킬을 실행해줘\""
fi

echo ""
echo "=========================================="
echo "  설정 완료!"
echo ""
echo "  트렌드 수집 테스트:"
echo "    python scripts/get_trends.py"
echo ""
echo "  스킬 수동 실행:"
echo "    claude --dangerously-skip-permissions -p \"blog-automation 스킬을 실행해줘\""
echo ""
echo "  로그 확인:"
echo "    tail -f logs/cron.log"
echo "=========================================="
