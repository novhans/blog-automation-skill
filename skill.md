# blog-automation 스킬

블로그 포스트를 완전 자동화로 생성하고 Tistory 및 네이버 블로그에 발행합니다.

**집중 카테고리 (CPC 높은 순):**
금융/재테크, 부동산, 건강/의료, 육아, 생활/절약, AI/테크

## 트리거

- "blog-automation 스킬 실행해줘"
- "블로그 포스트 자동 생성"
- "블로그 자동화 실행"

## 설치

```bash
# 스킬 디렉토리로 이동
SKILL_DIR=~/.claude/skills/blog-automation

# 초기 설정 실행
cd $SKILL_DIR && bash setup.sh

# config.yaml 생성 (최초 1회)
cp config.yaml.example config.yaml
# → config.yaml에 API 키 입력
```

## 전제 조건

- `~/.claude/skills/blog-automation/config.yaml`에 API 키 설정 완료
- `bash ~/.claude/skills/blog-automation/setup.sh` 실행 완료
- Tistory OAuth 인증 완료 (`access_token` 설정됨)

---

## 실행 단계

### Step 1: 트렌드 수집 및 키워드 결정

```bash
cd ~/.claude/skills/blog-automation
python scripts/get_trends.py
```

결과 JSON의 `mode` 값에 따라 다르게 처리한다:

---

#### mode = "keyword" (SerpAPI에서 카테고리 키워드 발견)

`keyword` 필드를 그대로 사용한다.

```json
{
  "mode": "keyword",
  "keyword": "ISA 계좌 개설 방법",
  "category": "금융/재테크",
  "search_volume": 8000
}
```

→ **`keyword` 값을 포스트 주제로 확정**

---

#### mode = "category_fallback" (SerpAPI에 카테고리 키워드 없음)

`category`와 `category_trends`를 참고하여 Claude가 주제를 직접 선정한다.

```json
{
  "mode": "category_fallback",
  "category": "건강/의료",
  "category_trends": {
    "건강/의료": 1.0,
    "생활/절약": 0.78,
    "육아": 0.73
  }
}
```

→ **아래 규칙으로 주제 선정:**

1. `category` (오늘 가장 트렌딩 카테고리) 내에서 주제 선정
2. 최근 사회적 이슈 또는 계절성 관련 정보성 주제 선택
3. 검색 의도가 명확한 "방법/비교/추천/주의사항" 형식의 키워드 구성

**카테고리별 주제 선정 예시:**

| 카테고리 | 좋은 주제 예시 |
|----------|---------------|
| 금융/재테크 | "2026년 ISA 계좌 한도 변경 총정리", "월급쟁이 재테크 시작하는 법" |
| 부동산 | "전세 계약 시 필수 확인사항 7가지", "2026 청약 가점 계산 방법" |
| 건강/의료 | "건강검진 항목별 의미와 정상 수치", "봄철 알레르기 예방법" |
| 육아 | "신생아 수면 교육 시작 시기", "어린이집 적응 기간 줄이는 팁" |
| 생활/절약 | "통신비 절약하는 알뜰폰 요금제 비교", "정부지원금 놓치지 않는 법" |
| AI/테크 | "챗GPT 무료 vs 유료 차이 총정리", "갤럭시 AI 기능 활용법" |

---

### Step 2: SEO 최적화 콘텐츠 생성

확정된 키워드(또는 선정한 주제)로 포스트를 작성한다.

**제목 전략** (클릭율 최대화):
- `숫자 + 키워드`: "건강검진 항목 7가지 완전 정리"
- `키워드 + 방법/비교/추천`: "전세 계약 전 필수 확인사항"
- `키워드 + 질문형`: "ISA 계좌, 지금 개설해도 될까?"
- 절대 피할 것: 뻔한 제목, 스팸성 과장 표현

**본문 구조** (1500~2000자, HTML):

```html
<h2>도입: 독자가 공감할 상황/질문 (3~4문장)</h2>
<p>이 글을 통해 [키워드]에 대해 정확히 알 수 있습니다.</p>

<h2>핵심 요약</h2>
<ul>
  <li>포인트 1</li>
  <li>포인트 2</li>
  <li>포인트 3</li>
</ul>

<h2>상세 설명 1: 첫 번째 핵심</h2>
<p>구어체, 자연스럽게. 키워드 1~2회 자연 삽입.</p>

<h2>상세 설명 2: 두 번째 핵심</h2>
<p>...</p>

<h2>상세 설명 3: 세 번째 핵심</h2>
<p>...</p>

<h2>마무리: 요약 + 독자 행동 유도</h2>
<p>오늘 바로 실천할 수 있는 한 가지 팁으로 마무리.</p>
```

**태그** (7~10개): 키워드, 카테고리명, 관련 검색어, 연도(2026)

---

### Step 3: 썸네일 이미지 생성

`document-skills:canvas-design` 스킬을 호출한다.

```
1200x630px PNG 썸네일을 만들어주세요.

제목: [포스트 제목]
카테고리: [금융/재테크 | 건강/의료 | 등]
디자인:
- 카테고리별 색상 테마:
    금융/재테크 → 진한 파랑/네이비
    부동산      → 초록/에메랄드
    건강/의료   → 민트/청록
    육아        → 파스텔 노랑/핑크
    생활/절약   → 오렌지/따뜻한 톤
    AI/테크     → 보라/다크 그라디언트
- 제목 텍스트: 크고 굵게, 2줄 이내
- 깔끔하고 신뢰감 있는 디자인

저장 경로: ~/.claude/skills/blog-automation/images/[YYYYMMDD_키워드].png
```

---

### Step 4: 발행

#### Tistory

```bash
cd ~/.claude/skills/blog-automation
python scripts/post_tistory.py post \
  --title "[제목]" \
  --content "[HTML 본문]" \
  --tags "[태그1,태그2,태그3]" \
  --image "images/[파일명].png" \
  --reserve-hours 2
```

#### 네이버 블로그

```bash
python scripts/post_naver.py \
  --title "[제목]" \
  --content "[본문 텍스트]" \
  --tags "[태그1,태그2,태그3]" \
  --image "images/[파일명].png" \
  --reserve-hours 2
```

---

### Step 5: 발행 기록 저장

```bash
python scripts/save_history.py add \
  --keyword "[키워드]" \
  --title "[제목]" \
  --tistory-url "[URL]" \
  --naver-url "[URL]" \
  --platform both
```

---

## 오류 처리

| 상황 | 대응 |
|------|------|
| `get_trends.py` 실패 | `category_fallback` 직접 실행 — 금융/재테크 카테고리로 주제 선정 |
| Tistory 토큰 만료 | `python scripts/post_tistory.py auth` 안내 |
| 네이버 로그인 실패 | `NAVER_ID`, `NAVER_PW` 환경변수 확인 안내 |
| 이미지 생성 실패 | 이미지 없이 텍스트만으로 발행 진행 |

---

## 완료 보고

```
✅ 블로그 포스트 자동 발행 완료

📌 키워드: [키워드]
📂 카테고리: [카테고리]
📝 제목: [제목]
🕐 예약 발행: [시간]
🔍 키워드 출처: keyword / category_fallback

🔗 Tistory: [URL 또는 실패 사유]
🔗 네이버:  [URL 또는 실패 사유]

📊 오늘 발행: [횟수]/3
```
