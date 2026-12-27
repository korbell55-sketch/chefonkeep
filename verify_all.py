#!/usr/bin/env python3
"""쉐프온킵 (ChefOnKeep) 전수 검증 스크립트 — '스크립트 + AI 분업' 자동 검수 (OpenCodeReview 원리)

배포 전(로컬)과 배포 후(라이브) 같은 검사를 그대로 다시 돌려, 기계가 판정할 수 있는 항목은
코드가 100% 전수 검사하고 사람·AI 는 실패 항목과 주관적 품질에만 집중합니다.

사용법:
  python3 work/chefonkeep/verify_all.py               # 배포 전: 로컬 파일 + 로컬 HTTP 서버 검사
  python3 work/chefonkeep/verify_all.py --live        # 배포 후: GitHub Pages 라이브 URL 검사
  python3 work/chefonkeep/verify_all.py --base URL    # 다른 기준 URL 검사 (끝에 / 필요)

검사 범위:
  1. 한국어 상품 28종 — 제휴 링크 28개 존재·누락·형식(알리/테무/토스쇼핑/G마켓)·판매처 일치·중복
  2. 일본어 상품 28종 — Amazon.co.jp 18종(ASIN·tag=chefonkeep-22) + AliExpress 검색 10종(템플릿)
  3. 페이지·자산 HTTP 200 — 개인정보처리방침(한·일), 추적/앱/스타일, sitemap·robots·OG
  4. GA4(G-MF7DFGFS0F) — track.js, 로드 순서, CSP 허용, affiliate_click·utm_landing, 방침 고지
  5. 금지 문구 부재 — 미가입 쿠팡 파트너스·coupang 링크·미연결 표시·placeholder
  6. 기존 기능 보존 — 푸터 제휴 고지·문의·hreflang·JSON-LD·탭/검색 DOM·페이지네이션 없음
  7. UI 모션·접근성 — 카운터(rAF·prefers-reduced-motion), 카드 스태거(cardIn), 스프링 마이크로 인터랙션
  8. 데이터 무결성 — 한·일 상품 id/카테고리 분포, 링크 우선순위 해석 결과 28/28

종료 코드: 실패 0건이면 0, 하나라도 있으면 1.
결과: verify_all_{local|live}.log · verify_all_{local|live}.json
"""
import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
LIVE_BASE = "https://korbell55-sketch.github.io/chefonkeep/"
GA_ID = "G-MF7DFGFS0F"
UA = "Mozilla/5.0 (compatible; pickle-chefonkeep-verify/1.0)"

LEGAL_KO_1 = "이 페이지는 제휴마케팅이 포함된 광고로, 알리익스프레스 어필리에이트·테무·토스쇼핑 쉐어링크·G마켓(링크프라이스) 활동의 일환입니다. 링크를 통한 구매 시 일정액의 수수료를 제공받을 수 있습니다."
LEGAL_KO_2 = "표시 가격은 참고용이며 실제 가격·배송비는 각 쇼핑몰에서 확인하세요."

# 판매처별 한국어 제휴 링크 형식
KO_LINK_FORMATS = {
    "ali": re.compile(r"^https://s\.click\.aliexpress\.com/e/[A-Za-z0-9_]+$"),
    "temu": re.compile(r"^https://temu\.to/k/[a-z0-9]+$"),
    "toss": re.compile(r"^https://toss\.shopping/_m/[A-Za-z0-9]+$"),
    "gmarket": re.compile(
        r"^https://bestmore\.net/click\.php\?m=gmarket&a=A100712946&l=9999&l_cd1=3&l_cd2=0"
        r"&tu=https%3A%2F%2Fwww\.gmarket\.co\.kr%2Fn%2Fsearch%3Fkeyword%3D.+"
    ),
}
KO_STORE_COUNTS = {"ali": 5, "temu": 5, "toss": 6, "gmarket": 12}
AMAZON_FORMAT = re.compile(r"^https://www\.amazon\.co\.jp/dp/([A-Z0-9]{10})\?tag=chefonkeep-22$")
ALI_JA_TEMPLATE = "https://ja.aliexpress.com/w/wholesale-{q}.html"
ALI_APPROVED = ["olive-oil", "pasta", "almond", "silicone-container", "measuring-cup"]

