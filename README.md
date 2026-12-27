# 쉐프온킵 (ChefOnKeep)

《냉장고쉐프》와 결을 맞춘 **파스텔톤 · 초간결 큐레이션 쇼핑몰** 정적 웹페이지입니다.
빌드 도구 없이 HTML/CSS/JS + JSON만으로 동작하며, GitHub Pages에 무료로 공개 배포합니다.

- 공개 주소: **https://korbell55-sketch.github.io/chefonkeep/**
- 앱에서 바로 검색: `https://korbell55-sketch.github.io/chefonkeep/?q=두부`
- 운영: 위테크온 (WeTechOn) · 문의: korbell55@gmail.com

## 파일 구조

```
chefonkeep/
├── index.html          # 화면 골격 (헤더 · 검색 · 탭 · 상품 그리드 · 푸터)
├── favicon.svg         # 민트 눈꽃 아이콘
├── assets/
│   ├── style.css       # 냉장고쉐프 v7 팔레트(크림·민트·피치·스카이·라벤더) · 반응형
│   └── app.js          # 데이터 로드 · 실시간 검색 · 카테고리 필터 · 링크 해석
├── data/
│   ├── products.json   # 상품 28종 (이름·설명·참고가·판매처 배지·검색 URL)
│   └── links.json      # 판매처 검색 URL 템플릿 + 상품별 제휴 단축 링크 덮어쓰기
├── build_data.py       # products.json / links.json 재생성 스크립트
├── e2e_test.py         # 로컬 HTTP + headless Chromium E2E 테스트
└── README.md
```

## 기능

- **카테고리 탭 4개**: `전체` / `🥬 신선·냉장`(10) / `🥜 가공·견과·간식`(10) / `🍽️ 주방·밀폐용기`(8)
- **실시간 검색**: 재료·상품명·설명·판매처를 입력하는 즉시 필터. 탭 개수도 검색 결과에 맞춰 갱신.
- **URL 쿼리 파라미터**: `?q=두부` (검색어), `?cat=fresh|pantry|kitchen` (카테고리). 《냉장고쉐프》 앱에서 `chefonkeep/?q=재료명`으로 바로 연결할 수 있습니다. 검색·탭을 바꾸면 주소도 `history.replaceState`로 함께 바뀝니다.
- **상품 카드**: 상품명 · 간단 설명 · `참고가`(2026-12 참고) · 판매처 배지(`알리 K-Venue` / `테무 로컬` / `토스쇼핑` / `G마켓`) · `[보러 가기 ↗]`(새 창, `rel="noopener sponsored nofollow"`).
- **반응형**: 모바일 1열 · 태블릿 2~3열 · PC 4열. 가로 스크롤 없음.
- **접근성**: 건너뛰기 링크, `aria-pressed` 탭, `aria-live` 결과 요약, 키보드 포커스 링, `prefers-reduced-motion`.
- **보안**: 외부 CDN 없음(시스템 폰트), 엄격한 CSP 메타, 데이터는 전부 `textContent`로만 렌더(HTML 주입 차단), 링크는 `http(s)`만 허용.

## 상품·가격 바꾸기 — `data/products.json`

```json
{
  "id": "tofu",
  "name": "두부",
  "desc": "찌개·부침 겸용 1모, 소비기한이 짧아 자주 사는 신선식품",
  "price": "1,000~2,500원",
  "priceNote": "2026-12 참고",
  "category": "fresh",
  "store": "toss",
  "badge": "토스쇼핑",
  "emoji": "🧊",
  "keyword": "두부",
  "url": "https://toss.shopping/_m/FMzyjRXm"
}
```

- `category`: `fresh` | `pantry` | `kitchen`
- `store`: `ali` | `temu` | `toss` | `gmarket` (예비용으로 `coupang` 정의도 남아 있음)
- 파일을 고쳐 저장소에 커밋(또는 GitHub 웹에서 편집)만 하면 앱 재빌드 없이 다음 방문부터 반영됩니다. (`fetch(..., {cache:'no-store'})`)

## 제휴 링크 실시간 교체 — `data/links.json`

링크는 아래 우선순위로 정해집니다.

