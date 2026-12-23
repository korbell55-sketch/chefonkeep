#!/usr/bin/env python3
"""쉐프온킵 (ChefOnKeep) E2E 테스트
- 로컬 HTTP 서버 + headless Chromium(Playwright)
- 카테고리 필터, 실시간 검색, ?q=두부 쿼리 파라미터, 링크 우선순위(links.json),
  콘솔 에러 0, 외부 요청 0, 반응형(모바일/태블릿/PC) 가로 넘침 0, 스크린샷
"""
import json
import os
import re
import sys
import threading
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault(
    "LD_LIBRARY_PATH",
    "/workspace/work/pw-libs/usr/lib/x86_64-linux-gnu:/workspace/work/pw-libs/lib/x86_64-linux-gnu",
)
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = "/workspace/work/chefonkeep"
SHOTS = os.path.join(ROOT, "shots")
BROWSER_DIR = "/workspace/browser"
CHROME = "/workspace/work/pw-chrome/chrome-headless-shell-linux64/chrome-headless-shell"
LOG_OUT = os.path.join(ROOT, "e2e_chefonkeep.log")
RESULTS_OUT = os.path.join(ROOT, "e2e_chefonkeep_results.json")

LEGAL_1 = "이 페이지는 쿠팡 파트너스·제휴 마케팅 활동의 일환으로, 링크를 통한 구매 시 일정액의 수수료를 제공받을 수 있습니다."
LEGAL_2 = "표시 가격은 참고용이며 실제 가격·배송비는 각 쇼핑몰에서 확인하세요."


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def log_message(self, *args):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]
BASE = f"http://127.0.0.1:{PORT}"

results = []


