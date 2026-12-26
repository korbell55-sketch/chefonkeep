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