1. `links[상품 id]` — 제휴 단축 링크(최우선)
2. `searchTemplates[판매처]` — 판매처 공통 검색 URL 템플릿의 `{q}` 자리에 키워드 삽입
3. `products.json`의 `url` — 기본 검색 URL
4. 없으면 `#`

### 제휴 링크 연결 현황 (2026-12-24 기준 · 28종 전부 실제 발급 링크 연결)

| 플랫폼 | 대상 상품 | 링크 형태 | 비고 |
|---|---|---|---|
| 알리익스프레스 어필리에이트(포털스) | 알리 상품 5종 (올리브유·파스타면·아몬드·실리콘 밀폐용기·계량컵) | `s.click.aliexpress.com/e/…` | 트래킹 ID `chefonkeep` · 검색 URL을 Link Generator로 변환 |
| 테무 제휴 | 테무 상품 5종 (빨강땅콩·냉장고 정리함·실리콘 냉동 트레이·밀폐 양념통·주방 수납 바구니) | `temu.to/k/…` | 제휴 대시보드 인기 상품의 상품별 공유 링크(웹에서만 사용, 앱 내 삽입 금지) · 제휴 트래픽 인증은 미완료 |
| 토스쇼핑 쉐어링크 | 계란·두부·우유·돼지고기·라면·지퍼백 6종 | `toss.shopping/_m/…` | 크리에이터 `쉐프온킵` · 상품별 링크, 기본 5% |
| 링크프라이스 G마켓 딥링크 | 대파·양파·쌈채소·시금치·우삼겹·깻잎·하루견과 100봉·통조림 참치·된장·고춧가루·참기름·키친타월 12종 | `bestmore.net/click.php?m=gmarket&a=A100712946…` | G마켓 자동 승인(승인완료) · 검색 결과 URL 딥링크, 커미션 최대 0.6% |

- 연결 현황·상품별 판매처·보류 중인 플랫폼은 `data/links.json`의 `meta.affiliate`·`details`에 함께 기록되어 있습니다.
- **미연결/보류**: 쿠팡 파트너스(로그인 일시 차단으로 미가입 → 풀리면 링크 교체 예정), G마켓 큐레이터(대시보드 접속 불가). 링크프라이스에서 옥션·롯데온도 자동 승인으로 승인완료 처리되었으나 현재 링크는 사용하지 않습니다.

```json
{
  "searchTemplates": {
    "coupang": "https://www.coupang.com/np/search?q={q}",
    "ali": "https://ko.aliexpress.com/w/wholesale-{q}.html",
    "temu": "https://www.temu.com/kr/search_result.html?search_key={q}"
  },
  "links": {
    "tofu": "https://link.coupang.com/a/2AbCd"
  }
}
```

- 쿠팡 파트너스 단축 링크가 나오면 해당 상품 id에 URL만 넣으면 끝입니다. (예: `"links": { "tofu": "https://link.coupang.com/a/xxxx" }`)
- 쿠팡 파트너스 `lptag`를 검색 URL 전체에 붙이려면 `searchTemplates.coupang`을 `https://www.coupang.com/np/search?q={q}&lptag=AF...`처럼 고치면 18개 쿠팡 상품에 한 번에 적용됩니다.
- 알리익스프레스·테무 링크도 같은 방식(`links[id]` 또는 `searchTemplates.<store>`)으로 교체합니다.
- JSON 문법(쉼표·따옴표)만 맞으면 되고, 수정 후 새로고침하면 바로 반영됩니다.

## 로컬 미리보기

```bash
cd work/chefonkeep
python3 -m http.server 8080
# 브라우저에서 http://127.0.0.1:8080/?q=두부
```

## 테스트

```bash
python3 work/chefonkeep/e2e_test.py
```

- 로컬 HTTP 서버 + headless Chromium(Playwright)으로 카테고리 필터, 실시간 검색, `?q=두부` 쿼리 파라미터, 링크 우선순위(링크 덮어쓰기·템플릿 변경·links.json 없음 폴백), 콘솔 에러 0, 외부 요청 0, 가로 넘침 0, 반응형(모바일·태블릿·PC)을 검증합니다.
- 스크린샷: `browser/chefonkeep-desktop.png`, `browser/chefonkeep-mobile.png` (+ `work/chefonkeep/shots/`에 전체 페이지·태블릿·검색 화면 사본)