def check(name, cond, detail=""):
    ok = bool(cond)
    results.append({"name": name, "ok": ok, "detail": "" if ok else str(detail)})
    line = ("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if (detail and not ok) else "")
    print(line, flush=True)
    return ok


def norm(text):
    return re.sub(r"\s+", " ", text or "").strip()


def attach(ctx, errors, external):
    def route_handler(route):
        url = route.request.url
        if url.startswith(BASE) or url.startswith("data:") or url.startswith("about:"):
            route.continue_()
        else:
            external.append(url)
            route.abort()

    ctx.route("**/*", route_handler)


def new_page(browser, viewport=None, is_mobile=False, dsf=1, links_stub=None, products_stub=None, links_status=200, products_status=200):
    kw = {}
    if viewport:
        kw["viewport"] = {"width": viewport[0], "height": viewport[1]}
    if is_mobile:
        kw.update({"device_scale_factor": dsf, "is_mobile": True, "has_touch": True})
    ctx = browser.new_context(**kw)
    errors, external = [], []
    attach(ctx, errors, external)
    if links_stub is not None or links_status != 200:
        if links_stub is not None:
            body = json.dumps(links_stub, ensure_ascii=False)
            ctx.route("**/data/links.json", lambda r: r.fulfill(status=200, content_type="application/json; charset=utf-8", body=body))
        else:
            ctx.route("**/data/links.json", lambda r: r.fulfill(status=links_status, body="not found"))
    if products_stub is not None:
        body = json.dumps(products_stub, ensure_ascii=False)
        ctx.route("**/data/products.json", lambda r: r.fulfill(status=200, content_type="application/json; charset=utf-8", body=body))
    elif products_status != 200:
        ctx.route("**/data/products.json", lambda r: r.fulfill(status=products_status, body="not found"))
    page = ctx.new_page()
    page.on("console", lambda m: errors.append((m.type, m.text[:300])) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(("pageerror", str(e)[:300])))
    return ctx, page, errors, external


def wait_cards_loaded(page):
    page.wait_for_function("document.getElementById('resultSummary').textContent !== '상품을 불러오는 중…'")


def wait_summary(page, text):
    page.wait_for_function("t => document.getElementById('resultSummary').textContent === t", arg=text)


def card_count(page):
    return page.locator("#products .card").count()


def card_names(page):
    return page.locator("#products .card .card-name").all_inner_texts()


def tab_texts(page):
    return page.locator(".tab").evaluate_all("els => els.map(e => e.textContent.replace(/\\s+/g, ' ').trim())")


def url_search(page):
    return urllib.parse.unquote(page.evaluate("location.search"))


def test_static_files():
    print("\n== 0. 정적 파일 점검 ==")
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    css = open(os.path.join(ROOT, "assets", "style.css"), encoding="utf-8").read()
    js = open(os.path.join(ROOT, "assets", "app.js"), encoding="utf-8").read()
    products = json.load(open(os.path.join(ROOT, "data", "products.json"), encoding="utf-8"))
    links = json.load(open(os.path.join(ROOT, "data", "links.json"), encoding="utf-8"))

    check("products.json: 상품 28종", len(products["products"]) == 28, len(products["products"]))
    cats = [p["category"] for p in products["products"]]
    check("products.json: 카테고리 분포 10/10/8", (cats.count("fresh"), cats.count("pantry"), cats.count("kitchen")) == (10, 10, 8), cats)
    check("products.json: id 중복 없음", len({p["id"] for p in products["products"]}) == 28)
    stores = [p["store"] for p in products["products"]]
    check("products.json: 판매처 3종(쿠팡·알리·테무)", set(stores) == {"coupang", "ali", "temu"}, set(stores))
    badges = {p["badge"] for p in products["products"]}
    check("products.json: 배지 3종", badges == {"쿠팡 추천", "알리 K-Venue", "테무 로컬"}, badges)
    bad = [p["id"] for p in products["products"] if not (p.get("name") and p.get("desc") and p.get("price") and p.get("priceNote") == "2026-12 참고" and p.get("url", "").startswith("https://"))]
    check("products.json: 모든 상품 필수 필드·참고가·https URL", not bad, bad)
    check("links.json: 검색 템플릿 3종", set(links["searchTemplates"]) == {"coupang", "ali", "temu"}, links["searchTemplates"].keys())
    check("links.json: links 초기값 비어 있음", links["links"] == {}, links["links"])

    check("index.html: 푸터 법적 문구 1", LEGAL_1 in html)
    check("index.html: 푸터 법적 문구 2", LEGAL_2 in html)
    check("index.html: 운영자 위테크온 (WeTechOn)", "위테크온 (WeTechOn)" in html)
    check("index.html: 문의 메일 링크", 'href="mailto:korbell55@gmail.com"' in html and "korbell55@gmail.com" in html)
    check("index.html: 뷰포트 메타", 'name="viewport"' in html)
    check("index.html: lang=ko", '<html lang="ko">' in html)
    check("index.html: CSP 메타", "Content-Security-Policy" in html)
    check("index.html: 인라인 스크립트 없음", "script:not([src])" not in html and "<script>" not in html)
    check("index.html: 외부 CDN 없음", not re.search(r'(?:src|href)="https?://', html), re.findall(r'(?:src|href)="https?://[^"]+', html))
    check("style.css: 외부 URL 없음", "url(http" not in css and "@import" not in css)
    check("app.js: innerHTML 미사용", "innerHTML" not in js and "insertAdjacentHTML" not in js)
    check("app.js: ?q 쿼리 파라미터 지원", "URLSearchParams(location.search)" in js and "params.get('q')" in js)


def test_desktop(browser):
    print("\n== 1. 데스크톱 1440×900 ==")
    ctx, page, errors, external = new_page(browser, viewport=(1440, 900))
    page.goto(BASE + "/", wait_until="load")
    wait_cards_loaded(page)

    check("페이지 제목", "쉐프온킵 (ChefOnKeep)" in page.title(), page.title())
    check("브랜드명", norm(page.inner_text(".brand-name")) == "쉐프온킵")
    check("브랜드 부제", "ChefOnKeep" in norm(page.inner_text(".brand-sub")))
    check("헤더 칩", "냉장고쉐프 추천 목록" in norm(page.inner_text(".header-chip")))
    check("히어로 타이틀", norm(page.inner_text("#heroTitle")) == "냉장고에 필요한 것만, 한 번에", page.inner_text("#heroTitle"))
    check("히어로 설명 2026-12 참고", "2026-12 참고" in norm(page.inner_text(".hero-desc")))
    check("검색창 placeholder", "예: 두부" in page.get_attribute("#searchInput", "placeholder"))
    check("초기 카드 28개", card_count(page) == 28, card_count(page))
    check("초기 요약 '전체 상품 28개'", norm(page.inner_text("#resultSummary")) == "전체 상품 28개", page.inner_text("#resultSummary"))
    check("탭 4개 + 개수(28/10/10/8)", tab_texts(page) == ["전체 28", "🥬 신선·냉장 10", "🥜 가공·견과·간식 10", "🍽️ 주방·밀폐용기 8"], tab_texts(page))

    cats = page.locator("#products .card").evaluate_all("els => els.map(e => e.dataset.category)")
    check("카드 카테고리 분포", (cats.count("fresh"), cats.count("pantry"), cats.count("kitchen")) == (10, 10, 8), cats)

    badges = page.locator("#products .card .badge").all_inner_texts()
    check("배지: 쿠팡 추천 18", badges.count("쿠팡 추천") == 18, badges.count("쿠팡 추천"))
    check("배지: 알리 K-Venue 5", badges.count("알리 K-Venue") == 5, badges.count("알리 K-Venue"))
    check("배지: 테무 로컬 5", badges.count("테무 로컬") == 5, badges.count("테무 로컬"))

    first = page.locator("#products .card").first
    check("첫 카드: 계란", first.locator(".card-name").inner_text() == "계란")
    check("첫 카드: 설명", "대란 30구" in first.locator(".card-desc").inner_text())
    check("첫 카드: 참고가 라벨", first.locator(".price-label").inner_text() == "참고가")
    check("첫 카드: 가격대", first.locator(".price-value").inner_text() == "6,000~9,000원", first.locator(".price-value").inner_text())
    check("첫 카드: 2026-12 참고", first.locator(".price-note").inner_text() == "2026-12 참고")
    check("첫 카드: 배지 쿠팡 추천", first.locator(".badge").inner_text() == "쿠팡 추천")
    link = first.locator("a.card-link")
    check("첫 카드: 보러 가기 ↗", norm(link.inner_text()) == "보러 가기 ↗", link.inner_text())
    check("첫 카드: 쿠팡 검색 URL", link.get_attribute("href") == "https://www.coupang.com/np/search?q=%EA%B3%84%EB%9E%80%2030%EA%B5%AC", link.get_attribute("href"))
    check("첫 카드: 새 창 + noopener/sponsored", link.get_attribute("target") == "_blank" and "noopener" in (link.get_attribute("rel") or "") and "sponsored" in (link.get_attribute("rel") or ""), link.get_attribute("rel"))
    check("첫 카드: aria-label", link.get_attribute("aria-label") == "계란 보러 가기 (새 창)", link.get_attribute("aria-label"))

    all_links = page.locator("#products a.card-link").evaluate_all("els => els.map(a => ({href: a.href, target: a.target, rel: a.rel, text: a.textContent.replace(/\\s+/g,' ').trim(), id: a.dataset.productId}))")
    check("모든 카드에 http(s) 링크", all(l["href"].startswith("https://") for l in all_links))
    check("모든 링크 문구 '보러 가기 ↗'", all(l["text"] == "보러 가기 ↗" for l in all_links), [l["text"] for l in all_links if l["text"] != "보러 가기 ↗"][:3])
    check("모든 링크 새 창+sponsored", all(l["target"] == "_blank" and "sponsored" in l["rel"] and "noopener" in l["rel"] for l in all_links))
    hosts = {urllib.parse.urlparse(l["href"]).netloc for l in all_links}
    check("링크 판매처 호스트 3종", hosts == {"www.coupang.com", "ko.aliexpress.com", "www.temu.com"}, hosts)
    check("카드 id 28개 고유", len({l["id"] for l in all_links}) == 28)

    # footer
    footer_text = norm(page.inner_text(".site-footer"))
    check("푸터: 운영 위테크온", "운영 · 위테크온 (WeTechOn)" in footer_text, footer_text[:120])
    check("푸터: 문의 메일", "korbell55@gmail.com" in footer_text)
    check("푸터: 법적 문구 1", LEGAL_1 in footer_text)
    check("푸터: 법적 문구 2", LEGAL_2 in footer_text)
    check("푸터: 저작권", "© 2026 WeTechOn" in footer_text)

    # structure / layout
    check("인라인 스크립트 0", page.locator("script:not([src])").count() == 0)
    check("인라인 onclick 0", page.locator("[onclick]").count() == 0)
    check("데스크톱 가로 넘침 없음", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
    cols = page.evaluate("getComputedStyle(document.getElementById('products')).gridTemplateColumns.split(' ').length")
    check("데스크톱 4열 그리드", cols == 4, cols)
    check("헤더 sticky", page.evaluate("getComputedStyle(document.querySelector('.site-header')).position") == "sticky")

    page.screenshot(path=os.path.join(BROWSER_DIR, "chefonkeep-desktop.png"), full_page=True)
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-desktop-full.png"), full_page=True)
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-desktop-viewport.png"), full_page=False)
    check("스크린샷 저장: browser/chefonkeep-desktop.png", os.path.exists(os.path.join(BROWSER_DIR, "chefonkeep-desktop.png")))

    # category tabs
    page.click('.tab[data-cat="fresh"]')
    wait_summary(page, "🥬 신선·냉장 10개")
    check("필터 신선: 10개", card_count(page) == 10, card_count(page))
    check("필터 신선: 전부 fresh", set(page.locator("#products .card").evaluate_all("els => els.map(e => e.dataset.category)")) == {"fresh"})
    check("필터 신선: 탭 active/aria", page.get_attribute('.tab[data-cat="fresh"]', "aria-pressed") == "true" and "is-active" in (page.get_attribute('.tab[data-cat="fresh"]', "class") or ""))
    check("필터 신선: 전체 탭 해제", page.get_attribute('.tab[data-cat="all"]', "aria-pressed") == "false")
    check("필터 신선: URL ?cat=fresh", url_search(page) == "?cat=fresh", url_search(page))
    names = card_names(page)
    check("필터 신선: 두부·대파·우유·양파·쌈채소 포함", all(n in names for n in ["두부", "대파", "우유", "양파", "쌈채소", "계란", "돼지고기"]))

    page.click('.tab[data-cat="pantry"]')
    wait_summary(page, "🥜 가공·견과·간식 10개")
    check("필터 가공: 10개", card_count(page) == 10, card_count(page))
    names = card_names(page)
    check("필터 가공: 하루견과·빨강땅콩·올리브유·파스타면·통조림 포함", all(n in names for n in ["하루견과 100봉", "빨강땅콩", "올리브유", "파스타면", "통조림 참치"]))
    check("필터 가공: URL ?cat=pantry", url_search(page) == "?cat=pantry", url_search(page))

    page.click('.tab[data-cat="kitchen"]')
    wait_summary(page, "🍽️ 주방·밀폐용기 8개")
    check("필터 주방: 8개", card_count(page) == 8, card_count(page))
    names = card_names(page)
    check("필터 주방: 냉장고 정리함·실리콘 밀폐용기·지퍼백·키친타월 포함", all(n in names for n in ["냉장고 정리함", "실리콘 밀폐용기", "지퍼백", "키친타월"]))
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-desktop-kitchen.png"), full_page=True)

    page.click('.tab[data-cat="all"]')
    wait_summary(page, "전체 상품 28개")
    check("전체 탭 복귀: 28개", card_count(page) == 28)
    check("전체 탭: URL 파라미터 제거", url_search(page) == "", url_search(page))

    # live search
    page.fill("#searchInput", "두부")
    wait_summary(page, "‘두부’ 검색 결과 1개")
    check("실시간 검색 '두부': 1개", card_count(page) == 1, card_count(page))
    check("실시간 검색 '두부': 카드명 두부", card_names(page) == ["두부"], card_names(page))
    check("실시간 검색 '두부': URL ?q=두부", url_search(page) == "?q=두부", url_search(page))
    check("검색어 지우기 버튼 표시", page.locator("#searchClear").is_visible())
    check("두부 링크: 쿠팡 검색 URL", page.locator("#products a.card-link").first.get_attribute("href") == "https://www.coupang.com/np/search?q=%EB%91%90%EB%B6%80")

    page.fill("#searchInput", "계란")
    wait_summary(page, "‘계란’ 검색 결과 1개")
    check("실시간 검색 '계란': 1개", card_names(page) == ["계란"], card_names(page))

    page.fill("#searchInput", "견과")
    wait_summary(page, "‘견과’ 검색 결과 2개")
    check("실시간 검색 '견과': 2개(하루견과 100봉·아몬드)", sorted(card_names(page)) == sorted(["하루견과 100봉", "아몬드"]), card_names(page))

    page.fill("#searchInput", "밀폐용기")
    wait_summary(page, "‘밀폐용기’ 검색 결과 1개")
    check("실시간 검색 '밀폐용기': 1개", card_names(page) == ["실리콘 밀폐용기"], card_names(page))

    page.fill("#searchInput", "없는재료xyz")
    wait_summary(page, "‘없는재료xyz’ 검색 결과 0개")
    check("검색 0건: 카드 0개", card_count(page) == 0)
    check("검색 0건: 빈 상태 표시", page.locator("#emptyState").is_visible())
    check("검색 0건: 빈 상태 문구", "검색 결과가 없어요" in norm(page.inner_text("#emptyState")))
    check("검색 0건: 전체 탭 전환 버튼 숨김", page.locator("#emptySwitch").is_hidden())
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-desktop-empty.png"), full_page=False)

    page.click("#resetFilters")
    wait_summary(page, "전체 상품 28개")
    check("초기화 버튼: 28개 복귀·검색창 비움", card_count(page) == 28 and page.input_value("#searchInput") == "")
    check("초기화 후 URL 파라미터 없음", url_search(page) == "", url_search(page))

    # clear button
    page.fill("#searchInput", "우유")
    wait_summary(page, "‘우유’ 검색 결과 1개")
    page.click("#searchClear")
    wait_summary(page, "전체 상품 28개")
    check("검색어 지우기 버튼 동작", card_count(page) == 28 and page.input_value("#searchInput") == "" and page.locator("#searchClear").is_hidden())

    # quick chip
    page.click('.quick-chip[data-quick="하루견과"]')
    wait_summary(page, "‘하루견과’ 검색 결과 1개")
    check("빠른 검색 칩 '하루견과': 1개", card_names(page) == ["하루견과 100봉"], card_names(page))
    check("빠른 검색 칩: 검색창에 반영", page.input_value("#searchInput") == "하루견과")
    page.click("#searchClear")
    wait_summary(page, "전체 상품 28개")

    # category + search combination
    page.click('.tab[data-cat="kitchen"]')
    wait_summary(page, "🍽️ 주방·밀폐용기 8개")
    page.fill("#searchInput", "냉장고")
    wait_summary(page, "🍽️ 주방·밀폐용기 · ‘냉장고’ 검색 결과 1개")
    check("카테고리+검색: 주방·'냉장고' 1개", card_names(page) == ["냉장고 정리함"], card_names(page))
    check("카테고리+검색 URL", url_search(page) == "?q=냉장고&cat=kitchen", url_search(page))

    page.fill("#searchInput", "두부")
    wait_summary(page, "🍽️ 주방·밀폐용기 · ‘두부’ 검색 결과 0개")
    check("카테고리+검색 0건: 다른 탭 안내", "전체 탭에 1개가 있어요" in norm(page.inner_text("#emptyState")), norm(page.inner_text("#emptyState")))
    check("카테고리+검색 0건: 전체 탭에서 보기 버튼 표시", page.locator("#emptySwitch").is_visible())
    check("탭 개수: 전체 1 / 주방 0", page.locator('.tab[data-cat="all"] .tab-count').inner_text() == "1" and page.locator('.tab[data-cat="kitchen"] .tab-count').inner_text() == "0")
    page.click("#emptySwitch")
    wait_summary(page, "‘두부’ 검색 결과 1개")
    check("전체 탭에서 보기: 두부 1개 + 전체 탭 active", card_names(page) == ["두부"] and page.get_attribute('.tab[data-cat="all"]', "aria-pressed") == "true")
    check("전체 탭 전환 URL", url_search(page) == "?q=두부", url_search(page))
    page.click("#searchClear")
    wait_summary(page, "전체 상품 28개")

    # keyboard Enter
    page.fill("#searchInput", "우유")
    page.press("#searchInput", "Enter")
    wait_summary(page, "‘우유’ 검색 결과 1개")
    check("검색창 Enter 키: 필터 유지", card_names(page) == ["우유"], card_names(page))
    page.click("#searchClear")
    wait_summary(page, "전체 상품 28개")

    check("데스크톱: 외부 요청 0건", len(external) == 0, external[:5])
    check("데스크톱: 콘솔 에러 0건", len(errors) == 0, errors[:5])

    # query param direct loads
    print("\n== 2. 쿼리 파라미터 직접 진입 ==")
    page.goto(BASE + "/?q=" + urllib.parse.quote("두부"), wait_until="load")
    wait_cards_loaded(page)
    check("?q=두부: 검색창 값 '두부'", page.input_value("#searchInput") == "두부", page.input_value("#searchInput"))
    check("?q=두부: 카드 1개 '두부'", card_names(page) == ["두부"], card_names(page))
    check("?q=두부: 요약", norm(page.inner_text("#resultSummary")) == "‘두부’ 검색 결과 1개", page.inner_text("#resultSummary"))
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-desktop-q-tofu.png"), full_page=False)

    page.goto(BASE + "/?q=%EA%B3%84%EB%9E%80", wait_until="load")
    wait_cards_loaded(page)
    check("?q=%EA%B3%84%EB%9E%80(계란): 카드 1개", card_names(page) == ["계란"], card_names(page))

    page.goto(BASE + "/?cat=pantry", wait_until="load")
    wait_cards_loaded(page)
    check("?cat=pantry: 10개", card_count(page) == 10, card_count(page))
    check("?cat=pantry: 탭 active", page.get_attribute('.tab[data-cat="pantry"]', "aria-pressed") == "true")

    page.goto(BASE + "/?q=%EB%91%90%EB%B6%80&cat=fresh", wait_until="load")
    wait_cards_loaded(page)
    check("?q=두부&cat=fresh: 1개", card_names(page) == ["두부"], card_names(page))

    page.goto(BASE + "/?q=%EB%91%90%EB%B6%80&cat=kitchen", wait_until="load")
    wait_cards_loaded(page)
    check("?q=두부&cat=kitchen: 0개 + 빈 상태", card_count(page) == 0 and page.locator("#emptyState").is_visible())
    check("?q=두부&cat=kitchen: 전체 탭 안내", page.locator("#emptySwitch").is_visible())

    page.goto(BASE + "/?q=%EB%91%90%EB%B6%80&cat=bogus", wait_until="load")
    wait_cards_loaded(page)
    check("알 수 없는 cat: 전체로 폴백", card_count(page) == 1 and page.get_attribute('.tab[data-cat="all"]', "aria-pressed") == "true")

    page.goto(BASE + "/?q=", wait_until="load")
    wait_cards_loaded(page)
    check("?q=(빈 값): 전체 28개", card_count(page) == 28)

    check("쿼리 파라미터: 외부 요청 0건", len(external) == 0, external[:5])
    check("쿼리 파라미터: 콘솔 에러 0건", len(errors) == 0, errors[:5])
    ctx.close()


def test_links_priority(browser):
    print("\n== 3. links.json 링크 교체(실시간) ==")
    real_links = json.load(open(os.path.join(ROOT, "data", "links.json"), encoding="utf-8"))

    # (a) 상품별 제휴 단축 링크 덮어쓰기
    stub = json.loads(json.dumps(real_links))
    stub["links"] = {"tofu": "https://link.coupang.com/a/TEST123"}
    ctx, page, errors, external = new_page(browser, viewport=(1280, 800), links_stub=stub)
    page.goto(BASE + "/?q=" + urllib.parse.quote("두부"), wait_until="load")
    wait_cards_loaded(page)
    link = page.locator("#products a.card-link").first
    check("links[id] 덮어쓰기: 두부 링크가 제휴 링크로 교체", link.get_attribute("href") == "https://link.coupang.com/a/TEST123", link.get_attribute("href"))
    check("links[id] 덮어쓰기: data-link-source=override", page.locator("#products .card").first.get_attribute("data-link-source") == "override")
    page.goto(BASE + "/?q=" + urllib.parse.quote("계란"), wait_until="load")
    wait_cards_loaded(page)
    check("덮어쓰기 없는 상품은 기본 검색 URL", page.locator("#products a.card-link").first.get_attribute("href") == "https://www.coupang.com/np/search?q=%EA%B3%84%EB%9E%80%2030%EA%B5%AC")
    check("links 덮어쓰기: 콘솔 에러 0", len(errors) == 0, errors[:3])
    check("links 덮어쓰기: 외부 요청 0", len(external) == 0, external[:3])
    ctx.close()

    # (b) 판매처 공통 템플릿 변경 (lptag 일괄 적용)
    stub2 = json.loads(json.dumps(real_links))
    stub2["links"] = {}
    stub2["searchTemplates"]["coupang"] = "https://www.coupang.com/np/search?q={q}&lptag=AFTEST"
    ctx, page, errors, external = new_page(browser, viewport=(1280, 800), links_stub=stub2)
    page.goto(BASE + "/?q=" + urllib.parse.quote("두부"), wait_until="load")
    wait_cards_loaded(page)
    check("템플릿 변경: 쿠팡 링크에 lptag 적용", page.locator("#products a.card-link").first.get_attribute("href") == "https://www.coupang.com/np/search?q=%EB%91%90%EB%B6%80&lptag=AFTEST", page.locator("#products a.card-link").first.get_attribute("href"))
    check("템플릿 변경: data-link-source=template", page.locator("#products .card").first.get_attribute("data-link-source") == "template")
    page.goto(BASE + "/?q=" + urllib.parse.quote("올리브유"), wait_until="load")
    wait_cards_loaded(page)
    check("템플릿 변경: 알리 링크 유지", page.locator("#products a.card-link").first.get_attribute("href") == "https://ko.aliexpress.com/w/wholesale-%EC%97%91%EC%8A%A4%ED%8A%B8%EB%9D%BC%EB%B2%84%EC%A7%84%20%EC%98%AC%EB%A6%AC%EB%B8%8C%EC%9C%A0.html", page.locator("#products a.card-link").first.get_attribute("href"))
    check("템플릿 변경: 콘솔 에러 0", len(errors) == 0, errors[:3])
    ctx.close()

    # (c) links.json 없음 → products.json의 url 폴백
    ctx, page, errors, external = new_page(browser, viewport=(1280, 800), links_status=404)
    page.goto(BASE + "/?q=" + urllib.parse.quote("두부"), wait_until="load")
    wait_cards_loaded(page)
    check("links.json 없음: products.json url 폴백", page.locator("#products a.card-link").first.get_attribute("href") == "https://www.coupang.com/np/search?q=%EB%91%90%EB%B6%80", page.locator("#products a.card-link").first.get_attribute("href"))
    check("links.json 없음: data-link-source=product", page.locator("#products .card").first.get_attribute("data-link-source") == "product")
    check("links.json 없음: 카드 1개 정상 렌더", card_names(page) == ["두부"])
    ctx.close()

    # (d) products.json 수정 → 가격·이름 즉시 반영
    real_products = json.load(open(os.path.join(ROOT, "data", "products.json"), encoding="utf-8"))
    stub_products = json.loads(json.dumps(real_products))
    for p in stub_products["products"]:
        if p["id"] == "tofu":
            p["price"] = "1,200~2,800원"
            p["name"] = "국산 두부"
    ctx, page, errors, external = new_page(browser, viewport=(1280, 800), products_stub=stub_products)
    page.goto(BASE + "/?q=" + urllib.parse.quote("두부"), wait_until="load")
    wait_cards_loaded(page)
    check("products.json 수정: 이름·가격 즉시 반영", page.locator("#products .card-name").first.inner_text() == "국산 두부" and page.locator("#products .price-value").first.inner_text() == "1,200~2,800원")
    ctx.close()

    # (e) products.json 없음 → 에러 안내
    ctx, page, errors, external = new_page(browser, viewport=(1280, 800), products_status=404)
    page.goto(BASE + "/", wait_until="load")
    page.wait_for_timeout(400)
    check("products.json 없음: 로드 에러 안내 표시", page.locator("#loadError").is_visible() and "불러오지 못했어요" in norm(page.inner_text("#loadError")))
    ctx.close()


def test_responsive(browser):
    print("\n== 4. 반응형 (모바일·태블릿·PC) ==")
    cases = [
        ("laptop", 1280, 800, False, 4, "chefonkeep-laptop.png"),
        ("tablet-portrait", 768, 1024, True, None, "chefonkeep-tablet-portrait.png"),
        ("tablet-landscape", 1024, 768, True, None, "chefonkeep-tablet-landscape.png"),
        ("phone-landscape", 844, 390, True, None, None),
        ("phone-small", 320, 568, True, 1, None),
    ]
    for tag, w, h, mobile, expect_cols, shot in cases:
        ctx, page, errors, external = new_page(browser, viewport=(w, h), is_mobile=mobile, dsf=2 if mobile else 1)
        page.goto(BASE + "/", wait_until="load")
        wait_cards_loaded(page)
        no_overflow = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        cols = page.evaluate("getComputedStyle(document.getElementById('products')).gridTemplateColumns.split(' ').length")
        check(f"{tag} {w}x{h}: 가로 넘침 없음", no_overflow, page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
        if expect_cols:
            check(f"{tag}: {expect_cols}열", cols == expect_cols, cols)
        else:
            check(f"{tag}: 열 수 1~4", 1 <= cols <= 4, cols)
        check(f"{tag}: 카드 28개 렌더", card_count(page) == 28, card_count(page))
        check(f"{tag}: 콘솔 에러 0", len(errors) == 0, errors[:3])
        if shot:
            page.screenshot(path=os.path.join(SHOTS, shot), full_page=False)

    # mobile main checks + required screenshot
    print("\n== 5. 모바일 390×844 ==")
    ctx, page, errors, external = new_page(browser, viewport=(390, 844), is_mobile=True, dsf=2)
    page.goto(BASE + "/", wait_until="load")
    wait_cards_loaded(page)
    check("모바일: 가로 넘침 없음", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
    check("모바일: 1열 그리드", page.evaluate("getComputedStyle(document.getElementById('products')).gridTemplateColumns.split(' ').length") == 1)
    check("모바일: 카드 28개", card_count(page) == 28)
    check("모바일: 헤더 칩 숨김", page.locator(".header-chip").is_hidden())
    check("모바일: 검색창 보임", page.locator("#searchInput").is_visible())
    check("모바일: 탭 가로 스크롤 영역", page.evaluate("document.getElementById('categoryTabs').scrollWidth >= document.getElementById('categoryTabs').clientWidth"))
    btn_box = page.locator("#products a.card-link").first.bounding_box()
    check("모바일: 보러 가기 버튼 터치 높이 ≥ 40px", btn_box and btn_box["height"] >= 40, btn_box)
    page.screenshot(path=os.path.join(BROWSER_DIR, "chefonkeep-mobile.png"), full_page=False)
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-mobile-full.png"), full_page=True)
    check("스크린샷 저장: browser/chefonkeep-mobile.png", os.path.exists(os.path.join(BROWSER_DIR, "chefonkeep-mobile.png")))

    # mobile interaction: tap tab & search
    page.locator('.tab[data-cat="fresh"]').tap() if hasattr(page.locator('.tab[data-cat="fresh"]'), "tap") else page.click('.tab[data-cat="fresh"]')
    wait_summary(page, "🥬 신선·냉장 10개")
    check("모바일: 탭 탭(tap)으로 필터", card_count(page) == 10, card_count(page))
    page.locator('.tab[data-cat="all"]').tap()
    wait_summary(page, "전체 상품 28개")
    page.fill("#searchInput", "두부")
    wait_summary(page, "‘두부’ 검색 결과 1개")
    check("모바일: 검색 '두부' 1개", card_names(page) == ["두부"], card_names(page))
    check("모바일: 검색 후 가로 넘침 없음", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-mobile-search.png"), full_page=False)
    check("모바일: 콘솔 에러 0", len(errors) == 0, errors[:3])
    check("모바일: 외부 요청 0", len(external) == 0, external[:3])
    ctx.close()

    # mobile direct query param
    ctx, page, errors, external = new_page(browser, viewport=(390, 844), is_mobile=True, dsf=2)
    page.goto(BASE + "/?q=" + urllib.parse.quote("두부"), wait_until="load")
    wait_cards_loaded(page)
    check("모바일 ?q=두부: 1개 두부", card_names(page) == ["두부"] and page.input_value("#searchInput") == "두부")
    check("모바일 ?q=두부: 콘솔 에러 0", len(errors) == 0, errors[:3])
    ctx.close()


def main():
    os.makedirs(SHOTS, exist_ok=True)
    os.makedirs(BROWSER_DIR, exist_ok=True)
    test_static_files()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        test_desktop(browser)
        test_links_priority(browser)
        test_responsive(browser)
        browser.close()
    srv.shutdown()

    passed = sum(1 for r in results if r["ok"])
    failed = [r for r in results if not r["ok"]]
    print("\n================ 결과 ================")
    print(f"PASS {passed} / FAIL {len(failed)} / TOTAL {len(results)}")
    for r in failed:
        print("  FAIL:", r["name"], "::", r["detail"])
    with open(RESULTS_OUT, "w", encoding="utf-8") as f:
        json.dump({"passed": passed, "failed": len(failed), "total": len(results), "results": results}, f, ensure_ascii=False, indent=2)
    with open(LOG_OUT, "w", encoding="utf-8") as f:
        for r in results:
            f.write(("PASS " if r["ok"] else "FAIL ") + r["name"] + ((" :: " + r["detail"]) if r["detail"] else "") + "\n")
        f.write(f"\nPASS {passed} / FAIL {len(failed)} / TOTAL {len(results)}\n")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
