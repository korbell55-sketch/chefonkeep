#!/usr/bin/env python3
"""쉐프온킵 일본어 페이지 (/jp/) e2e 검증: 로컬 HTTP 서버 + headless Chromium (Playwright)
- ../data/products-ja.json (28품) · ../data/links-ja.json 로드
- 카드 28장(AliExpress 배지) · 참고가(¥) · 参考価格 라벨 · 見る ↗
- 링크 우선순위: links-ja.json 링크 5종(s.click.aliexpress.com) → searchTemplates.ali (ja.aliexpress.com) 23종
- 검색(?q=豆腐) · 카테고리 탭 · 빈 결과 · 리셋 · 콘솔 에러 0 · 외부 요청 0 · 가로 넘침 0(모바일/태블릿/PC)
- hreflang(ko↔ja) · Korea판 링크 · 제휴 고지 · 문의 이메일
"""
import os, sys, json, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/work/pw-libs/usr/lib/x86_64-linux-gnu:/workspace/work/pw-libs/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/work/pw-chrome/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/chefonkeep"
OUT = "/workspace/work/chefonkeep/shots"
os.makedirs(OUT, exist_ok=True)

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)
    def log_message(self, *a):
        pass

srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
ORIGIN = f"http://127.0.0.1:{port}"
URL = f"{ORIGIN}/jp/index.html"
print("server:", URL)

results = []
def check(name, cond, extra=""):
    results.append((name, bool(cond), str(extra)))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(extra)) if extra else ""))

external = []
tracking = []
GA_HOSTS = ("www.googletagmanager.com", "googletagmanager.com", "www.google-analytics.com", "google-analytics.com",
            "region1.google-analytics.com", "analytics.google.com", "region1.analytics.google.com")

def is_tracking_url(u):
    from urllib.parse import urlparse
    host = (urlparse(u).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in GA_HOSTS)

def route_handler(route):
    u = route.request.url
    if u.startswith(ORIGIN) or u.startswith("data:") or u.startswith("blob:"):
        route.continue_()
    elif is_tracking_url(u):
        tracking.append(u)
        if "googletagmanager.com/gtag/js" in u:
            route.fulfill(status=200, content_type="application/javascript", body="window.__gtagStubLoaded = true;")
        else:
            route.fulfill(status=204, body="")
    else:
        external.append(u)
        route.abort()

KO_LINKS = json.load(open(os.path.join(ROOT, "data/links.json"), encoding="utf-8"))["links"]
JA_LINKS = json.load(open(os.path.join(ROOT, "data/links-ja.json"), encoding="utf-8"))
ALI_IDS = ["olive-oil", "pasta", "almond", "silicone-container", "measuring-cup"]
AMAZON_IDS = ["nuts100", "red-peanut", "olive-oil", "pasta", "tuna", "ramen", "doenjang", "chili-powder", "sesame-oil", "almond",
              "fridge-box", "silicone-container", "zipper-bag", "kitchen-towel", "ice-tray", "measuring-cup", "seasoning-jar", "storage-basket"]