## SEO·검색엔진 등록

- `index.html` `<head>`: 검색 친화적 `<title>`·`description`·`keywords`, `canonical`, Open Graph(`og:title/description/url/type/image`), Twitter Card(`summary_large_image`), `google-site-verification` 메타, JSON-LD 2블록(`WebSite` + `SearchAction` 대상 `?q={search_term_string}`, 추천 상품 28종 `ItemList`).
- `assets/og-image.png`: 1200×630 OG 이미지(`make_og.py`로 생성).
- `robots.txt`: `Allow: /` + `Sitemap: https://korbell55-sketch.github.io/chefonkeep/sitemap.xml`
- `sitemap.xml`: 홈 + 카테고리 3종(`?cat=fresh` / `?cat=pantry` / `?cat=kitchen`)
- `google6cd08f61aba7bcab.html`: Google Search Console 소유권 확인 파일(HTML 파일 방식). 메타태그 방식도 함께 넣어 두었습니다.
- `app.js`: 카테고리 페이지(`?cat=`)는 자기 주소를, 검색(`?q=`)은 홈 주소를 canonical로 유지합니다.
- 재생성: `python3 make_og.py` (OG 이미지) · `python3 e2e_test.py` (E2E + SEO 점검)

## 배포

- 저장소: `korbell55-sketch/chefonkeep` (공개) · GitHub Pages `main` 브랜치 `/` (root)
- 정적 파일만 올립니다. 서버·빌드·비밀값 없음.


## 日本語版 `/jp/` (2026-12-25 추가)

- 공개 주소: **https://korbell55-sketch.github.io/chefonkeep/jp/** · 앱에서 검색: `.../jp/?q=豆腐`
- 구조는 한국판과 동일한 파스텔 큐레이션 쇼핑몰(헤더·검색·탭 4개·상품 카드 28종·푸터)이며, 일본어 문구·엔화 参考価格(2026年12月 参考)·AliExpress 배지로 표시합니다.
- 파일: `jp/index.html`, `jp/app.js`, `data/products-ja.json`(28종), `data/links-ja.json`
  - `jp/index.html` 은 `../assets/style.css`(공통 스타일)와 `../favicon.svg`, `./app.js` 를 씁니다. `jp/app.js` 는 `../data/products-ja.json`·`../data/links-ja.json` 을 읽습니다.
  - 재생성: `python3 work/chefonkeep/build_jp.py` (products-ja/links-ja/jp/app.js) — `jp/index.html` 은 직접 편집합니다.
- 링크: `links-ja.json` 의 `links[상품id]` — **AliExpress Portals 승인 트래킹 링크 5종**(olive-oil·pasta·almond·silicone-container·measuring-cup, Tracking ID `chefonkeep`)이 우선 적용되고, 나머지 23종은 `searchTemplates.ali`(`https://ja.aliexpress.com/w/wholesale-{q}.html`)로 연결됩니다.
- **추후 교체**: 楽天市場·Amazon.co.jp·Qoo10 등이 열리면 `data/links-ja.json` 의 `links[상품id]` 에 URL을 넣거나 `searchTemplates` 에 판매처를 추가하고 `products-ja.json` 의 `store`/`badge`만 바꾸면 앱 재빌드 없이 반영됩니다.
- 문의 `korbell55@gmail.com` · 제휴 고지(アフィリエイト広告) 푸터 포함 · ko↔ja `hreflang`·`sitemap.xml` `/jp/` 추가 · 한국판 헤더에 `日本語版` 링크 추가.
- 테스트: `python3 work/chefonkeep/e2e_jp_test.py` → **31 PASS / 0 FAIL** (jp 28종·링크 우선순위 5+23·검색/탭/빈결과·모바일·콘솔 0·외부요청 0·ko 회귀)

## 2026-12-25 업데이트 — G마켓 딥링크 수정 + /jp/ 아마존 재팬 연결

