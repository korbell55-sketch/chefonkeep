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

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_URL = "https://korbell55-sketch.github.io/chefonkeep/"
SHOTS = os.path.join(ROOT, "shots")
BROWSER_DIR = "/workspace/browser"
CHROME = "/workspace/work/pw-chrome/chrome-headless-shell-linux64/chrome-headless-shell"
LOG_OUT = os.path.join(ROOT, "e2e_chefonkeep.log")
RESULTS_OUT = os.path.join(ROOT, "e2e_chefonkeep_results.json")

LEGAL_1 = "이 페이지는 제휴마케팅이 포함된 광고로, 알리익스프레스 어필리에이트·테무·토스쇼핑 쉐어링크·G마켓(링크프라이스) 활동의 일환입니다. 링크를 통한 구매 시 일정액의 수수료를 제공받을 수 있습니다."
LEGAL_2 = "표시 가격은 참고용이며 실제 가격·배송비는 각 쇼핑몰에서 확인하세요."
GA_ID = "G-MF7DFGFS0F"
GA_HOSTS = ("www.googletagmanager.com", "googletagmanager.com", "www.google-analytics.com", "google-analytics.com",
            "region1.google-analytics.com", "analytics.google.com", "region1.analytics.google.com")
GTAG_STUB = "window.__gtagStubLoaded = true;"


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


def is_tracking_url(url):
    """GA4(googletagmanager.com / google-analytics.com) 요청인지 판별합니다."""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in GA_HOSTS)


tracking = []  # GA4로 나가는 요청 기록(테스트가 new_page를 열 때마다 초기화)


def attach(ctx, errors, external):
    def route_handler(route):
        url = route.request.url
        if url.startswith(BASE) or url.startswith("data:") or url.startswith("about:"):
            route.continue_()
        elif is_tracking_url(url):
            tracking.append(url)
            if "googletagmanager.com/gtag/js" in url:
                route.fulfill(status=200, content_type="application/javascript", body=GTAG_STUB)
            elif "google-analytics.com" in url or "analytics.google.com" in url:
                route.fulfill(status=204, body="")
            else:
                route.fulfill(status=200, content_type="application/javascript", body="")
        else:
            external.append(url)
            route.abort()

    ctx.route("**/*", route_handler)


def new_page(browser, viewport=None, is_mobile=False, dsf=1, links_stub=None, products_stub=None, links_status=200, products_status=200, reduced_motion=None):
    global tracking
    tracking = []
    kw = {}
    if viewport:
        kw["viewport"] = {"width": viewport[0], "height": viewport[1]}
    if is_mobile:
        kw.update({"device_scale_factor": dsf, "is_mobile": True, "has_touch": True})
    if reduced_motion:
        kw["reduced_motion"] = reduced_motion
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


def _wait_fn(page, expr, arg=None):
    """wait_for_function이 드물게 CSP eval 레이스로 실패하면 잠깐 쉬었다 다시 시도합니다."""
    for attempt in range(3):
        try:
            if arg is None:
                page.wait_for_function(expr, timeout=15000)
            else:
                page.wait_for_function(expr, arg=arg, timeout=15000)
            return
        except Exception as e:
            if "Content Security Policy" in str(e) and attempt < 2:
                page.wait_for_timeout(250)
                continue
            raise


def wait_cards_loaded(page):
    _wait_fn(page, "document.getElementById('resultSummary').textContent !== '상품을 불러오는 중…'")


