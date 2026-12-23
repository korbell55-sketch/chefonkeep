#!/usr/bin/env python3
"""쉐프온킵 Open Graph 이미지(1200×630) 생성 스크립트.
HTML 템플릿을 headless Chromium으로 렌더해 assets/og-image.png 로 저장합니다.
"""
import os

os.environ.setdefault(
    "LD_LIBRARY_PATH",
    "/workspace/work/pw-libs/usr/lib/x86_64-linux-gnu:/workspace/work/pw-libs/lib/x86_64-linux-gnu",
)
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "assets", "og-image.png")
CHROME = "/workspace/work/pw-chrome/chrome-headless-shell-linux64/chrome-headless-shell"

TEMPLATE = """<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { width: 1200px; height: 630px; }
  body {
    font-family: 'Noto Sans CJK KR', 'Noto Color Emoji', sans-serif;
    background: linear-gradient(135deg, #FBF8F2 0%, #FAF9F6 45%, #E7F6EE 100%);
    color: #334155;
    position: relative;
    overflow: hidden;
    word-break: keep-all;
  }
  .blob { position: absolute; border-radius: 50%; filter: blur(2px); }
  .b1 { width: 420px; height: 420px; right: -120px; top: -160px; background: #FFEDE3; }
  .b2 { width: 340px; height: 340px; right: 120px; bottom: -180px; background: #E6F3FC; }
  .b3 { width: 260px; height: 260px; left: -120px; bottom: -120px; background: #F1ECFB; }
  .wrap { position: relative; padding: 56px 72px 48px; height: 100%; display: flex; flex-direction: column; }
  .brand { display: flex; align-items: center; gap: 18px; }
  .mark {
    width: 72px; height: 72px; border-radius: 24px; background: #DDF3E9; color: #2F8A67;
    display: flex; align-items: center; justify-content: center;
  }
  .brand-name { font-size: 34px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.1; }
  .brand-sub { font-size: 20px; font-weight: 600; color: #94A3B8; margin-top: 4px; }
  .hero { margin-top: 44px; }
  h1 { font-size: 80px; font-weight: 800; letter-spacing: -0.035em; line-height: 1.14; color: #2B3A4F; }
  h1 em { font-style: normal; color: #2F8A67; }
  .desc { margin-top: 24px; font-size: 30px; font-weight: 600; color: #64748B; }
  .chips { display: flex; gap: 16px; margin-top: 32px; flex-wrap: wrap; }
  .chip {
    font-size: 26px; font-weight: 700; padding: 14px 26px; border-radius: 999px; white-space: nowrap;
  }
  .fresh { background: #E7F6EE; border: 2px solid #CDEBDD; color: #2F8A67; }
  .pantry { background: #FFEDE3; border: 2px solid #FFD8C4; color: #C96A45; }
  .kitchen { background: #E6F3FC; border: 2px solid #CFE7F8; color: #3A82B5; }
  .foot { margin-top: auto; display: flex; justify-content: space-between; align-items: center; font-size: 22px; font-weight: 600; color: #94A3B8; }
</style></head>
<body>
  <div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div>
  <div class="wrap">
    <div class="brand">
      <div class="mark">
        <svg viewBox="0 0 24 24" width="44" height="44" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="2" x2="22" y1="12" y2="12"/><line x1="12" x2="12" y1="2" y2="22"/><path d="m20 16-4-4 4-4"/><path d="m4 8 4 4-4 4"/><path d="m16 4-4 4-4-4"/><path d="m8 20 4-4 4 4"/></svg>
      </div>
      <div>
        <div class="brand-name">쉐프온킵</div>
        <div class="brand-sub">ChefOnKeep · 장보기 큐레이션</div>
      </div>
    </div>
    <div class="hero">
      <h1>냉장고에 필요한 것만,<br /><em>한 번에</em></h1>
      <p class="desc">냉장고쉐프가 고른 장보기 목록 · 28종 참고가 한눈에</p>
      <div class="chips">
        <span class="chip fresh">🥬 신선·냉장</span>
        <span class="chip pantry">🥜 가공·견과·간식</span>
        <span class="chip kitchen">🍽️ 주방·밀폐용기</span>
      </div>
    </div>
    <div class="foot">
      <span>korbell55-sketch.github.io/chefonkeep</span>
      <span>위테크온 (WeTechOn)</span>
    </div>
  </div>
</body></html>
"""


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        page.set_content(TEMPLATE, wait_until="load")
        page.wait_for_timeout(300)
        page.screenshot(path=OUT, full_page=False)
        browser.close()
    print("saved", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