- 한국판 `data/links.json`: 링크프라이스 G마켓 12종의 `tu` 대상을 DNS 오류가 나던 `search.gmarket.co.kr/search?keyword=`에서 실제 검색 페이지 **`https://www.gmarket.co.kr/n/search?keyword=`** 로 교체(브라우저에서 bestmore.net → link.gmarket.co.kr → G마켓 검색결과 확인).
- `/jp/`: 간편식·주방·정리용품 18종을 **Amazon.co.jp アソシエイト (Associate ID `chefonkeep-22`)** `https://www.amazon.co.jp/dp/{ASIN}?tag=chefonkeep-22` 로 연결, 신선 10종은 `ja.aliexpress.com` 검색 템플릿 유지. 기존 AliExpress 승인 5종 링크는 `meta.affiliate.aliexpressApprovedLinks`에 보관.
- `/jp/` 고지: 상단 `当ページはアフィリエイト広告（PR）を含みます…` + 카드 배지 `PR · …` + 푸터 Amazon 필수 고지·가격 변동 안내. Amazon 18종은 수동 가격 대신 `Amazon.co.jpで確認`.

## 2026-12-26 업데이트 — 푸터 정리 + 한·일 개인정보처리방침

- 한국판 `index.html` 푸터: 아직 가입하지 않은 `쿠팡 파트너스` 문구를 빼고, 실제 연결된 4곳(알리익스프레스 어필리에이트·테무·토스쇼핑 쉐어링크·G마켓(링크프라이스)) 기준으로 수정. 푸터에 **개인정보처리방침**(`./privacy-fridge-chef.html`) 링크 추가.
- `/jp/index.html` 푸터: **プライバシーポリシー**(`./privacy-fridge-chef.html`) 링크 추가.
- `/jp/privacy-fridge-chef.html` 신설: 한국어 `privacy-fridge-chef.html`의 일본어판(문의 `korbell55@gmail.com`, 시행일 2026年12月24日). 한국어판과 `hreflang`(ko↔ja)으로 서로 연결, `sitemap.xml`에도 추가.
- `e2e_test.py`: 바뀐 푸터 문구·개인정보처리방침 링크·한·일 방침 페이지 검증을 추가하고, 그동안 사이트 구조와 어긋났던 정적 점검 4건(외부 링크 예외·sitemap loc 수·모바일 헤더 칩 선택자 등)을 현재 구조에 맞게 갱신 → **240 PASS / 0 FAIL**. `e2e_jp_test.py` → **39 PASS / 0 FAIL**.

## 2026-12-26 업데이트 — GA4 유입·클릭 추적 (`assets/track.js`)

- **GA4**: 속성 `쉐프온킵 (ChefOnKeep)` · 웹 스트림 `쉐프온킵 웹 (ChefOnKeep Web)` (`https://korbell55-sketch.github.io/chefonkeep/`) · 측정 ID **`G-MF7DFGFS0F`**.
- `assets/track.js`(자체 호스팅): gtag.js를 불러 GA4를 켜고, 유입 UTM이 있으면 **`utm_landing`** 이벤트(`utm_source`·`utm_medium`·`utm_campaign`·`language`·`device_type`·`page_location`)를 보냅니다. 제휴 링크(`a.card-link`)를 누르면 **`affiliate_click`** 이벤트를 보냅니다 — `item_name`, `item_id`, `category`(fresh/pantry/kitchen), `network`(aliexpress·temu·toss_shop·gmarket·amazon_jp), `language`(ko/ja), `device_type`(mobile/desktop), `page_path`, `link_url`, `link_source`.
- **페이지 뷰는 1회만**: GA4 향상된 측정의 페이지 로드 `page_view`가 보내고, `app.js`가 주소를 다시 쓸 때 UTM 파라미터(`utm_source`·`utm_medium`·`utm_campaign`·`utm_term`·`utm_content`·`utm_id`·`gclid`·`fbclid`)를 유지하므로 그 `page_view`의 `page_location`에 UTM이 실립니다. (`track.js`는 수동 `page_view`를 보내지 않습니다.) GA4 스트림의 향상된 측정에서 "브라우저 방문 기록 이벤트를 토대로 한 페이지 변경사항"은 꺼 두었습니다(검색어 입력마다 `page_view`가 생기지 않게).
- `index.html`·`jp/index.html`: `<script src="…/assets/track.js" defer>`를 `app.js`보다 먼저 추가, CSP에 `script-src https://www.googletagmanager.com`, `connect-src https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com`, `img-src https://*.google-analytics.com https://www.googletagmanager.com` 허용.
- 한·일 개인정보처리방침 6항에 《쉐프온킵》 웹페이지의 Google Analytics(GA4) 방문 통계·쿠키(`_ga`) 사용 고지와 거부 방법을 추가.
- 유입 링크 예: `https://korbell55-sketch.github.io/chefonkeep/?utm_source=instagram&utm_medium=bio`, `…?utm_source=tiktok&utm_medium=bio` (인스타 `@dohyeon2272`·틱톡 `@radeon20` 프로필 소개란에 등록).
- `e2e_test.py` → **282 PASS / 0 FAIL** (추적 30건 추가, GA 요청은 스텁으로 대체), `e2e_jp_test.py` → **45 PASS / 0 FAIL**. 배포 후 `live_tracking_check.py`로 실사이트에서 gtag.js 로드·`/g/collect` 전송(204) 확인.