def wait_summary(page, text):
    _wait_fn(page, "t => document.getElementById('resultSummary').textContent === t", arg=text)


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
    check("products.json: 판매처 4종(알리·테무·토스쇼핑·G마켓)", set(stores) == {"ali", "temu", "toss", "gmarket"}, set(stores))
    check("products.json: 판매처 분포 5/5/6/12", (stores.count("ali"), stores.count("temu"), stores.count("toss"), stores.count("gmarket")) == (5, 5, 6, 12), stores)
    badges = {p["badge"] for p in products["products"]}
    check("products.json: 배지 4종", badges == {"알리 K-Venue", "테무 로컬", "토스쇼핑", "G마켓"}, badges)
    bad = [p["id"] for p in products["products"] if not (p.get("name") and p.get("desc") and p.get("price") and p.get("priceNote") == "2026-12 참고" and p.get("url", "").startswith("https://"))]
    check("products.json: 모든 상품 필수 필드·참고가·https URL", not bad, bad)
    check("links.json: 검색 템플릿 3종", set(links["searchTemplates"]) == {"coupang", "ali", "temu"}, links["searchTemplates"].keys())
    pids = {p["id"] for p in products["products"]}
    check("links.json: 28종 모두 실제 제휴 링크(https)", set(links["links"]) == pids and all(str(v).startswith("https://") for v in links["links"].values()), sorted(pids - set(links["links"])))
    check("links.json: details 28종 기록", set(links.get("details", {})) == pids, sorted(pids - set(links.get("details", {}))))
    check("links.json: 제휴 플랫폼 4곳 연결 기록", {c.get("key") for c in links.get("meta", {}).get("affiliate", {}).get("connected", [])} == {"aliexpress", "temu", "toss-sharelink", "linkprice-gmarket"}, links.get("meta", {}).get("affiliate", {}).get("connected"))

    check("index.html: 푸터 법적 문구 1", LEGAL_1 in html)
    check("index.html: 푸터 법적 문구 2", LEGAL_2 in html)
    footer_html = html[html.index('<footer class="site-footer">'):html.index("</footer>")]
    check("index.html: 푸터에 미가입 쿠팡 파트너스 언급 없음", "쿠팡" not in footer_html and "coupang" not in footer_html.lower(), footer_html[:200])
    check("index.html: 푸터 개인정보처리방침 링크", 'href="./privacy-fridge-chef.html"' in footer_html and "개인정보처리방침" in footer_html)
    check("index.html: 운영자 위테크온 (WeTechOn)", "위테크온 (WeTechOn)" in html)
    check("index.html: 문의 메일 링크", 'href="mailto:korbell55@gmail.com"' in html and "korbell55@gmail.com" in html)
    check("index.html: 뷰포트 메타", 'name="viewport"' in html)
    check("index.html: lang=ko", '<html lang="ko">' in html)
    check("index.html: CSP 메타", "Content-Security-Policy" in html)
    executable_inline = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*type=\"application/ld\+json\")[^>]*>", html)
    check("index.html: 실행형 인라인 스크립트 없음 (JSON-LD 제외)", not executable_inline and "<script>" not in html, executable_inline)
    ext_cdn = re.findall(r'(?:src|href)="https?://[^"]+', re.sub(r'<link rel="(?:canonical|alternate)"[^>]*>', '', html))
    check("index.html: 외부 CDN 없음 (canonical·alternate 제외)", not ext_cdn, ext_cdn)
    check("style.css: 외부 URL 없음", "url(http" not in css and "@import" not in css)
    check("app.js: innerHTML 미사용", "innerHTML" not in js and "insertAdjacentHTML" not in js)
    check("app.js: ?q 쿼리 파라미터 지원", "URLSearchParams(location.search)" in js and "params.get('q')" in js)

    # 클릭 추적 (GA4) 정적 점검
    track = open(os.path.join(ROOT, "assets", "track.js"), encoding="utf-8").read()
    jp_html = open(os.path.join(ROOT, "jp", "index.html"), encoding="utf-8").read()
    check("track.js: GA4 측정 ID G-MF7DFGFS0F", GA_ID in track)
    check("track.js: affiliate_click + 필수 파라미터 6종", all(k in track for k in ["affiliate_click", "item_name", "category", "network", "language", "device_type", "page_path"]))
    check("track.js: utm_landing + utm_source/medium/campaign", all(k in track for k in ["utm_landing", "utm_source", "utm_medium", "utm_campaign"]))
    check("track.js: 수동 page_view 이벤트를 보내지 않음(향상된 측정과 중복 집계 방지)", "gtag('event', 'page_view'" not in track)
    check("track.js: network 매핑(aliexpress/temu/toss_shop/gmarket/amazon_jp)", all(k in track for k in ["aliexpress", "temu", "toss_shop", "gmarket", "amazon_jp"]))
    check("track.js: innerHTML 미사용", "innerHTML" not in track)
    check("index.html: track.js 로드(app.js보다 먼저)", 'src="./assets/track.js" defer' in html and html.index("track.js") < html.index("app.js"))
    check("jp/index.html: track.js 로드(app.js보다 먼저)", 'src="../assets/track.js" defer' in jp_html and jp_html.index("track.js") < jp_html.index("app.js"))
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', html)
    csp = csp.group(1) if csp else ""
    check("index.html: CSP script-src googletagmanager 허용", "script-src 'self' https://www.googletagmanager.com" in csp, csp)
    check("index.html: CSP connect-src google-analytics 허용", "https://*.google-analytics.com" in csp and "https://*.analytics.google.com" in csp, csp)
    jcsp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', jp_html)
    jcsp = jcsp.group(1) if jcsp else ""
    check("jp/index.html: CSP GA 허용", "https://www.googletagmanager.com" in jcsp and "https://*.google-analytics.com" in jcsp, jcsp)
    priv = open(os.path.join(ROOT, "privacy-fridge-chef.html"), encoding="utf-8").read()
    jpriv = open(os.path.join(ROOT, "jp", "privacy-fridge-chef.html"), encoding="utf-8").read()
    check("ko 방침: Google Analytics 고지", "Google Analytics" in priv and "_ga" in priv)
    check("jp 방침: Google Analytics 고지", "Google Analytics" in jpriv and "_ga" in jpriv)