FORBIDDEN_IN_HTML = ["쿠팡 파트너스", "쿠팡", "coupang", "Coupang", "link.coupang.com", "미가입", "준비 중", "coming soon"]

results = []


def check(section, name, cond, detail=""):
    ok = bool(cond)
    results.append({"section": section, "name": name, "ok": ok, "detail": "" if ok else str(detail)[:500]})
    print(("PASS " if ok else "FAIL ") + f"[{section}] " + name + ((" :: " + str(detail)[:300]) if (detail and not ok) else ""), flush=True)
    return ok


class HttpSource:
    """로컬 정적 서버 또는 라이브 URL 에서 텍스트/바이트를 가져옵니다. 결과는 캐시."""

    def __init__(self, base):
        self.base = base.rstrip("/") + "/"
        self.cache = {}

    def get(self, path, binary=False):
        key = (path, binary)
        if key in self.cache:
            return self.cache[key]
        url = urllib.parse.urljoin(self.base, path) if path else self.base
        sep = "&" if "?" in url else "?"
        url += f"{sep}_v={int(time.time() * 1000)}"
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                status, body, ctype = r.status, r.read(), r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            status, body, ctype = e.code, e.read(), e.headers.get("Content-Type", "")
        except Exception as e:  # 네트워크 오류
            status, body, ctype = 0, str(e).encode("utf-8"), ""
        out = (status, body if binary else body.decode("utf-8", "replace"), ctype)
        self.cache[key] = out
        return out

    def text(self, path):
        st, body, _ = self.get(path)
        return st, body


def start_local_server():
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=ROOT, **kw)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def js_encode(value):
    """encodeURIComponent 와 같은 인코딩 (앱의 searchTemplates.{q} 대체와 동일)."""
    return urllib.parse.quote(str(value), safe="-_.!~*'()")


def resolve_link(product, links_doc):
    """app.js/jp/app.js 의 링크 우선순위: links[id] → searchTemplates[store] → product.url → '#'."""
    overrides = links_doc.get("links") or {}
    url = overrides.get(product["id"])
    if isinstance(url, str) and re.match(r"^https?://", url.strip()):
        return url.strip(), "override"
    tpl = (links_doc.get("searchTemplates") or {}).get(product.get("store", ""))
    if isinstance(tpl, str) and tpl:
        return tpl.replace("{q}", js_encode(product.get("keyword") or product.get("name") or "")), "template"
    if isinstance(product.get("url"), str) and re.match(r"^https?://", product["url"].strip()):
        return product["url"].strip(), "product"
    return "#", "none"