## 2026-12-28 업데이트 — UI 미세 모션 + 자동 전수 검사 (`verify_all.py`)

깃허브 트렌딩 실전 노하우(`Transitions.dev` · `OpenUI` · `UI/UX Pro Max` · `OpenCodeReview` 방식)를 한·일 사이트에 적용했습니다. 기존 기능(28종 제휴 링크·`track.js` GA4 `G-MF7DFGFS0F`·한·일 개인정보처리방침·제휴 고지)은 그대로이며, `e2e_test.py` **307 PASS / 0 FAIL**, `e2e_jp_test.py` **48 PASS / 0 FAIL**, `verify_all.py` **107 PASS / 0 FAIL**(로컬)로 확인했습니다.

### 1) UI 미세 모션 (한·일 공통 — `assets/style.css` + `assets/app.js` · `jp/app.js`)
- **부드러운 숫자 카운터 전환**: 카테고리 탭·검색으로 결과가 바뀔 때 결과 요약 숫자(`전체 상품 28개`의 `28`)와 탭 개수가 0.38초 `easeOutCubic`으로 세어지며 전환됩니다. 중간 프레임은 목표값에 먼저 닿지 않도록 반올림 방향을 고정해 요약과 탭 개수가 항상 같은 프레임에 최종값에 도달합니다. 첫 로딩(데이터 첫 렌더)은 애니메이션 없이 즉시 최종값을 표시하고, 전환 중에는 `.is-bump` 팝(`@keyframes countPop`)이 붙습니다.
- **카드 스태거 진입**: 목록이 실제로 바뀐 렌더(로딩·탭 전환·검색)에서만 카드가 `cardIn`(0.42초 감속·`translateY(12px)→0`)으로 26ms 간격 스태거 등장(`.card:nth-child(1..12)`, 13번째부터 동일 지연). 같은 목록을 다시 그리는 렌더는 `.product-grid.no-enter`로 재진입 애니메이션을 생략해 깜빡임을 막습니다. 크기(`scale`)는 바꾸지 않아 터치 영역·레이아웃에 영향 없습니다.
- **터치/호버 마이크로 인터랙션**: 스프링 곡선 `--ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1)`으로 카드 호버 시 `translateY(-4px) scale(1.012)` + 그림자 상승 + 이모지 살짝 기울며 확대, 카드 누름(`:active`) 시 `scale(0.985)`로 쫀득하게 눌림. `[보러 가기 ↗]` 버튼은 호버 시 살짝 떠오르고 화살표가 ↗ 대각선으로 미끄러지며, 누르면 `scale(0.97)`로 눌립니다. 터치 기기(`@media (hover: none)`)는 호버 없이 누름 순간 축소 피드백만 사용합니다.
- **배지·가격 계층 시인성**: 가격 `.price-value`를 1.02rem·굵기 800·더 진한 잉크색(`--ink-strong #1E293B`)으로 올리고 `참고가` 라벨·`2026-12 참고` 주석은 한 단계 물러나게 정리했습니다. 배지는 0.72rem + 내부 링 화이트 링·미세 그림자로 카드 이모지·이름과 계층이 분명해졌습니다.
- **`prefers-reduced-motion` 존중**: CSS에서 카드 진입·카운터 팝 애니메이션을 끄고 지연을 0으로, JS 카운터도 `matchMedia('(prefers-reduced-motion: reduce)')`면 즉시 최종값으로 전환합니다.
- CSP(`style-src 'self'`)를 깨지 않도록 인라인 `style` 속성을 쓰지 않았습니다(스태거는 `nth-child` CSS, 카운터는 `textContent`·클래스 토글만 사용).