def test_seo():
    print("\n== 0-B. SEO 정적 요소 ==")
    import html as html_mod
    import xml.etree.ElementTree as ET
    raw = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()

    def meta_attr(attr, name):
        m = re.search(r'<meta\s+[^>]*' + attr + r'="' + re.escape(name) + r'"[^>]*content="([^"]*)"', raw)
        if not m:
            m = re.search(r'<meta\s+[^>]*content="([^"]*)"[^>]*' + attr + r'="' + re.escape(name) + r'"', raw)
        return html_mod.unescape(m.group(1)) if m else ""

    title = re.search(r"<title>([^<]+)</title>", raw)
    title = html_mod.unescape(title.group(1)) if title else ""
    check("SEO title: 쉐프온킵·장보기 포함", "쉐프온킵" in title and "장보기" in title and len(title) <= 70, f"{title} ({len(title)})")
    desc = meta_attr("name", "description")
    check("SEO description: 존재·길이 80~200자", 80 <= len(desc) <= 200, f"{len(desc)}자")
    check("SEO description: 핵심 키워드", all(k in desc for k in ["쉐프온킵", "ChefOnKeep", "신선·냉장", "견과", "밀폐용기"]))
    kw = meta_attr("name", "keywords")
    check("SEO keywords: 쉐프온킵·ChefOnKeep·상품 포함", all(k in kw for k in ["쉐프온킵", "ChefOnKeep", "두부", "하루견과", "밀폐용기"]), kw[:80])
    check("SEO robots: index, follow", meta_attr("name", "robots") == "index, follow")
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', raw)
    check("SEO canonical: 홈 URL", canon and canon.group(1) == SITE_URL, canon.group(1) if canon else None)
    check("SEO google-site-verification 메타", meta_attr("name", "google-site-verification") == "DT6Ls7yJy1QUPBwfld2i5FcXCNH7sFr9HnRiLBB9YIk", meta_attr("name", "google-site-verification"))

    og = {k: meta_attr("property", "og:" + k) for k in ["title", "description", "url", "type", "image", "site_name", "locale"]}
    check("OG: 필수 5종 모두 값 있음", all(og[k] for k in ["title", "description", "url", "type", "image"]), og)
    check("OG: url=홈 URL, type=website", og["url"] == SITE_URL and og["type"] == "website", (og["url"], og["type"]))
    check("OG: image 절대 URL + 로컬 파일 존재", og["image"] == SITE_URL + "assets/og-image.png" and os.path.exists(os.path.join(ROOT, "assets", "og-image.png")), og["image"])
    check("OG: image 1200×630 선언", meta_attr("property", "og:image:width") == "1200" and meta_attr("property", "og:image:height") == "630")
    try:
        from PIL import Image
        im = Image.open(os.path.join(ROOT, "assets", "og-image.png"))
        check("OG: og-image.png 실제 크기 1200×630", im.size == (1200, 630), im.size)
    except Exception as e:  # Pillow 없어도 파일 존재로 대체
        check("OG: og-image.png 실제 크기 1200×630", False, str(e))

    tw = {k: meta_attr("name", "twitter:" + k) for k in ["card", "title", "description", "image"]}
    check("Twitter Card: summary_large_image + title/desc/image", tw["card"] == "summary_large_image" and all(tw[k] for k in ["title", "description", "image"]), tw)
    check("Twitter Card: image 절대 URL", tw["image"] == og["image"], tw["image"])

    ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)
    check("JSON-LD: 블록 2개", len(ld_blocks) == 2, len(ld_blocks))
    parsed = []
    try:
        parsed = [json.loads(b) for b in ld_blocks]
        ok = True
    except Exception as e:
        ok = False
        check("JSON-LD: 유효한 JSON", False, str(e))
    if ok:
        check("JSON-LD: 유효한 JSON", True)
        site = parsed[0]
        node = (site.get("@graph") or [site])[0]
        pa = node.get("potentialAction") or {}
        tgt = pa.get("target") or {}
        tpl = tgt.get("urlTemplate") if isinstance(tgt, dict) else tgt
        check("JSON-LD WebSite: @type/url/name", node.get("@type") == "WebSite" and node.get("url") == SITE_URL and "쉐프온킵" in node.get("name", ""), node.get("name"))
        check("JSON-LD SearchAction: ?q={search_term_string} 템플릿", pa.get("@type") == "SearchAction" and tpl == SITE_URL + "?q={search_term_string}" and pa.get("query-input") == "required name=search_term_string", (tpl, pa.get("query-input")))
        il = parsed[1]
        elems = il.get("itemListElement") or []
        products = json.load(open(os.path.join(ROOT, "data", "products.json"), encoding="utf-8"))["products"]
        check("JSON-LD ItemList: @type/numberOfItems=28", il.get("@type") == "ItemList" and il.get("numberOfItems") == 28 and len(elems) == 28, (il.get("numberOfItems"), len(elems)))
        check("JSON-LD ItemList: 28종 이름·순서 일치", [e.get("name") for e in elems] == [p["name"] for p in products] and [e.get("position") for e in elems] == list(range(1, 29)))
        check("JSON-LD ItemList: 모든 url이 사이트 내 ?q= 검색 URL", all(e.get("url", "").startswith(SITE_URL + "?q=") for e in elems), elems[0].get("url"))
        check("JSON-LD ItemList: description 28개", all(e.get("description") for e in elems))

    robots = open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read()
    check("robots.txt: User-agent * / Allow: / / Sitemap", "User-agent: *" in robots and "Allow: /" in robots and f"Sitemap: {SITE_URL}sitemap.xml" in robots, robots)
    check("robots.txt: Disallow 없음", "Disallow" not in robots)

    sm_root = ET.parse(os.path.join(ROOT, "sitemap.xml")).getroot()
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [u.find("s:loc", ns).text for u in sm_root.findall("s:url", ns)]
    expected_locs = [SITE_URL, SITE_URL + "jp/", SITE_URL + "?cat=fresh", SITE_URL + "?cat=pantry", SITE_URL + "?cat=kitchen",
                     SITE_URL + "privacy-fridge-chef.html", SITE_URL + "jp/privacy-fridge-chef.html"]
    check("sitemap.xml: urlset·loc 7개", sm_root.tag.endswith("urlset") and len(locs) == 7, locs)
    check("sitemap.xml: 홈 + /jp/ + ?cat=3종 + 개인정보처리방침 2종", locs == expected_locs, locs)
    check("sitemap.xml: lastmod 7개", len(sm_root.findall(".//s:lastmod", ns)) == 7)

    vf = os.path.join(ROOT, "google6cd08f61aba7bcab.html")
    vf_text = open(vf, encoding="utf-8").read().strip() if os.path.exists(vf) else ""
    check("Google 인증 파일: 내용 일치", vf_text == "google-site-verification: google6cd08f61aba7bcab.html", vf_text)

    import urllib.request
    for rel, snippet in [("robots.txt", "Sitemap: "), ("sitemap.xml", "<urlset"), ("google6cd08f61aba7bcab.html", "google-site-verification"), ("assets/og-image.png", None), ("privacy-fridge-chef.html", "korbell55@gmail.com"), ("jp/privacy-fridge-chef.html", "korbell55@gmail.com")]:
        try:
            with urllib.request.urlopen(BASE + "/" + rel, timeout=10) as r:
                body = r.read()
                ct = r.headers.get("Content-Type", "")
                ok = r.status == 200 and (snippet is None or snippet in body.decode("utf-8", "replace"))
        except Exception as e:
            ok = False
            ct = str(e)
        check(f"로컬 HTTP 200: /{rel}", ok, ct)