def main():
    ap = argparse.ArgumentParser(description="쉐프온킵 전수 검증 (로컬/라이브)")
    ap.add_argument("--live", action="store_true", help="배포된 GitHub Pages 라이브 URL 검사")
    ap.add_argument("--base", default="", help="기준 URL (기본: 라이브는 GitHub Pages, 로컬은 내장 HTTP 서버)")
    args = ap.parse_args()

    mode = "live" if (args.live or args.base) else "local"
    srv = None
    if args.base:
        base = args.base
    elif args.live:
        base = LIVE_BASE
    else:
        srv, base = start_local_server()

    src = HttpSource(base)
    print(f"== 쉐프온킵 전수 검증 · mode={mode} · base={base} · {time.strftime('%Y-%m-%d %H:%M:%S')} ==\n")

    # ---------- 리소스 로드 (HTTP) ----------
    st_ko, html_ko = src.text("")
    st_jp, html_jp = src.text("jp/")
    st_priv_ko, priv_ko = src.text("privacy-fridge-chef.html")
    st_priv_jp, priv_jp = src.text("jp/privacy-fridge-chef.html")
    st_track, track_js = src.text("assets/track.js")
    st_css, style_css = src.text("assets/style.css")
    st_app_ko, app_ko = src.text("assets/app.js")
    st_app_jp, app_jp = src.text("jp/app.js")
    st_prod, prod_raw = src.text("data/products.json")
    st_links, links_raw = src.text("data/links.json")
    st_prodj, prodj_raw = src.text("data/products-ja.json")
    st_linksj, linksj_raw = src.text("data/links-ja.json")
    st_sitemap, sitemap_raw = src.text("sitemap.xml")
    st_robots, robots_txt = src.text("robots.txt")
    st_favicon, _, _ = src.get("favicon.svg", binary=True)
    st_og, og_body, _ = src.get("assets/og-image.png", binary=True)
    st_gv, gv_txt = src.text("google6cd08f61aba7bcab.html")

    def load_json(status, raw, label):
        try:
            return json.loads(raw) if status == 200 else None
        except Exception as e:
            check("자원", f"{label} JSON 파싱", False, e)
            return None

    prod_doc = load_json(st_prod, prod_raw, "products.json")
    links_doc = load_json(st_links, links_raw, "links.json")
    prodj_doc = load_json(st_prodj, prodj_raw, "products-ja.json")
    linksj_doc = load_json(st_linksj, linksj_raw, "links-ja.json")
    products = (prod_doc or {}).get("products", [])
    products_ja = (prodj_doc or {}).get("products", [])
    links = links_doc or {}
    links_ja = linksj_doc or {}

    # ---------- 1. 한국어 상품 28종 · 제휴 링크 28개 ----------
    S = "1.한국어-링크"
    check(S, "products.json 28종", len(products) == 28, len(products))
    pids = [p.get("id") for p in products]
    check(S, "상품 id 28개 고유", len(set(pids)) == 28 and all(pids), pids)
    cats = [p.get("category") for p in products]
    check(S, "카테고리 분포 10/10/8", (cats.count("fresh"), cats.count("pantry"), cats.count("kitchen")) == (10, 10, 8), cats)
    bad_fields = [p.get("id") for p in products if not (p.get("name") and p.get("desc") and p.get("price") and p.get("priceNote") == "2026-12 참고" and str(p.get("url", "")).startswith("https://"))]
    check(S, "모든 상품 필수 필드·참고가·https url", not bad_fields, bad_fields)

    ko_links = links.get("links") or {}
    missing = sorted(set(pids) - set(ko_links))
    extra = sorted(set(ko_links) - set(pids))
    check(S, "links.json links 28종 전부 존재 (누락 0·추가 0)", len(ko_links) == 28 and not missing and not extra, {"missing": missing, "extra": extra})
    empty_links = [k for k, v in ko_links.items() if not isinstance(v, str) or not v.strip() or v.strip() == "#" or not v.startswith("https://")]
    check(S, "28개 링크 모두 비어있지 않은 https (빈 값·# 없음)", not empty_links, empty_links)
    check(S, "링크 중복 없음 (28개 고유)", len(set(ko_links.values())) == 28, 28 - len(set(ko_links.values())))

    fmt_bad = []
    for p in products:
        pid, store = p.get("id"), p.get("store")
        url = (ko_links.get(pid) or "").strip()
        pat = KO_LINK_FORMATS.get(store)
        if pat is None or not pat.match(url):
            fmt_bad.append({"id": pid, "store": store, "url": url[:100]})
    check(S, "판매처별 링크 형식 전수 일치 (알리·테무·토스쇼핑·G마켓)", not fmt_bad, fmt_bad)

    store_counts = {k: sum(1 for p in products if p.get("store") == k) for k in KO_STORE_COUNTS}
    check(S, "판매처 분포 5/5/6/12 (알리·테무·토스쇼핑·G마켓)", store_counts == KO_STORE_COUNTS, store_counts)

    resolved_ko = [resolve_link(p, links) for p in products]
    check(S, "앱 링크 해석 28/28 = override(실제 제휴 링크)", all(r[1] == "override" and r[0].startswith("https://") for r in resolved_ko),
          [(p["id"], r[1]) for p, r in zip(products, resolved_ko) if r[1] != "override"])
    check(S, "해석된 링크가 links.json 값과 28/28 일치", all(r[0] == ko_links.get(p["id"]) for p, r in zip(products, resolved_ko)))

    details = links.get("details") or {}
    check(S, "details 28종 기록", set(details) == set(pids), sorted(set(pids) - set(details)))
    connected = (links.get("meta") or {}).get("affiliate", {}).get("connected", [])
    check(S, "제휴 플랫폼 4곳 연결 기록", {c.get("key") for c in connected} == {"aliexpress", "temu", "toss-sharelink", "linkprice-gmarket"}, [c.get("key") for c in connected])
    check(S, "연결 기록 productCount 합계 = 28", sum(int(c.get("productCount", 0)) for c in connected) == 28, [c.get("productCount") for c in connected])

    # ---------- 2. 일본어 상품 28품 · Amazon 18 + AliExpress 10 ----------
    S = "2.일본어-링크"
    check(S, "products-ja.json 28품", len(products_ja) == 28, len(products_ja))
    pj_ids = [p.get("id") for p in products_ja]
    check(S, "일본어 상품 id 28개 고유 · 한국어와 동일 집합", len(set(pj_ids)) == 28 and set(pj_ids) == set(pids), sorted(set(pids) ^ set(pj_ids)))
    cats_j = [p.get("category") for p in products_ja]
    check(S, "일본어 카테고리 분포 10/10/8", (cats_j.count("fresh"), cats_j.count("pantry"), cats_j.count("kitchen")) == (10, 10, 8), cats_j)

    amazon_ids = sorted(p["id"] for p in products_ja if p.get("store") == "amazon")
    ali_ids = sorted(p["id"] for p in products_ja if p.get("store") == "ali")
    check(S, "Amazon.co.jp 18품 · AliExpress 10품", len(amazon_ids) == 18 and len(ali_ids) == 10, (len(amazon_ids), len(ali_ids)))
    jl = links_ja.get("links") or {}
    check(S, "links-ja.json links 18품 = Amazon 상품과 정확히 일치", set(jl) == set(amazon_ids) and len(jl) == 18, {"missing": sorted(set(amazon_ids) - set(jl)), "extra": sorted(set(jl) - set(amazon_ids))})

    amz_bad, asins = [], []
    for pid in amazon_ids:
        url = str(jl.get(pid, "")).strip()
        m = AMAZON_FORMAT.match(url)
        if not m:
            amz_bad.append({"id": pid, "url": url[:100]})
        else:
            asins.append(m.group(1))
    check(S, "Amazon 18개 링크 형식 — /dp/{ASIN}?tag=chefonkeep-22", not amz_bad, amz_bad)
    check(S, "ASIN 18개 서로 다름", len(asins) == 18 and len(set(asins)) == 18, len(set(asins)))

    tpl_ali = (links_ja.get("searchTemplates") or {}).get("ali")
    check(S, "searchTemplates.ali = ja.aliexpress 검색 템플릿", tpl_ali == ALI_JA_TEMPLATE, tpl_ali)
    ali_bad = []
    for p in products_ja:
        if p.get("store") != "ali":
            continue
        url, source = resolve_link(p, links_ja)
        kw = js_encode(p.get("keyword") or p.get("name") or "")
        ok = (source == "template" and url.startswith("https://ja.aliexpress.com/w/wholesale-")
              and url.endswith(".html") and "{q}" not in url and kw in url)
        if not ok:
            ali_bad.append({"id": p["id"], "url": url[:120], "source": source})
    check(S, "AliExpress 검색 10개 링크 형식 · 누락 없음", not ali_bad and len(ali_ids) == 10, ali_bad)

    resolved_ja = [(p, resolve_link(p, links_ja)) for p in products_ja]
    check(S, "일본어 링크 해석 28/28 https (override 18 + template 10)",
          all(r[0].startswith("https://") for _, r in resolved_ja)
          and sum(1 for _, r in resolved_ja if r[1] == "override") == 18
          and sum(1 for _, r in resolved_ja if r[1] == "template") == 10,
          {"override": sum(1 for _, r in resolved_ja if r[1] == "override"), "template": sum(1 for _, r in resolved_ja if r[1] == "template"), "none": [p["id"] for p, r in resolved_ja if r[1] == "none"]})
    check(S, "일본어 링크 중복 없음 (28개 고유)", len({r[0] for _, r in resolved_ja}) == 28, 28 - len({r[0] for _, r in resolved_ja}))
    approved = (links_ja.get("meta") or {}).get("affiliate", {}).get("aliexpressApprovedLinks") or {}
    check(S, "AliExpress 승인 5종 링크 meta에 보관", set(approved) == set(ALI_APPROVED) and all(str(v).startswith("https://s.click.aliexpress.com/e/") for v in approved.values()), sorted(approved))

    # ---------- 3. 페이지·자산 HTTP 200 ----------
    S = "3.HTTP-200"
    check(S, "한국어 홈 / → 200", st_ko == 200 and "쉐프온킵" in html_ko, st_ko)
    check(S, "일본어 홈 /jp/ → 200", st_jp == 200 and "シェフオンキープ" in html_jp, st_jp)
    check(S, "한국어 개인정보처리방침 → 200", st_priv_ko == 200 and "개인정보처리방침" in priv_ko, st_priv_ko)
    check(S, "일본어 프라이버시 폴리시 → 200", st_priv_jp == 200 and "プライバシーポリシー" in priv_jp, st_priv_jp)
    check(S, "assets/style.css → 200", st_css == 200 and len(style_css) > 1000, st_css)
    check(S, "assets/app.js → 200", st_app_ko == 200 and len(app_ko) > 1000, st_app_ko)
    check(S, "jp/app.js → 200", st_app_jp == 200 and len(app_jp) > 1000, st_app_jp)
    check(S, "assets/track.js → 200", st_track == 200 and len(track_js) > 500, st_track)
    check(S, "data JSON 4종 → 200", all(s == 200 for s in (st_prod, st_links, st_prodj, st_linksj)), (st_prod, st_links, st_prodj, st_linksj))
    check(S, "favicon.svg → 200", st_favicon == 200, st_favicon)
    check(S, "assets/og-image.png → 200 (PNG)", st_og == 200 and og_body[:8] == b"\x89PNG\r\n\x1a\n", (st_og, len(og_body)))
    check(S, "sitemap.xml → 200 · 유효 XML", st_sitemap == 200 and sitemap_raw.lstrip().startswith("<?xml"), st_sitemap)
    check(S, "robots.txt → 200 · Sitemap 줄", st_robots == 200 and "Sitemap: https://korbell55-sketch.github.io/chefonkeep/sitemap.xml" in robots_txt, st_robots)
    check(S, "Google 소유권 확인 파일 일치", st_gv == 200 and gv_txt.strip() == "google-site-verification: google6cd08f61aba7bcab.html", gv_txt[:80])

    try:
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        root = ET.fromstring(sitemap_raw)
        locs = [u.find("s:loc", ns).text for u in root.findall("s:url", ns)]
    except Exception as e:
        locs = []
        check(S, "sitemap.xml 파싱", False, e)
    want_locs = [LIVE_BASE, LIVE_BASE + "jp/", LIVE_BASE + "?cat=fresh", LIVE_BASE + "?cat=pantry", LIVE_BASE + "?cat=kitchen",
                 LIVE_BASE + "privacy-fridge-chef.html", LIVE_BASE + "jp/privacy-fridge-chef.html"]
    check(S, "sitemap URL 7개 = 홈·/jp/·카테고리3·방침2", locs == want_locs, locs)

    # ---------- 4. GA4 ----------
    S = "4.GA4"
    check(S, f"track.js 측정 ID {GA_ID}", GA_ID in track_js)
    check(S, "track.js gtag.js?id= 로드·config", "googletagmanager.com/gtag/js?id=" in track_js and "'config'" in track_js)
    check(S, "track.js affiliate_click + 파라미터", all(k in track_js for k in ["affiliate_click", "item_name", "item_id", "category", "network", "language", "device_type", "page_path", "link_url", "link_source"]))
    check(S, "track.js utm_landing + utm_source/medium/campaign", all(k in track_js for k in ["utm_landing", "utm_source", "utm_medium", "utm_campaign"]))
    check(S, "track.js 수동 page_view 미전송 (중복 집계 방지)", "gtag('event', 'page_view'" not in track_js)
    check(S, "track.js 네트워크 매핑 6종", all(k in track_js for k in ["aliexpress", "temu", "toss_shop", "gmarket", "amazon_jp", "coupang"]))
    for label, html in (("ko", html_ko), ("jp", html_jp)):
        check(S, f"{label} index: track.js 로드 (app.js보다 먼저)", "track.js" in html and "app.js" in html and html.index("track.js") < html.index("app.js"))
        m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', html)
        csp = m.group(1) if m else ""
        check(S, f"{label} index: CSP script-src googletagmanager 허용", "script-src 'self' https://www.googletagmanager.com" in csp, csp[:120])
        check(S, f"{label} index: CSP connect-src google-analytics 허용", "https://*.google-analytics.com" in csp and "https://*.analytics.google.com" in csp, csp[:120])
        check(S, f"{label} index: CSP img-src googletagmanager 허용", "img-src 'self' data: https://*.google-analytics.com https://www.googletagmanager.com" in csp, csp[:160])
    check(S, "ko 방침: Google Analytics·_ga 고지", "Google Analytics" in priv_ko and "_ga" in priv_ko)
    check(S, "jp 방침: Google Analytics·_ga 고지", "Google Analytics" in priv_jp and "_ga" in priv_jp)
    check(S, "app.js (ko/jp): UTM 유지 파라미터 8종", all(all(k in js for k in ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id", "gclid", "fbclid"]) for js in (app_ko, app_jp)))

    # ---------- 5. 금지 문구 부재 ----------
    S = "5.금지문구"
    pages = {"ko 홈": html_ko, "jp 홈": html_jp, "ko 방침": priv_ko, "jp 방침": priv_jp}
    for label, html in pages.items():
        hits = [w for w in FORBIDDEN_IN_HTML if w in html]
        check(S, f"{label}: 금지 문구 없음 (미가입 쿠팡 파트너스·coupang 등)", not hits, hits)
    footer_ko = html_ko[html_ko.index('<footer class="site-footer">'):html_ko.index("</footer>")] if "</footer>" in html_ko else ""
    check(S, "ko 푸터: 쿠팡/coupang 없음", "쿠팡" not in footer_ko and "coupang" not in footer_ko.lower(), footer_ko[:120])
    check(S, "ko 푸터: 연결된 4곳만 고지", all(k in footer_ko for k in ["알리익스프레스 어필리에이트", "테무", "토스쇼핑 쉐어링크", "G마켓(링크프라이스)"]))
    links_with_coupang = [k for k, v in ko_links.items() if "coupang.com" in str(v)] + [k for k, v in jl.items() if "coupang.com" in str(v)]
    check(S, "어느 상품 링크에도 coupang.com 없음", not links_with_coupang, links_with_coupang)
    store_coupang = [p["id"] for p in products + products_ja if p.get("store") == "coupang"]
    check(S, "상품 데이터에 store=coupang 0건", not store_coupang, store_coupang)
    placeholder = [k for k, v in list(ko_links.items()) + list(jl.items()) if re.search(r"example\.com|YOUR_|TEST|placeholder|XXXX", str(v), re.I)]
    check(S, "링크에 placeholder/예시 URL 없음", not placeholder, placeholder)

    # ---------- 6. 기존 기능 100% 보존 ----------
    S = "6.기존기능"
    check(S, "ko 홈: 푸터 제휴 고지 문구 1", LEGAL_KO_1 in html_ko)
    check(S, "ko 홈: 푸터 참고가 고지 문구 2", LEGAL_KO_2 in html_ko)
    check(S, "ko 홈: 개인정보처리방침 링크 ./privacy-fridge-chef.html", 'href="./privacy-fridge-chef.html"' in html_ko and "개인정보처리방침" in html_ko)
    check(S, "ko 홈: 문의 메일·운영 위테크온", 'href="mailto:korbell55@gmail.com"' in html_ko and "위테크온 (WeTechOn)" in html_ko)
    check(S, "ko 홈: 日本語版 링크 ./jp/ · hreflang ko/ja/x-default", 'href="./jp/"' in html_ko and all(f'hreflang="{x}"' in html_ko for x in ("ko", "ja", "x-default")))
    check(S, "ko 홈: 검색창·탭 4개·빈 상태·로드 에러 DOM", all(x in html_ko for x in ['id="searchInput"', 'data-cat="all"', 'data-cat="fresh"', 'data-cat="pantry"', 'data-cat="kitchen"', 'id="emptyState"', 'id="loadError"', 'id="resultSummary"']))
    check(S, "ko 홈: 실행형 인라인 스크립트 없음 (JSON-LD 제외)", not re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*type=\"application/ld\+json\")[^>]*>", html_ko))
    check(S, "ko 홈: 인라인 style 속성 없음 (CSP style-src 'self')", 'style="' not in html_ko and 'style="' not in html_jp)
    check(S, "ko 홈: JSON-LD 2블록 유효 · numberOfItems=28", len(re.findall(r'<script type="application/ld\+json">', html_ko)) == 2 and '"numberOfItems": 28' in html_ko)
    try:
        ld = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html_ko, re.S)]
        names = [e.get("name") for e in ld[1].get("itemListElement", [])]
        check(S, "JSON-LD ItemList 28종 이름·순서 = products.json", names == [p["name"] for p in products] and len(names) == 28, names[:3])
    except Exception as e:
        check(S, "JSON-LD ItemList 파싱", False, e)
    check(S, "jp 홈: アフィリエイト広告（PR） 고지", "アフィリエイト広告" in html_jp and "PR" in html_jp)
    check(S, "jp 홈: Amazonアソシエイト表示 · chefonkeep-22 · プライバシーポリシー 링크", "Amazonのアソシエイトとして" in html_jp and "chefonkeep-22" in html_jp and 'href="./privacy-fridge-chef.html"' in html_jp)
    check(S, "jp 홈: 韓国語版 ../ 링크 · hreflang ja/ko", 'href="../"' in html_jp and 'hreflang="ja"' in html_jp and 'hreflang="ko"' in html_jp)
    check(S, "방침 한·일 상호 hreflang (ko↔ja)", 'hreflang="ja"' in priv_ko and 'hreflang="ko"' in priv_jp)
    check(S, "한·일 방침 문의 메일 korbell55@gmail.com", "korbell55@gmail.com" in priv_ko and "korbell55@gmail.com" in priv_jp)

    # ---------- 7. UI 모션·접근성 (이번 업그레이드) ----------
    S = "7.모션·접근성"
    check(S, "style.css: 카드 진입 @keyframes cardIn", "@keyframes cardIn" in style_css)
    check(S, "style.css: 스태거 지연 nth-child 규칙", ".card:nth-child(1)" in style_css and ".card:nth-child(n+13)" in style_css)
    check(S, "style.css: 카운터 팝 @keyframes countPop · .is-bump", "@keyframes countPop" in style_css and ".tab-count.is-bump" in style_css and ".result-summary .num.is-bump" in style_css)
    check(S, "style.css: 스프링 이징 토큰 --ease-spring", "--ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1)" in style_css)
    check(S, "style.css: 호버 떠오름·active 눌림 (card/card-link)", ".card:hover" in style_css and "translateY(-4px) scale(1.012)" in style_css and ".card:active" in style_css and ".card-link:active" in style_css)
    check(S, "style.css: 터치 기기 @media (hover: none) press 피드백", "@media (hover: none)" in style_css and ".card-link:active" in style_css.split("@media (hover: none)")[1][:600])
    check(S, "style.css: no-enter 시 재진입 애니메이션 생략", ".product-grid.no-enter .card { animation: none; }" in style_css)
    check(S, "style.css: prefers-reduced-motion — 애니메이션 제거·지연 0", "prefers-reduced-motion: reduce" in style_css and "animation: none !important" in style_css and "animation-delay: 0ms !important" in style_css)
    for label, js in (("ko app.js", app_ko), ("jp app.js", app_jp)):
        check(S, f"{label}: prefers-reduced-motion 분기", "prefers-reduced-motion: reduce" in js and "prefersReducedMotion" in js)
        check(S, f"{label}: rAF 카운터 (easeOutCubic · 380ms)", "requestAnimationFrame" in js and "easeOutCubic" in js and "COUNT_DURATION_MS = 380" in js)
        check(S, f"{label}: 첫 렌더 즉시 표시 (로딩 애니메이션 없음)", "const first = prev === undefined" in js and "if (first || prefersReducedMotion() || prev === target)" in js)
        check(S, f"{label}: 카운터 최종값 스냅 (중간값이 목표 선점 안 함)", "Math.min(to - 1, Math.floor(raw))" in js and "Math.max(to + 1, Math.ceil(raw))" in js)
        check(S, f"{label}: 카드 스태거 신호 (signature · forceCardEntrance · no-enter)", "lastSignature" in js and "forceCardEntrance" in js and "classList.toggle('no-enter'" in js)
        check(S, f"{label}: innerHTML 미사용 (textContent만)", "innerHTML" not in js and "insertAdjacentHTML" not in js)
    check(S, "track.js: innerHTML 미사용", "innerHTML" not in track_js)

    # ---------- 8. 데이터 무결성 ----------
    S = "8.데이터"
    check(S, "한·일 상품 설명·가격·이모지 채워짐", all(p.get("desc") and p.get("price") and p.get("emoji") for p in products + products_ja))
    check(S, "제휴 고지 필수어 — JP 카드 배지 PR은 jp/app.js가 붙임", "PR · " in app_jp)
    check(S, "ko/jp index 외부 CDN 없음 (canonical·alternate 제외)", not re.findall(r'(?:src|href)="https?://[^"]+', re.sub(r'<link rel="(?:canonical|alternate)"[^>]*>', '', html_ko)))
    check(S, "style.css 외부 URL·@import 없음", "url(http" not in style_css and "@import" not in style_css)

    # ---------- 결과 ----------
    passed = sum(1 for r in results if r["ok"])
    failed = [r for r in results if not r["ok"]]
    print("\n================ 결과 ================")
    print(f"mode={mode} · PASS {passed} / FAIL {len(failed)} / TOTAL {len(results)}")
    for r in failed:
        print("  FAIL:", r["section"], "·", r["name"], "::", r["detail"])

    suffix = "live" if mode == "live" else "local"
    log_path = os.path.join(ROOT, f"verify_all_{suffix}.log")
    json_path = os.path.join(ROOT, f"verify_all_{suffix}.json")
    with open(log_path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(("PASS " if r["ok"] else "FAIL ") + f"[{r['section']}] " + r["name"] + ((" :: " + r["detail"]) if r["detail"] else "") + "\n")
        f.write(f"\nmode={mode} base={base} · PASS {passed} / FAIL {len(failed)} / TOTAL {len(results)}\n")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"mode": mode, "base": base, "checkedAt": time.strftime("%Y-%m-%d %H:%M:%S"), "passed": passed, "failed": len(failed), "total": len(results), "results": results}, f, ensure_ascii=False, indent=2)
    print(f"saved: {log_path} · {json_path}")
    if srv is not None:
        srv.shutdown()
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