### 2) '스크립트 + AI 분업' 자동 전수 검사 — `verify_all.py`

```bash
python3 work/chefonkeep/verify_all.py          # 배포 전: 로컬 파일 + 내장 HTTP 서버 검사 → verify_all_local.log/.json
python3 work/chefonkeep/verify_all.py --live   # 배포 후: GitHub Pages 라이브 URL 검사 → verify_all_live.log/.json
```

- **1. 한국어 제휴 링크 28종**: 상품 28종·id 고유·카테고리 10/10/8, `links.json` 28개 누락/추가 0, 빈 값·`#` 없음, 중복 0, 판매처별 형식(알리 `s.click.aliexpress.com/e/…` 5 · 테무 `temu.to/k/…` 5 · 토스쇼핑 `toss.shopping/_m/…` 6 · G마켓 `bestmore.net/click.php?…A100712946…tu=…gmarket.co.kr/n/search?keyword=` 12), 앱 링크 해석 28/28, `details`·연결 플랫폼 4곳.
- **2. 일본어 제휴 링크 28종**: Amazon.co.jp 18종 `https://www.amazon.co.jp/dp/{ASIN 10자}?tag=chefonkeep-22`(ASIN 18개 고유), AliExpress 10종 `ja.aliexpress.com/w/wholesale-{q}.html` 템플릿 해석, 링크 해석 28/28(override 18 + template 10), 승인 5종 링크 보관.
- **3. HTTP 200**: 한국어·일본어 홈, 개인정보처리방침 한·일, style/app/track/jp app, 데이터 JSON 4종, favicon·og-image·sitemap(7 URL)·robots·Google 확인 파일.
- **4. GA4**: `G-MF7DFGFS0F`, `gtag/js?id=`, `affiliate_click`·`utm_landing` 파라미터, 수동 `page_view` 미전송, 한·일 로드 순서·CSP 허용, 방침 고지.
- **5. 금지 문구 부재**: 모든 HTML에서 `쿠팡 파트너스`·`쿠팡`·`coupang`·`미가입`·`준비 중` 등 0건, 푸터에 쿠팡 없음·연결 4곳만 고지, 어떤 링크에도 `coupang.com` 없음, `store=coupang` 0건, placeholder/예시 URL 없음.
- **6. 기존 기능 보존**: 푸터 제휴 고지 2종, 개인정보처리방침 링크, 문의·운영자, hreflang, 검색·탭·빈 상태·로드 에러 DOM, 인라인 스크립트/`style` 속성 없음, JSON-LD ItemList 28종 순서, 일본어 고지·Amazonアソシエイト·한국어판 링크.
- **7. 모션·접근성**: `@keyframes cardIn`·스태거 `nth-child`·`countPop`·`--ease-spring`·hover/active/`(hover: none)`·`no-enter`·`prefers-reduced-motion`(CSS·JS)·rAF 카운터·첫 렌더 즉시 표시·최종값 스냅·`innerHTML` 미사용.
- **8. 데이터 무결성**: 한·일 상품 id 집합 동일, 필수 필드, 외부 CDN/`@import` 없음.
- `e2e_test.py`에는 `test_motion` 25건(카운터 중간값 경유·스태거 지연·호버/액티브 변형·가격/배지 시인성·reduced-motion 즉시 전환 등), `e2e_jp_test.py`에는 일본어 카운터·`cardIn` 검사 3건을 추가했습니다.