def test_desktop(browser):
    print("\n== 1. 데스크톱 1440×900 ==")
    ctx, page, errors, external = new_page(browser, viewport=(1440, 900))
    page.goto(BASE + "/", wait_until="load")
    wait_cards_loaded(page)

    check("페이지 제목", "쉐프온킵 (ChefOnKeep)" in page.title(), page.title())
    check("브랜드명", norm(page.inner_text(".brand-name")) == "쉐프온킵")
    check("브랜드 부제", "ChefOnKeep" in norm(page.inner_text(".brand-sub")))
    check("헤더 칩", "냉장고쉐프 추천 목록" in norm(page.locator("span.header-chip").inner_text()))
    check("헤더 日本語版 링크", page.locator('header a.header-chip[href="./jp/"]').count() == 1)
    check("히어로 타이틀", norm(page.inner_text("#heroTitle")) == "냉장고에 필요한 것만, 한 번에", page.inner_text("#heroTitle"))
    check("히어로 설명 2026-12 참고", "2026-12 참고" in norm(page.inner_text(".hero-desc")))
    check("검색창 placeholder", "예: 두부" in page.get_attribute("#searchInput", "placeholder"))
    check("초기 카드 28개", card_count(page) == 28, card_count(page))
    check("초기 요약 '전체 상품 28개'", norm(page.inner_text("#resultSummary")) == "전체 상품 28개", page.inner_text("#resultSummary"))
    check("탭 4개 + 개수(28/10/10/8)", tab_texts(page) == ["전체 28", "🥬 신선·냉장 10", "🥜 가공·견과·간식 10", "🍽️ 주방·밀폐용기 8"], tab_texts(page))

    cats = page.locator("#products .card").evaluate_all("els => els.map(e => e.dataset.category)")
    check("카드 카테고리 분포", (cats.count("fresh"), cats.count("pantry"), cats.count("kitchen")) == (10, 10, 8), cats)

    badges = page.locator("#products .card .badge").all_inner_texts()
    check("배지: 토스쇼핑 6", badges.count("토스쇼핑") == 6, badges.count("토스쇼핑"))
    check("배지: G마켓 12", badges.count("G마켓") == 12, badges.count("G마켓"))
    check("배지: 알리 K-Venue 5", badges.count("알리 K-Venue") == 5, badges.count("알리 K-Venue"))
    check("배지: 테무 로컬 5", badges.count("테무 로컬") == 5, badges.count("테무 로컬"))
    check("배지: 쿠팡 추천 0(미연결)", badges.count("쿠팡 추천") == 0, badges.count("쿠팡 추천"))

    first = page.locator("#products .card").first
    check("첫 카드: 계란", first.locator(".card-name").inner_text() == "계란")
    check("첫 카드: 설명", "대란 30구" in first.locator(".card-desc").inner_text())
    check("첫 카드: 참고가 라벨", first.locator(".price-label").inner_text() == "참고가")
    check("첫 카드: 가격대", first.locator(".price-value").inner_text() == "6,000~9,000원", first.locator(".price-value").inner_text())
    check("첫 카드: 2026-12 참고", first.locator(".price-note").inner_text() == "2026-12 참고")
    check("첫 카드: 배지 토스쇼핑", first.locator(".badge").inner_text() == "토스쇼핑")
    link = first.locator("a.card-link")
    check("첫 카드: 보러 가기 ↗", norm(link.inner_text()) == "보러 가기 ↗", link.inner_text())
    check("첫 카드: 토스쇼핑 제휴 링크", link.get_attribute("href") == "https://toss.shopping/_m/vOjnOkpk", link.get_attribute("href"))
    check("첫 카드: 새 창 + noopener/sponsored", link.get_attribute("target") == "_blank" and "noopener" in (link.get_attribute("rel") or "") and "sponsored" in (link.get_attribute("rel") or ""), link.get_attribute("rel"))
    check("첫 카드: aria-label", link.get_attribute("aria-label") == "계란 보러 가기 (새 창)", link.get_attribute("aria-label"))

    all_links = page.locator("#products a.card-link").evaluate_all("els => els.map(a => ({href: a.href, target: a.target, rel: a.rel, text: a.textContent.replace(/\\s+/g,' ').trim(), id: a.dataset.productId}))")
    check("모든 카드에 http(s) 링크", all(l["href"].startswith("https://") for l in all_links))
    check("모든 링크 문구 '보러 가기 ↗'", all(l["text"] == "보러 가기 ↗" for l in all_links), [l["text"] for l in all_links if l["text"] != "보러 가기 ↗"][:3])
    check("모든 링크 새 창+sponsored", all(l["target"] == "_blank" and "sponsored" in l["rel"] and "noopener" in l["rel"] for l in all_links))
    hosts = {urllib.parse.urlparse(l["href"]).netloc for l in all_links}
    check("링크 판매처 호스트 4종", hosts == {"s.click.aliexpress.com", "temu.to", "toss.shopping", "bestmore.net"}, hosts)
    check("카드 id 28개 고유", len({l["id"] for l in all_links}) == 28)
    real_links = json.load(open(os.path.join(ROOT, "data", "links.json"), encoding="utf-8"))
    check("28종 링크가 links.json 값과 일치", all(l["href"] == real_links["links"].get(l["id"]) for l in all_links))
    check("전 카드 data-link-source=override", page.locator("#products .card").evaluate_all("els => els.every(e => e.dataset.linkSource === 'override')"))

    # footer
    footer_text = norm(page.inner_text(".site-footer"))
    check("푸터: 운영 위테크온", "운영 · 위테크온 (WeTechOn)" in footer_text, footer_text[:120])
    check("푸터: 문의 메일", "korbell55@gmail.com" in footer_text)
    check("푸터: 법적 문구 1", LEGAL_1 in footer_text)
    check("푸터: 법적 문구 2", LEGAL_2 in footer_text)
    check("푸터: 쿠팡 파트너스 문구 없음", "쿠팡" not in footer_text, footer_text)
    check("푸터: 저작권", "© 2026 WeTechOn" in footer_text)
    priv_link = page.locator('.site-footer a[href="./privacy-fridge-chef.html"]')
    check("푸터: 개인정보처리방침 링크 보임", priv_link.count() == 1 and priv_link.is_visible() and norm(priv_link.inner_text()) == "개인정보처리방침", priv_link.count())
    check("푸터: 개인정보처리방침 링크 href", priv_link.get_attribute("href") == "./privacy-fridge-chef.html")

    # structure / layout
    check("실행형 인라인 스크립트 0 (JSON-LD 2개 제외)", page.locator('script:not([src]):not([type="application/ld+json"])').count() == 0)
    check("JSON-LD 스크립트 2개 DOM에 존재", page.locator('script[type="application/ld+json"]').count() == 2)
    check("브라우저: title에 쉐프온킵·장보기", "쉐프온킵" in page.title() and "장보기" in page.title(), page.title())
    check("브라우저: canonical=홈", page.evaluate("document.querySelector('link[rel=canonical]').href") == SITE_URL, page.evaluate("document.querySelector('link[rel=canonical]').href"))
    check("브라우저: og:image URL", page.evaluate("document.querySelector('meta[property=\"og:image\"]').content") == SITE_URL + "assets/og-image.png")
    check("브라우저: JSON-LD 파싱 가능", page.evaluate("Array.from(document.querySelectorAll('script[type=\"application/ld+json\"]')).every(s => { try { JSON.parse(s.textContent); return true; } catch(e) { return false; } })"))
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
    check("필터 신선: canonical=?cat=fresh", page.evaluate("document.querySelector('link[rel=canonical]').href") == SITE_URL + "?cat=fresh", page.evaluate("document.querySelector('link[rel=canonical]').href"))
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
    check("검색 중: canonical은 홈으로 유지", page.evaluate("document.querySelector('link[rel=canonical]').href") == SITE_URL, page.evaluate("document.querySelector('link[rel=canonical]').href"))
    check("검색어 지우기 버튼 표시", page.locator("#searchClear").is_visible())
    check("두부 링크: 토스쇼핑 제휴 링크", page.locator("#products a.card-link").first.get_attribute("href") == "https://toss.shopping/_m/FMzyjRXm", page.locator("#products a.card-link").first.get_attribute("href"))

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
    check("?cat=pantry: canonical=?cat=pantry", page.evaluate("document.querySelector('link[rel=canonical]').href") == SITE_URL + "?cat=pantry")

    page.goto(BASE + "/?cat=kitchen", wait_until="load")
    wait_cards_loaded(page)
    check("?cat=kitchen: 8개 + canonical", card_count(page) == 8 and page.evaluate("document.querySelector('link[rel=canonical]').href") == SITE_URL + "?cat=kitchen")

    page.goto(BASE + "/?q=" + urllib.parse.quote("두부"), wait_until="load")
    wait_cards_loaded(page)
    check("?q=두부: canonical=홈", page.evaluate("document.querySelector('link[rel=canonical]').href") == SITE_URL)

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
    check("덮어쓰기 없는 상품은 products.json url 사용", page.locator("#products a.card-link").first.get_attribute("href") == "https://toss.shopping/_m/vOjnOkpk", page.locator("#products a.card-link").first.get_attribute("href"))
    check("links 덮어쓰기: 콘솔 에러 0", len(errors) == 0, errors[:3])
    check("links 덮어쓰기: 외부 요청 0", len(external) == 0, external[:3])
    ctx.close()

    # (b) 판매처 공통 템플릿 변경 (lptag 일괄 적용)
    stub2 = json.loads(json.dumps(real_links))
    stub2["links"] = {}
    stub2["searchTemplates"]["temu"] = "https://www.temu.com/kr/search_result.html?search_key={q}&aff=TEST"
    ctx, page, errors, external = new_page(browser, viewport=(1280, 800), links_stub=stub2)
    page.goto(BASE + "/?q=" + urllib.parse.quote("빨강땅콩"), wait_until="load")
    wait_cards_loaded(page)
    check("템플릿 변경: 테무 링크에 파라미터 적용", page.locator("#products a.card-link").first.get_attribute("href") == "https://www.temu.com/kr/search_result.html?search_key=%EB%B9%A8%EA%B0%95%EB%95%85%EC%BD%A9%201kg&aff=TEST", page.locator("#products a.card-link").first.get_attribute("href"))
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
    check("links.json 없음: products.json url 폴백", page.locator("#products a.card-link").first.get_attribute("href") == "https://toss.shopping/_m/FMzyjRXm", page.locator("#products a.card-link").first.get_attribute("href"))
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
    check("모바일: 헤더 칩 숨김", page.locator("span.header-chip").is_hidden())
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


