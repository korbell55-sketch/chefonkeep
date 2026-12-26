/* 쉐프온킵 (ChefOnKeep) 유입·클릭 추적 — 자체 호스팅 스크립트 (assets/track.js)
 *  - Google Analytics 4 (gtag.js) 측정 ID: G-MF7DFGFS0F
 *    (속성: 쉐프온킵 (ChefOnKeep) / 데이터 스트림: 쉐프온킵 웹 (ChefOnKeep Web))
 *  - 페이지 뷰: GA4 향상된 측정의 page_view가 보내지며(값은 1회), UTM이 있으면 utm_landing 이벤트로
 *    utm_source · utm_medium · utm_campaign 도 남깁니다. (app.js가 주소를 다시 쓸 때 UTM을 유지)
 *  - 제휴 링크 클릭: affiliate_click 이벤트
 *    (item_name · category · network · language · device_type · page_path)
 *  - index.html(한국어)과 jp/index.html(일본어)이 같은 파일을 불러 쓰며,
 *    언어는 <html lang>으로 판별합니다.
 *  - CSP: script-src 'self' https://www.googletagmanager.com,
 *         connect-src 'self' https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com
 */
(() => {
  'use strict';

  const GA_MEASUREMENT_ID = 'G-MF7DFGFS0F';
  const GA_SCRIPT_URL = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA_MEASUREMENT_ID);

  /* 유입 소스는 페이지가 열린 직후의 원래 URL에서 읽어 둡니다.
     (app.js가 검색·카테고리 상태를 URL에 반영하며 history.replaceState로 주소를 다시 쓰기 전에 읽음) */
  const LANDING_HREF = location.href;
  const INITIAL_SEARCH = location.search;
  const LANG = /^ja/i.test(document.documentElement.lang || '') ? 'ja' : 'ko';

  /* 판매처(store) → 제휴사(network) */
  const NETWORK_BY_STORE = {
    ali: 'aliexpress',
    temu: 'temu',
    toss: 'toss_shop',
    gmarket: 'gmarket',
    amazon: 'amazon_jp',
    coupang: 'coupang'
  };
  /* store가 비어 있거나 낯설 때는 링크 호스트로 판별 */
  const NETWORK_BY_HOST = [
    [/(^|\.)aliexpress\.com$/i, 'aliexpress'],
    [/(^|\.)temu\.(to|com)$/i, 'temu'],
    [/(^|\.)toss\.shopping$/i, 'toss_shop'],
    [/(^|\.)amazon\.co\.jp$/i, 'amazon_jp'],
    [/(^|\.)(gmarket\.co\.kr|bestmore\.net)$/i, 'gmarket'],
    [/(^|\.)coupang\.com$/i, 'coupang']
  ];

  function parseUtm(search) {
    const out = { source: '', medium: '', campaign: '' };
    try {
      const p = new URLSearchParams(search || '');
      out.source = (p.get('utm_source') || '').trim();
      out.medium = (p.get('utm_medium') || '').trim();
      out.campaign = (p.get('utm_campaign') || '').trim();
    } catch (_) {
      /* URLSearchParams가 없는 아주 오래된 환경은 빈 값으로 둡니다. */
    }
    return out;
  }

  function deviceType() {
    const ua = navigator.userAgent || '';
    if (/Android|iPhone|iPod|iPad|IEMobile|Mobile/i.test(ua)) return 'mobile';
    if (typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 767px)').matches) return 'mobile';
    return 'desktop';
  }

  function networkFor(store, href) {
    if (store && NETWORK_BY_STORE[store]) return NETWORK_BY_STORE[store];
    try {
      const host = new URL(href, location.href).hostname;
      for (let i = 0; i < NETWORK_BY_HOST.length; i += 1) {
        if (NETWORK_BY_HOST[i][0].test(host)) return NETWORK_BY_HOST[i][1];
      }
    } catch (_) {
      /* 잘못된 URL은 아래 기본값으로 */
    }
    return store || 'unknown';
  }

  /* gtag 스텁 — gtag.js가 도착하기 전에 쌓은 명령도 dataLayer에 순서대로 남아 나중에 전송됩니다. */
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function gtag() { window.dataLayer.push(arguments); };

  window.gtag('js', new Date());
  window.gtag('config', GA_MEASUREMENT_ID, { send_page_view: false });

  /* 1) 유입 소스(UTM)가 있으면 utm_landing 이벤트로 남깁니다.
     페이지 뷰 자체는 GA4 향상된 측정의 페이지 로드 page_view가 한 번 보내며,
     app.js가 주소를 다시 쓸 때 UTM을 유지하므로 그 page_view의 page_location에도 UTM이 실립니다.
     (여기서 별도 page_view를 또 보내면 페이지 뷰가 두 번 집계됩니다.) */
  const utm = parseUtm(INITIAL_SEARCH);
  if (utm.source || utm.medium || utm.campaign) {
    window.gtag('event', 'utm_landing', {
      page_location: LANDING_HREF,
      language: LANG,
      device_type: deviceType(),
      utm_source: utm.source || '(direct)',
      utm_medium: utm.medium || '(none)',
      utm_campaign: utm.campaign || '(not set)'
    });
  }

  /* 2) 제휴 링크 클릭 → affiliate_click */
  document.addEventListener('click', (event) => {
    const target = event.target;
    const link = target && typeof target.closest === 'function' ? target.closest('a.card-link') : null;
    if (!link) return;
    const href = link.href || '';
    if (!/^https?:\/\//i.test(href)) return;

    const card = link.closest('.card');
    const nameEl = card ? card.querySelector('.card-name') : null;
    const store = card ? (card.dataset.store || '') : '';

    window.gtag('event', 'affiliate_click', {
      item_name: nameEl ? nameEl.textContent.trim() : '',
      item_id: (card && card.dataset.id) || link.dataset.productId || '',
      category: (card && card.dataset.category) || '',
      network: networkFor(store, href),
      language: LANG,
      device_type: deviceType(),
      page_path: location.pathname,
      link_url: href,
      link_source: (card && card.dataset.linkSource) || ''
    });
  });

  /* 3) gtag.js 로드 (CSP script-src에 www.googletagmanager.com 허용 필요) */
  const script = document.createElement('script');
  script.async = true;
  script.src = GA_SCRIPT_URL;
  document.head.appendChild(script);
})();