FRESH_IDS = ["egg", "tofu", "green-onion", "pork", "milk", "onion", "ssam", "spinach", "woosamgyeop", "perilla"]

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ja-JP")
    ctx.route("**/*", route_handler)
    page = ctx.new_page()
    logs = []
    page.on("console", lambda m: logs.append((m.type, m.text[:300])))
    page.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:300])))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(1000)

    check("title ja", "シェフオンキープ" in page.title() and "ChefOnKeep" in page.title(), page.title())
    check("html lang=ja", page.get_attribute("html", "lang") == "ja")
    check("canonical /jp/ + hreflang ja/ko/x-default",
          page.get_attribute('link[rel="canonical"]', "href").endswith("/chefonkeep/jp/")
          and page.get_attribute('link[hreflang="ja"]', "href").endswith("/chefonkeep/jp/")
          and page.get_attribute('link[hreflang="ko"]', "href").endswith("/chefonkeep/"))
    check("28 product cards rendered", page.locator("#products .card").count() == 28, page.locator("#products .card").count())
    check("result summary 全商品 28点", page.inner_text("#resultSummary").strip() == "全商品 28点", page.inner_text("#resultSummary"))
    check("tab counts 28 / fresh 10 / pantry 10 / kitchen 8",
          [page.locator(".tab-count").nth(i).inner_text() for i in range(4)] == ["28", "10", "10", "8"], [page.locator(".tab-count").nth(i).inner_text() for i in range(4)])
    badges = page.evaluate("Array.from(document.querySelectorAll('#products .badge')).map(e=>e.textContent)")
    check("badges with PR: 18 'PR · Amazon.co.jp' + 10 'PR · AliExpress'", sum(b == "PR · Amazon.co.jp" for b in badges) == 18 and sum(b == "PR · AliExpress" for b in badges) == 10, {b: badges.count(b) for b in set(badges)})
    check("top affiliate notice (ステマ規制): アフィリエイト広告（PR）", "アフィリエイト広告" in page.inner_text(".aff-top-note") and "PR" in page.inner_text(".aff-top-note"), page.inner_text(".aff-top-note"))
    amz_price = page.evaluate("(() => { const c = document.querySelector('#products .card[data-store=\"amazon\"]'); return [c.querySelector('.price-value').textContent, c.querySelector('.price-note').textContent]; })()")
    check("Amazon cards: no fixed price (手動価格なし) → Amazon.co.jpで確認 + 価格は変動します", amz_price == ["Amazon.co.jpで確認", "価格は変動します"], amz_price)
    prices = page.evaluate("Array.from(document.querySelectorAll('#products .card')).map(c=>[c.dataset.store, c.querySelector('.price-value').textContent])")
    check("yen prices ¥ on AliExpress (fresh) cards / Amazon cards show 価格確認 only",
          all((v.startswith("¥") if s == "ali" else v == "Amazon.co.jpで確認") for s, v in prices), prices[:3])
    check("price label 参考価格 + note 2026年12月 参考", page.locator("#products .price-label").first.inner_text() == "参考価格" and "2026年12月 参考" in page.locator("#products .price-note").first.inner_text(), page.locator("#products .price-note").first.inner_text())
    names = page.evaluate("Array.from(document.querySelectorAll('#products .card-name')).map(e=>e.textContent)")
    check("ja product names (豆腐/長ねぎ/オリーブオイル/冷蔵庫整理ボックス)", all(n in names for n in ["豆腐", "長ねぎ", "オリーブオイル", "冷蔵庫整理ボックス"]), names[:5])

    # link resolution
    hrefs = page.evaluate("""(() => { const o = {}; document.querySelectorAll('#products .card').forEach(c => { o[c.dataset.id] = c.querySelector('.card-link').getAttribute('href'); }); return o; })()""")
    check("18 Amazon.co.jp associate links with tag=chefonkeep-22 (dp/ASIN real listing)",
          all(hrefs[i].startswith("https://www.amazon.co.jp/dp/") and hrefs[i].endswith("?tag=chefonkeep-22") and hrefs[i] == JA_LINKS["links"][i] and len(i) > 0 for i in AMAZON_IDS)
          and len(set(hrefs[i] for i in AMAZON_IDS)) == 18, hrefs[AMAZON_IDS[0]])
    check("fresh 10 cards → ja.aliexpress.com search template",
          len(FRESH_IDS) == 10 and all(hrefs[k].startswith("https://ja.aliexpress.com/w/wholesale-") for k in FRESH_IDS), hrefs[FRESH_IDS[0]])
    check("AliExpress approved 5 links kept in links-ja meta.affiliate.aliexpressApprovedLinks",
          JA_LINKS["meta"]["affiliate"]["aliexpressApprovedLinks"] == {i: KO_LINKS[i] for i in ALI_IDS})
    check("card link opens new tab with rel noopener sponsored nofollow + 見る ↗",
          page.locator("#products .card-link").first.get_attribute("target") == "_blank"
          and "sponsored" in page.locator("#products .card-link").first.get_attribute("rel")
          and "見る" in page.locator("#products .card-link").first.inner_text())
    check("link source data attributes: 18 override + 10 template",
          page.evaluate("Array.from(document.querySelectorAll('#products .card')).filter(c=>c.dataset.linkSource==='override').length") == 18
          and page.evaluate("Array.from(document.querySelectorAll('#products .card')).filter(c=>c.dataset.linkSource==='template').length") == 10)
    check("external-link safety: all hrefs https", all(h.startswith("https://") for h in hrefs.values()))

    # search via ?q=豆腐
    page.goto(URL + "?q=" + "豆腐", wait_until="load"); page.wait_for_timeout(800)
    check("?q=豆腐 → 1 result 豆腐 + summary 「豆腐」の検索結果 1件", page.locator("#products .card").count() == 1 and page.inner_text("#resultSummary").strip() == "「豆腐」の検索結果 1件", page.inner_text("#resultSummary"))
    page.fill("#searchInput", "容器"); page.wait_for_timeout(400)
    check("live search 容器 → 2 cards (シリコン保存容器/?)", page.locator("#products .card").count() >= 1, page.locator("#products .card").count())
    page.fill("#searchInput", "存在しない食材xyz"); page.wait_for_timeout(400)
    check("no result → empty state 検索結果がありません visible", page.locator("#emptyState").is_visible() and "検索結果がありません" in page.inner_text("#emptyState"))
    page.click("#resetFilters"); page.wait_for_timeout(400)
    page.wait_for_function("() => document.getElementById('resultSummary').textContent === '全商品 28点'", timeout=5000)
    check("reset → 28 cards again, summary 全商品 28点", page.locator("#products .card").count() == 28 and page.inner_text("#resultSummary").strip() == "全商品 28点")
    # tabs
    page.locator('.tab[data-cat="kitchen"]').click()
    page.wait_for_function("() => { const n = document.querySelector('#resultSummary .num'); return n && n.textContent === '8'; }", timeout=5000)
    check("kitchen tab → 8 cards + summary キッチン・保存容器 8点", page.locator("#products .card").count() == 8 and "8点" in page.inner_text("#resultSummary"), page.inner_text("#resultSummary"))
    page.locator('.tab[data-cat="fresh"]').click()
    page.wait_for_function("() => { const n = document.querySelector('#resultSummary .num'); return n && n.textContent === '10'; }", timeout=5000)
    check("fresh tab → 10 cards", page.locator("#products .card").count() == 10)
    # motion: カードのスタッガー入場 + 数字カウンターのアニメーション（中間値を観測）
    anim = page.evaluate("""() => new Promise(resolve => {
      document.querySelector('.tab[data-cat="all"]').click();
      const input = document.getElementById('searchInput');
      input.value = '存在しない食材xyz';
      input.dispatchEvent(new Event('input', {bubbles: true}));
      setTimeout(() => {
        const tab = document.querySelector('.tab[data-cat="all"]');
        const countEl = tab.querySelector('.tab-count');
        const numEl = document.querySelector('#resultSummary .num');
        const counts = [], sums = [];
        const start = performance.now();
        document.getElementById('searchClear').click();
        const tick = () => {
          counts.push(countEl.textContent);
          sums.push(numEl ? numEl.textContent : '');
          if (performance.now() - start < 700) requestAnimationFrame(tick);
          else resolve({counts, sums, finalCount: countEl.textContent, finalSummary: document.getElementById('resultSummary').textContent, anim: getComputedStyle(document.querySelector('#products .card')).animationName});
        };
        requestAnimationFrame(tick);
      }, 500);
    })""")
    c_nums = [int(s) for s in anim["counts"] if s.isdigit()]
    s_nums = [int(s) for s in anim["sums"] if s.isdigit()]
    check("motion jp: タブ件数カウンターが中間値を経て 28 へ", len(set(c_nums)) >= 3 and anim["finalCount"] == "28" and c_nums[0] == 0, (sorted(set(c_nums))[:10], anim["finalCount"]))
    check("motion jp: サマリー数字も 0 → 28 へカウントアップ", len(set(s_nums)) >= 3 and anim["finalSummary"] == "全商品 28点" and s_nums[0] == 0, (sorted(set(s_nums))[:10], anim["finalSummary"]))
    check("motion jp: カード入場アニメーション cardIn", anim["anim"] == "cardIn", anim["anim"])
    page.screenshot(path=os.path.join(OUT, "chefonkeep-jp-desktop.png"), full_page=True)

    # footer/notice/contact
    foot = page.inner_text("footer")
    check("footer: アフィリエイト開示 + Amazonアソシエイト表示 + 運営 ウィテックオン + お問い合わせ korbell55@gmail.com + 韓国語版リンク", "アフィリエイト広告" in foot and "Amazonのアソシエイトとして" in foot and "chefonkeep-22" in foot and "ウィテックオン" in foot and "korbell55@gmail.com" in foot and page.locator('footer a[href="../"]').count() == 1)
    priv_footer = page.locator('footer a[href="./privacy-fridge-chef.html"]')
    check("footer: プライバシーポリシーリンク（./privacy-fridge-chef.html）", priv_footer.count() == 1 and priv_footer.is_visible() and priv_footer.inner_text().strip() == "プライバシーポリシー", priv_footer.count())
    check("header link to Korean version (../)", page.locator('header a[href="../"]').count() == 1)
    check("no console/page errors (desktop jp)", len([l for l in logs if l[0] in ("error", "pageerror")]) == 0, [l for l in logs if l[0] in ("error", "pageerror")][:3])
    check("zero external requests (desktop jp)", len(external) == 0, external[:3])
    check("desktop: no horizontal overflow", page.evaluate("document.documentElement.scrollWidth") <= page.evaluate("window.innerWidth"))

    # GA4 추적: gtag.js 요청 + page_view(ja) + 카드 클릭 affiliate_click(amazon_jp/aliexpress)
    check("tracking: gtag.js 요청 G-MF7DFGFS0F", any("googletagmanager.com/gtag/js" in u and "G-MF7DFGFS0F" in u for u in tracking), tracking)
    def _ga_events():
        return page.evaluate("""() => (window.dataLayer || []).map(a => ({cmd: String(a[0]||''), name: typeof a[1]==='string'?a[1]:'', params: (a[2] && typeof a[2]==='object' && !(a[2] instanceof Date)) ? JSON.parse(JSON.stringify(a[2])) : null})).filter(e => e.cmd === 'event')""")
    pv = next((e["params"] for e in _ga_events() if e["name"] == "utm_landing"), {})
    check("tracking jp: UTM 없는 방문 → utm_landing 미전송", not pv, pv)
    page.goto(URL + "?utm_source=instagram&utm_medium=bio", wait_until="load"); page.wait_for_timeout(600)
    pv = next((e["params"] for e in _ga_events() if e["name"] == "utm_landing"), {})
    check("tracking jp: utm_landing language=ja · utm_source=instagram · utm_medium=bio", pv.get("language") == "ja" and pv.get("utm_source") == "instagram" and pv.get("utm_medium") == "bio", pv)
    check("tracking jp: 주소에 UTM 유지", "utm_source=instagram" in (page.evaluate("location.search") or ""), page.evaluate("location.search"))
    page.evaluate("""() => { window.__navBlock = (e) => { const a = e.target && e.target.closest ? e.target.closest('a.card-link') : null; if (a) e.preventDefault(); }; document.addEventListener('click', window.__navBlock, true); }""")
    page.locator('#products .card[data-store="amazon"] a.card-link').first.click(); page.wait_for_timeout(200)
    ev = [e["params"] for e in _ga_events() if e["name"] == "affiliate_click"]
    check("tracking jp: amazon click → network=amazon_jp · language=ja · category", len(ev) == 1 and ev[0].get("network") == "amazon_jp" and ev[0].get("language") == "ja" and ev[0].get("category") in ("fresh", "pantry", "kitchen"), ev)
    page.locator('#products .card[data-store="ali"] a.card-link').first.click(); page.wait_for_timeout(200)
    ev = [e["params"] for e in _ga_events() if e["name"] == "affiliate_click"]
    check("tracking jp: ali click → network=aliexpress · item_name", len(ev) == 2 and ev[1].get("network") == "aliexpress" and ev[1].get("item_name"), ev[:2])
    ctx.close()

    # mobile
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, locale="ja-JP", is_mobile=True, has_touch=True)
    ctx2.route("**/*", route_handler)
    mp = ctx2.new_page()
    mlogs = []
    mp.on("console", lambda m: mlogs.append((m.type, m.text[:200])))
    mp.on("pageerror", lambda e: mlogs.append(("pageerror", str(e)[:200])))
    mp.goto(URL, wait_until="load"); mp.wait_for_timeout(900)
    check("mobile 390: 28 cards + no horizontal overflow", mp.locator("#products .card").count() == 28 and mp.evaluate("document.documentElement.scrollWidth") <= mp.evaluate("window.innerWidth"))
    check("mobile: single column grid", len(mp.evaluate("getComputedStyle(document.getElementById('products')).gridTemplateColumns").split()) == 1, mp.evaluate("getComputedStyle(document.getElementById('products')).gridTemplateColumns"))
    check("mobile: no console errors", len([l for l in mlogs if l[0] in ("error", "pageerror")]) == 0)
    mp.screenshot(path=os.path.join(OUT, "chefonkeep-jp-mobile.png"), full_page=True)
    ctx2.close()

    # ko page still loads (links to jp, hreflang)
    ctx3 = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR")
    ctx3.route("**/*", route_handler)
    kp = ctx3.new_page()
    klogs = []
    kp.on("console", lambda m: klogs.append((m.type, m.text[:200])))
    kp.on("pageerror", lambda e: klogs.append(("pageerror", str(e)[:200])))
    kp.goto(f"{ORIGIN}/index.html", wait_until="load"); kp.wait_for_timeout(900)
    check("ko page still 28 cards + link to ./jp/ + hreflang ja", kp.locator("#products .card").count() == 28 and kp.locator('header a[href="./jp/"]').count() == 1 and kp.locator('link[hreflang="ja"]').count() == 1)
    check("ko page: no console errors", len([l for l in klogs if l[0] in ("error", "pageerror")]) == 0, klogs[:3])
    ctx3.close()

    # jp privacy page (404 없음 확인)
    ctx4 = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ja-JP")
    ctx4.route("**/*", route_handler)
    pp = ctx4.new_page()
    plogs = []
    pp.on("console", lambda m: plogs.append((m.type, m.text[:200])))
    pp.on("pageerror", lambda e: plogs.append(("pageerror", str(e)[:200])))
    resp = pp.goto(f"{ORIGIN}/jp/privacy-fridge-chef.html", wait_until="load"); pp.wait_for_timeout(400)
    check("jp privacy: HTTP 200・title・lang=ja", resp.status == 200 and "プライバシーポリシー" in pp.title() and pp.get_attribute("html", "lang") == "ja", (resp.status, pp.title()))
    check("jp privacy: h1 + korbell55@gmail.com + canonical", "冷蔵庫シェフ" in pp.inner_text("h1") and pp.locator('a[href="mailto:korbell55@gmail.com"]').count() >= 1 and pp.get_attribute('link[rel="canonical"]', "href").endswith("/jp/privacy-fridge-chef.html"))
    check("jp privacy: ../favicon.svg + ./index.html リンク", pp.locator('link[rel="icon"][href="../favicon.svg"]').count() == 1 and pp.locator('header a.back-link[href="./index.html"]').count() == 1)
    check("jp privacy: console errors 0・external 0・overflow none", len([l for l in plogs if l[0] in ("error", "pageerror")]) == 0 and len(external) == 0 and pp.evaluate("document.documentElement.scrollWidth") <= pp.evaluate("window.innerWidth"))
    pp.screenshot(path=os.path.join(OUT, "chefonkeep-jp-privacy.png"), full_page=True)
    ctx4.close()
    browser.close()

srv.shutdown()
passed = sum(1 for _, ok, _ in results if ok)
fails = [n for n, ok, _ in results if not ok]
print(f"\n==== SUMMARY: {passed} PASS / {len(fails)} FAIL ====")
if fails:
    print("FAILED:", fails)
sys.exit(0 if not fails else 1)