def test_privacy(browser):
    print("\n== 6. 개인정보처리방침 (한·일) ==")
    # 한국어: 홈 푸터 링크 클릭으로 진입
    ctx, page, errors, external = new_page(browser, viewport=(1280, 900))
    page.goto(BASE + "/", wait_until="load")
    wait_cards_loaded(page)
    page.locator('.site-footer a[href="./privacy-fridge-chef.html"]').click()
    page.wait_for_load_state("load")
    check("ko 푸터 클릭 → /privacy-fridge-chef.html 이동", page.url.endswith("/privacy-fridge-chef.html"), page.url)
    check("ko 방침: lang=ko·제목", page.get_attribute("html", "lang") == "ko" and "개인정보처리방침" in page.title(), page.title())
    check("ko 방침: h1", "냉장고쉐프" in norm(page.inner_text("h1")) and "개인정보처리방침" in norm(page.inner_text("h1")), page.inner_text("h1"))
    check("ko 방침: 문의 메일", page.locator('a[href="mailto:korbell55@gmail.com"]').count() >= 1 and "korbell55@gmail.com" in page.inner_text("main"))
    check("ko 방침: 홈으로 링크", page.locator('header a.back-link[href="./index.html"]').count() == 1)
    check("ko 방침: canonical", page.evaluate("document.querySelector('link[rel=canonical]').href") == SITE_URL + "privacy-fridge-chef.html")
    check("ko 방침: 日本語版 hreflang", page.evaluate("document.querySelector('link[hreflang=ja]').href") == SITE_URL + "jp/privacy-fridge-chef.html" and page.locator('footer a[href="./jp/privacy-fridge-chef.html"]').count() == 1)
    check("ko 방침: 콘솔 에러 0", len(errors) == 0, errors[:3])
    check("ko 방침: 외부 요청 0", len(external) == 0, external[:3])
    check("ko 방침: 가로 넘침 없음", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-privacy.png"), full_page=True)
    ctx.close()

    # 일본어: /jp/ 푸터 링크 클릭으로 진입
    ctx, page, errors, external = new_page(browser, viewport=(1280, 900))
    page.goto(BASE + "/jp/index.html", wait_until="load")
    wait_cards_loaded(page)
    jp_link = page.locator('.site-footer a[href="./privacy-fridge-chef.html"]')
    check("jp 푸터: プライバシーポリシー 링크 보임", jp_link.count() == 1 and jp_link.is_visible() and norm(jp_link.inner_text()) == "プライバシーポリシー", jp_link.count())
    jp_link.click()
    page.wait_for_load_state("load")
    check("jp 푸터 클릭 → /jp/privacy-fridge-chef.html 200 이동", page.url.endswith("/jp/privacy-fridge-chef.html") and page.title() != "", page.url)
    check("jp 방침: lang=ja·제목", page.get_attribute("html", "lang") == "ja" and "プライバシーポリシー" in page.title(), page.title())
    check("jp 방침: h1", "冷蔵庫シェフ" in norm(page.inner_text("h1")) and "プライバシーポリシー" in norm(page.inner_text("h1")), page.inner_text("h1"))
    check("jp 방침: 문의 메일 korbell55@gmail.com", page.locator('a[href="mailto:korbell55@gmail.com"]').count() >= 1 and "korbell55@gmail.com" in page.inner_text("main"))
    check("jp 방침: ホームへのリンク", page.locator('header a.back-link[href="./index.html"]').count() == 1)
    check("jp 방침: canonical", page.evaluate("document.querySelector('link[rel=canonical]').href") == SITE_URL + "jp/privacy-fridge-chef.html")
    check("jp 방침: 한국어版 hreflang", page.evaluate("document.querySelector('link[hreflang=ko]').href") == SITE_URL + "privacy-fridge-chef.html" and page.locator('footer a[href="../privacy-fridge-chef.html"]').count() == 1)
    check("jp 방침: 콘솔 에러 0", len(errors) == 0, errors[:3])
    check("jp 방침: 외부 요청 0", len(external) == 0, external[:3])
    check("jp 방침: 가로 넘침 없음", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
    page.screenshot(path=os.path.join(SHOTS, "chefonkeep-jp-privacy.png"), full_page=True)
    ctx.close()


def ga_events(page):
    """window.dataLayer에 쌓인 gtag 명령(config·event)을 읽습니다. (gtag.js는 테스트에서 스텁으로 대체)"""
    raw = page.evaluate("""() => {
      const out = [];
      (window.dataLayer || []).forEach(a => {
        try {
          const cmd = String(a[0] || '');
          const name = typeof a[1] === 'string' ? a[1] : '';
          let params = null;
          if (a[2] && typeof a[2] === 'object' && !(a[2] instanceof Date)) params = JSON.parse(JSON.stringify(a[2]));
          out.push({cmd, name, params});
        } catch (e) { /* ignore */ }
      });
      return out;
    }""")
    return raw or []


def click_affiliate_no_nav(page, locator):
    """새 창 이동을 막고(캡처 단계 preventDefault) 제휴 링크 클릭만 일으킵니다."""
    page.evaluate("""() => {
      if (!window.__navBlock) {
        window.__navBlock = (e) => {
          const a = e.target && e.target.closest ? e.target.closest('a.card-link') : null;
          if (a) e.preventDefault();
        };
        document.addEventListener('click', window.__navBlock, true);
      }
    }""")
    locator.click()


def last_affiliate_event(page):
    evs = [e for e in ga_events(page) if e["cmd"] == "event" and e["name"] == "affiliate_click"]
    return evs[-1]["params"] if evs else {}, len(evs)


def test_tracking(browser):
    print("\n== 7. 클릭 추적 (GA4 · page_view · affiliate_click) ==")
    # (a) UTM 유입(데스크톱): page_view + 계란(토스쇼핑) 클릭
    ctx, page, errors, external = new_page(browser, viewport=(1440, 900))
    page.goto(BASE + "/?utm_source=instagram&utm_medium=bio&utm_campaign=launch", wait_until="load")
    wait_cards_loaded(page)
    page.wait_for_timeout(300)
    check("추적: gtag.js 요청(googletagmanager · G-MF7DFGFS0F)", any("googletagmanager.com/gtag/js" in u and GA_ID in u for u in tracking), tracking)
    all_ev = ga_events(page)
    check("추적: config 명령에 측정 ID", any(e["cmd"] == "config" and e["name"] == GA_ID for e in all_ev), all_ev[:2])
    check("추적: 수동 page_view 없음 (GA4 향상된 측정 페이지 로드 1회에 맡김)", not any(e["cmd"] == "event" and e["name"] == "page_view" for e in all_ev), all_ev)
    utms = [e for e in all_ev if e["cmd"] == "event" and e["name"] == "utm_landing"]
    check("추적: utm_landing 이벤트 1건", len(utms) == 1, all_ev)
    pv = utms[0]["params"] if utms else {}
    check("추적: utm_source=instagram · utm_medium=bio · utm_campaign=launch",
          pv.get("utm_source") == "instagram" and pv.get("utm_medium") == "bio" and pv.get("utm_campaign") == "launch", pv)
    check("추적: utm_landing language=ko · device_type=desktop", pv.get("language") == "ko" and pv.get("device_type") == "desktop", pv)
    check("추적: utm_landing page_location에 원래 UTM URL", "utm_source=instagram" in (pv.get("page_location") or ""), pv.get("page_location"))
    check("추적: app.js가 주소를 다시 쓴 뒤에도 UTM 유지", "utm_source=instagram" in (page.evaluate("location.search") or ""), page.evaluate("location.search"))

    click_affiliate_no_nav(page, page.locator("#products .card a.card-link").first)
    a, n = last_affiliate_event(page)
    check("추적: affiliate_click 이벤트 1건", n == 1, n)
    check("추적: item_name=계란 · category=fresh", a.get("item_name") == "계란" and a.get("category") == "fresh", a)
    check("추적: network=toss_shop", a.get("network") == "toss_shop", a)
    check("추적: language=ko · device_type=desktop", a.get("language") == "ko" and a.get("device_type") == "desktop", a)
    check("추적: page_path는 경로만 기록", a.get("page_path") in ("/", "/index.html"), a.get("page_path"))
    check("추적: link_url=계란 제휴 링크", a.get("link_url") == "https://toss.shopping/_m/vOjnOkpk", a.get("link_url"))

    # 판매처별 network 매핑: G마켓 · 알리 · 테무
    for kw, expected in [("대파", "gmarket"), ("올리브유", "aliexpress"), ("빨강땅콩", "temu")]:
        page.fill("#searchInput", kw)
        wait_summary(page, f"‘{kw}’ 검색 결과 1개")
        click_affiliate_no_nav(page, page.locator("#products .card a.card-link").first)
        a, n = last_affiliate_event(page)
        check(f"추적: '{kw}' 클릭 → network={expected}", a.get("network") == expected and a.get("item_name") == kw, a)
    check("추적: 검색 중에도 UTM 유지(?q=…&utm_source=…)", "q=" in page.evaluate("location.search") and "utm_source=instagram" in page.evaluate("location.search"), page.evaluate("location.search"))
    check("추적(데스크톱): 추적 외 외부 요청 0", len(external) == 0, external[:3])
    check("추적(데스크톱): 콘솔 에러 0", len(errors) == 0, errors[:3])
    ctx.close()

    # (b) UTM 없는 직접 방문 → utm_landing 미전송
    ctx, page, errors, external = new_page(browser, viewport=(1280, 800))
    page.goto(BASE + "/", wait_until="load")
    wait_cards_loaded(page)
    page.wait_for_timeout(200)
    events = [e for e in ga_events(page) if e["cmd"] == "event"]
    check("추적: UTM 없는 방문 → utm_landing 미전송", not any(e["name"] == "utm_landing" for e in events), events)
    ctx.close()

    # (c) 모바일(390×844) → device_type=mobile
    ctx, page, errors, external = new_page(browser, viewport=(390, 844), is_mobile=True, dsf=2)
    page.goto(BASE + "/?utm_source=tiktok&utm_medium=bio", wait_until="load")
    wait_cards_loaded(page)
    page.wait_for_timeout(200)
    pvs = [e for e in ga_events(page) if e["cmd"] == "event" and e["name"] == "utm_landing"]
    pv = pvs[0]["params"] if pvs else {}
    check("추적(모바일): utm_landing device_type=mobile · utm_source=tiktok", pv.get("device_type") == "mobile" and pv.get("utm_source") == "tiktok", pv)
    click_affiliate_no_nav(page, page.locator("#products .card a.card-link").first)
    a, n = last_affiliate_event(page)
    check("추적(모바일): affiliate_click device_type=mobile", n == 1 and a.get("device_type") == "mobile" and a.get("network") == "toss_shop", a)
    check("추적(모바일): 추적 외 외부 요청 0 · 콘솔 에러 0", len(external) == 0 and len(errors) == 0, (external[:3], errors[:3]))
    ctx.close()

    # (d) 일본어 /jp/ → language=ja · amazon_jp / aliexpress
    ctx, page, errors, external = new_page(browser, viewport=(1280, 900))
    page.goto(BASE + "/jp/index.html?utm_source=instagram&utm_medium=bio", wait_until="load")
    _wait_fn(page, "document.getElementById('resultSummary').textContent !== '商品を読み込んでいます…'")
    page.wait_for_timeout(200)
    pvs = [e for e in ga_events(page) if e["cmd"] == "event" and e["name"] == "utm_landing"]
    pv = pvs[0]["params"] if pvs else {}
    check("추적(jp): utm_landing language=ja · utm_source=instagram", pv.get("language") == "ja" and pv.get("utm_source") == "instagram", pv)
    click_affiliate_no_nav(page, page.locator('#products .card[data-store="amazon"] a.card-link').first)
    a, n = last_affiliate_event(page)
    check("추적(jp): Amazon 카드 클릭 → network=amazon_jp · language=ja", a.get("network") == "amazon_jp" and a.get("language") == "ja" and a.get("category") in ("fresh", "pantry", "kitchen"), a)
    check("추적(jp): page_path=/jp/index.html", a.get("page_path") == "/jp/index.html", a.get("page_path"))
    click_affiliate_no_nav(page, page.locator('#products .card[data-store="ali"] a.card-link').first)
    a, n = last_affiliate_event(page)
    check("추적(jp): AliExpress 카드 클릭 → network=aliexpress", a.get("network") == "aliexpress" and a.get("language") == "ja", a)
    check("추적(jp): 추적 외 외부 요청 0 · 콘솔 에러 0", len(external) == 0 and len(errors) == 0, (external[:3], errors[:3]))
    ctx.close()


def test_motion(browser):
    print("\n== 8. UI 모션 · 카운터 전환 · 마이크로 인터랙션 · reduced-motion ==")
    ctx, page, errors, external = new_page(browser, viewport=(1440, 900))
    page.goto(BASE + "/", wait_until="load")
    wait_cards_loaded(page)

    # 초기 로드: 요약·탭 카운트는 로딩 중 즉시 최종값 (로딩 카운트업으로 기다리게 하지 않음)
    check("모션: 초기 요약은 애니메이션 없이 즉시 '전체 상품 28개'", norm(page.inner_text("#resultSummary")) == "전체 상품 28개", page.inner_text("#resultSummary"))
    check("모션: 초기 탭 개수 즉시 28/10/10/8", tab_texts(page) == ["전체 28", "🥬 신선·냉장 10", "🥜 가공·견과·간식 10", "🍽️ 주방·밀폐용기 8"], tab_texts(page))

    # 카드 스태거 진입 (cardIn + 인덱스별 지연)
    anim = page.evaluate("""() => {
      const cards = Array.from(document.querySelectorAll('#products .card'));
      const cs = (el) => getComputedStyle(el);
      return {
        name: cs(cards[0]).animationName,
        duration: cs(cards[0]).animationDuration,
        delays: cards.slice(0, 5).map(c => cs(c).animationDelay),
        easing: cs(cards[0]).animationTimingFunction
      };
    }""")
    check("모션: 카드 진입 애니메이션 cardIn", anim["name"] == "cardIn", anim)
    check("모션: 카드 진입 스태거 지연이 순차 증가", len(set(anim["delays"])) == 5 and anim["delays"][0] == "0s", anim["delays"])
    check("모션: 카드 진입 시간 0.42s · 감속 곡선", anim["duration"] == "0.42s" and "cubic-bezier" in anim["easing"], anim)

    # 검색어 입력으로 결과 수가 바뀔 때 숫자 카운터가 중간값을 거쳐 전환 (탭 개수 + 결과 요약)
    res = page.evaluate("""() => new Promise(resolve => {
      const input = document.getElementById('searchInput');
      const freshCount = document.querySelector('.tab[data-cat="fresh"] .tab-count');
      const numEl = document.querySelector('#resultSummary .num');
      const counts = [], sums = [];
      const start = performance.now();
      input.value = '두부';
      input.dispatchEvent(new Event('input', {bubbles: true}));
      const tick = () => {
        counts.push(freshCount.textContent);
        sums.push(numEl ? numEl.textContent : '');
        if (performance.now() - start < 700) requestAnimationFrame(tick);
        else resolve({counts, sums, finalCount: freshCount.textContent, finalNum: numEl ? numEl.textContent : '', summary: document.getElementById('resultSummary').textContent,
                      bump: freshCount.classList.contains('is-bump'), gridNoEnter: document.getElementById('products').classList.contains('no-enter')});
      };
      requestAnimationFrame(tick);
    })""")
    c_nums = [int(s) for s in res["counts"] if s.isdigit()]
    s_nums = [int(s) for s in res["sums"] if s.isdigit()]
    check("모션: 탭 개수 카운터 10 → 1 중간값 경유", len(set(c_nums)) >= 3 and c_nums[0] == 10 and res["finalCount"] == "1", sorted(set(c_nums), reverse=True))
    check("모션: 결과 요약 숫자 카운터 28 → 1 중간값 경유", len(set(s_nums)) >= 3 and s_nums[0] == 28 and res["finalNum"] == "1", sorted(set(s_nums), reverse=True))
    check("모션: 카운터 전환 중 is-bump 팝 클래스", res["bump"] is True, res["bump"])
    check("모션: 최종 요약 '‘두부’ 검색 결과 1개'", norm(res["summary"]) == "‘두부’ 검색 결과 1개", res["summary"])
    check("모션: 목록이 바뀐 렌더는 스태거 진입(no-enter 없음)", res["gridNoEnter"] is False, res["gridNoEnter"])

    # 전환 직후 새 카드도 cardIn 스태거
    delay2 = page.evaluate("Array.from(document.querySelectorAll('#products .card')).slice(0, 3).map(c => getComputedStyle(c).animationName + '|' + getComputedStyle(c).animationDelay)")
    check("모션: 검색으로 바뀐 카드도 cardIn 적용", delay2[0].startswith("cardIn"), delay2)

    # 검색어로 목록이 그대로면 재진입 애니메이션 없음(깜빡임 방지)
    page.evaluate("() => { const i = document.getElementById('searchInput'); i.value = '  두부  '; i.dispatchEvent(new Event('input', {bubbles: true})); }")
    wait_summary(page, "‘두부’ 검색 결과 1개")
    noenter_same = page.evaluate("document.getElementById('products').classList.contains('no-enter')")
    check("모션: 결과 목록이 같으면 재진입 애니메이션 생략(no-enter=true)", noenter_same is True, noenter_same)

    # 카테고리 탭 전환: 스태거 진입 + 요약 숫자 전환 (탭 개수는 검색 풀 기준이라 그대로)
    page.click('.tab[data-cat="fresh"]')
    wait_summary(page, "🥬 신선·냉장 · ‘두부’ 검색 결과 1개")
    check("모션: 탭 전환 후 카드 cardIn + 스태거 지연", page.evaluate("(() => { const c = document.querySelector('#products .card'); const s = getComputedStyle(c); return s.animationName === 'cardIn' && document.getElementById('products').classList.contains('no-enter') === false; })()"))
    page.fill("#searchInput", "계란")
    wait_summary(page, "🥬 신선·냉장 · ‘계란’ 검색 결과 1개")
    page.wait_for_timeout(600)  # 카드 진입 애니메이션(cardIn) 종료 후 호버 측정

    # 마이크로 인터랙션: 호버 시 떠오름(translateY + scale) · 누름 시 눌림(scale) — 스프링 곡선
    trans = page.evaluate("(() => { const c = document.querySelector('#products .card'); const s = getComputedStyle(c); return {prop: s.transitionProperty, timing: s.transitionTimingFunction, dur: s.transitionDuration}; })()")
    check("모션: 카드 transition에 transform + 스프링 곡선", "transform" in trans["prop"] and "cubic-bezier(0.34, 1.56, 0.64, 1)" in trans["timing"], trans)
    card = page.locator("#products .card").first
    card.hover()
    page.wait_for_timeout(320)
    hover_tf = card.evaluate("el => getComputedStyle(el).transform")
    check("모션: 카드 호버 시 떠오름(translateY + scale)", hover_tf.startswith("matrix") and hover_tf != "none", hover_tf)
    page.mouse.move(5, 5)
    page.wait_for_timeout(320)
    rest_tf = card.evaluate("el => getComputedStyle(el).transform")
    check("모션: 호버 해제 시 제자리 복귀", rest_tf == "none", rest_tf)

    link = page.locator("#products a.card-link").first
    page.evaluate("""() => {
      window.__navBlock = (e) => {
        const a = e.target && e.target.closest ? e.target.closest('a.card-link') : null;
        if (a) e.preventDefault();
      };
      document.addEventListener('click', window.__navBlock, true);
    }""")
    box = link.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.wait_for_timeout(140)
    active_tf = link.evaluate("el => getComputedStyle(el).transform")
    page.mouse.up()
    page.wait_for_timeout(60)
    check("모션: 보러 가기 누름(active) 시 쫀득하게 축소", active_tf.startswith("matrix") and active_tf != "none", active_tf)

    # 배지·가격 계층 시인성
    vis = page.evaluate("""() => { const c = document.querySelector('#products .card');
      const pv = c.querySelector('.price-value'); const b = c.querySelector('.badge'); const pn = c.querySelector('.price-note');
      const ps = getComputedStyle(pv); const bs = getComputedStyle(b); const ns = getComputedStyle(pn);
      return {priceSize: parseFloat(ps.fontSize), priceColor: ps.color, priceWeight: ps.fontWeight, badgeShadow: bs.boxShadow, badgeSize: parseFloat(bs.fontSize), noteColor: ns.color}; }""")
    check("모션: 가격 가시성 — 1.02rem(16.32px) · 굵기 800 · 진한 잉크색", abs(vis["priceSize"] - 16.32) < 0.2 and vis["priceWeight"] == "800" and vis["priceColor"] == "rgb(30, 41, 59)", vis)
    check("모션: 배지 시인성 — 0.72rem(11.52px) + 내부 링 그림자", abs(vis["badgeSize"] - 11.52) < 0.2 and vis["badgeShadow"] != "none", vis)

    check("모션: 콘솔 에러 0", len(errors) == 0, errors[:3])
    check("모션: 외부 요청 0", len(external) == 0, external[:3])
    ctx.close()

    # prefers-reduced-motion: reduce → 즉시 전환 · 카드 애니메이션 없음
    ctx, page, errors, external = new_page(browser, viewport=(1440, 900), reduced_motion="reduce")
    page.goto(BASE + "/", wait_until="load")
    wait_cards_loaded(page)
    rm_anim = page.evaluate("getComputedStyle(document.querySelector('#products .card')).animationName")
    check("reduced-motion: 카드 진입 애니메이션 없음", rm_anim == "none", rm_anim)
    res = page.evaluate("""() => new Promise(resolve => {
      const input = document.getElementById('searchInput');
      const freshCount = document.querySelector('.tab[data-cat="fresh"] .tab-count');
      const numEl = document.querySelector('#resultSummary .num');
      const seen = [];
      input.value = '두부';
      input.dispatchEvent(new Event('input', {bubbles: true}));
      requestAnimationFrame(() => { seen.push([freshCount.textContent, numEl.textContent]); resolve({seen, summary: document.getElementById('resultSummary').textContent, count: freshCount.textContent}); });
    })""")
    check("reduced-motion: 검색 직후 다음 프레임에 바로 최종 숫자로 전환", res["count"] == "1" and res["seen"] == [["1", "1"]], res)
    check("reduced-motion: 요약 문구 즉시 최종값", norm(res["summary"]) == "‘두부’ 검색 결과 1개", res["summary"])
    check("reduced-motion: 콘솔 에러 0", len(errors) == 0, errors[:3])
    ctx.close()



def main():
    os.makedirs(SHOTS, exist_ok=True)
    os.makedirs(BROWSER_DIR, exist_ok=True)
    test_static_files()
    test_seo()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        test_desktop(browser)
        test_links_priority(browser)
        test_responsive(browser)
        test_privacy(browser)
        test_tracking(browser)
        test_motion(browser)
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
