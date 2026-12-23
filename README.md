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
- **상품 카드**: 상품명 · 간단 설명 · `참고가`(2026-12 참고) · 판매처 배지(`쿠팡 추천` / `알리 K-Venue` / `테무 로컬`) · `[보러 가기 ↗]`(새 창, `rel="noopener sponsored nofollow"`).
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
  "store": "coupang",
  "badge": "쿠팡 추천",
  "emoji": "🧊",
  "keyword": "두부",
  "url": "https://www.coupang.com/np/search?q=%EB%91%90%EB%B6%80"
}
```

- `category`: `fresh` | `pantry` | `kitchen`
- `store`: `coupang` | `ali` | `temu`
- 파일을 고쳐 저장소에 커밋(또는 GitHub 웹에서 편집)만 하면 앱 재빌드 없이 다음 방문부터 반영됩니다. (`fetch(..., {cache:'no-store'})`)

## 제휴 링크 실시간 교체 — `data/links.json`

링크는 아래 우선순위로 정해집니다.

1. `links[상품 id]` — 제휴 단축 링크(최우선)
2. `searchTemplates[판매처]` — 판매처 공통 검색 URL 템플릿의 `{q}` 자리에 키워드 삽입
3. `products.json`의 `url` — 기본 검색 URL
4. 없으면 `#`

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
