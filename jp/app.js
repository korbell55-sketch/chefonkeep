/* シェフオンキープ (ChefOnKeep) 日本語版 — 商品ロード・カテゴリフィルタ・リアルタイム検索・リンク解決
 * データは ../data/products-ja.json、アフィリエイトリンク設定は ../data/links-ja.json から読み込みます。
 * (앱 재빌드 없이 두 JSON만 고치면 상품·가격·제휴 링크가 바로 바뀝니다.) */
(() => {
  'use strict';

  const CATS = ['all', 'fresh', 'pantry', 'kitchen'];
  const CAT_LABELS = {
    all: 'すべて',
    fresh: '🥬 生鮮・冷蔵',
    pantry: '🥜 加工・ナッツ・おやつ',
    kitchen: '🍽️ キッチン・保存容器'
  };
  const STORE_META = {
    coupang: { badge: 'Coupang', cls: 'badge-coupang' },
    ali: { badge: 'AliExpress', cls: 'badge-ali' },
    amazon: { badge: 'Amazon.co.jp', cls: 'badge-amazon' },
    temu: { badge: 'Temu', cls: 'badge-temu' },
    toss: { badge: 'トスショッピング', cls: 'badge-toss' },
    gmarket: { badge: 'Gマーケット', cls: 'badge-gmarket' }
  };
  const DEFAULT_BADGE = { badge: '販売店', cls: 'badge-default' };
  /* SEO: 카테고리 페이지(?cat=)는 자기 주소를, 검색(?q=)은 홈을 canonical로 둡니다. */
  const SITE_URL = 'https://korbell55-sketch.github.io/chefonkeep/jp/';

  const state = {
    products: [],
    links: { searchTemplates: {}, links: {} },
    cat: 'all',
    q: ''
  };

  const els = {};

  /* ---------- Motion helpers (Transitions.dev · UI/UX Pro Max 原則) ----------
   * - 数字カウンター: 0.38s easeOutCubic、最終フレームで正確に目標値へ
   * - 最初の描画（ロード）はアニメーションなしで即時表示
   * - prefers-reduced-motion: reduce なら即時切替 */
  const COUNT_DURATION_MS = 380;
  const REDUCED_MOTION = (typeof window.matchMedia === 'function')
    ? window.matchMedia('(prefers-reduced-motion: reduce)')
    : null;

  function prefersReducedMotion() {
    return !!(REDUCED_MOTION && REDUCED_MOTION.matches);
  }

  function easeOutCubic(t) {
    return 1 - Math.pow(1 - t, 3);
  }

  const counters = {
    shown: {},
    from: {},
    to: {},
    nodes: {},
    raf: 0,
    start: 0
  };
  const summaryNodes = { pre: null, num: null, post: null };

  function paintCounter(key, value) {
    const el = counters.nodes[key];
    if (el) el.textContent = String(value);
  }

  function bump(el) {
    if (!el) return;
    el.classList.remove('is-bump');
    void el.offsetWidth;
    el.classList.add('is-bump');
  }

  function startCounterLoop() {
    if (counters.raf) return;
    const step = (now) => {
      if (!counters.start) counters.start = now;
      const t = Math.min(1, (now - counters.start) / COUNT_DURATION_MS);
      const eased = easeOutCubic(t);
      let moving = false;
      Object.keys(counters.to).forEach((key) => {
        const from = counters.from[key];
        const to = counters.to[key];
        if (from === to) return;
        if (t >= 1) {
          counters.shown[key] = to;
          paintCounter(key, to);
        } else {
          /* 最終フレームまでに目標値へ先に触れないよう丸め方向を固定
             （サマリーとタブ件数が常に同じフレームで最終値に届きます） */
          const raw = from + (to - from) * eased;
          const value = to > from ? Math.min(to - 1, Math.floor(raw)) : Math.max(to + 1, Math.ceil(raw));
          counters.shown[key] = value;
          paintCounter(key, value);
          moving = true;
        }
      });
      if (t >= 1 || !moving) {
        counters.raf = 0;
        counters.start = 0;
        return;
      }
      counters.raf = requestAnimationFrame(step);
    };
    counters.raf = requestAnimationFrame(step);
  }

  function setCount(key, target, el) {
    if (el) counters.nodes[key] = el;
    const prev = counters.shown[key];
    const first = prev === undefined;
    if (first || prefersReducedMotion() || prev === target) {
      counters.shown[key] = target;
      counters.from[key] = target;
      counters.to[key] = target;
      paintCounter(key, target);
      if (!first && prev !== target) bump(el);
      return;
    }
    counters.from[key] = prev;
    counters.to[key] = target;
    counters.start = 0;
    bump(el);
    startCounterLoop();
  }

  function ensureSummaryNodes() {
    if (summaryNodes.num) return;
    summaryNodes.pre = document.createTextNode('');
    summaryNodes.num = document.createElement('span');
    summaryNodes.num.className = 'num';
    summaryNodes.post = document.createTextNode('');
    els.summary.replaceChildren(summaryNodes.pre, summaryNodes.num, summaryNodes.post);
  }

  function normalize(value) {
    return String(value == null ? '' : value).toLowerCase().replace(/\s+/g, ' ').trim();
  }

  function isHttpUrl(value) {
    return typeof value === 'string' && /^https?:\/\//i.test(value.trim());
  }

  /* 링크 우선순위: links.json의 links[상품ID](제휴 단축 링크) → links.json의 searchTemplates[판매처] → products.json의 url */
  function resolveUrl(product) {
    const overrides = state.links && state.links.links;
    if (overrides && Object.prototype.hasOwnProperty.call(overrides, product.id) && isHttpUrl(overrides[product.id])) {
      return { url: overrides[product.id].trim(), source: 'override' };
    }
    const templates = state.links && state.links.searchTemplates;
    const tpl = templates && typeof templates[product.store] === 'string' ? templates[product.store] : '';
    if (tpl) {
      return { url: tpl.replace('{q}', encodeURIComponent(product.keyword || product.name || '')), source: 'template' };
    }
    if (isHttpUrl(product.url)) {
      return { url: product.url.trim(), source: 'product' };
    }
    return { url: '#', source: 'none' };
  }

  function searchHaystack(product) {
    const store = STORE_META[product.store];
    return normalize([
      product.name,
      product.desc,
      product.keyword,
      product.badge,
      store ? store.badge : '',
      product.price
    ].join(' '));
  }

  function matchesQuery(product, query) {
    const q = normalize(query);
    if (!q) return true;
    const hay = product.__hay || (product.__hay = searchHaystack(product));
    return q.split(' ').every((token) => hay.includes(token));
  }

  function poolFor(query) {
    return state.products.filter((p) => matchesQuery(p, query));
  }

  function visibleProducts() {
    return state.products.filter((p) => {
      if (state.cat !== 'all' && p.category !== state.cat) return false;
      return matchesQuery(p, state.q);
    });
  }

  function updateCanonical() {
    const link = document.querySelector('link[rel="canonical"]');
    if (!link) return;
    const href = (!state.q && state.cat !== 'all') ? `${SITE_URL}?cat=${state.cat}` : SITE_URL;
    if (link.getAttribute('href') !== href) link.setAttribute('href', href);
  }

  /* 流入表示（UTM など）は URL から消さずに残します — GA4(assets/track.js)が流入経路を読み、
     共有・再読み込みの後も流入が残るように。 */
  const KEEP_PARAMS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'utm_id', 'gclid', 'fbclid'];

  function updateUrl() {
    updateCanonical();
    try {
      const params = new URLSearchParams();
      if (state.q) params.set('q', state.q);
      if (state.cat !== 'all') params.set('cat', state.cat);
      const current = new URLSearchParams(location.search);
      KEEP_PARAMS.forEach((key) => {
        const value = current.get(key);
        if (value) params.set(key, value);
      });
      const qs = params.toString();
      const next = location.pathname + (qs ? `?${qs}` : '') + location.hash;
      history.replaceState(null, '', next);
    } catch (_) {
      /* file:// など replaceState が使えない環境はそのまま進みます。 */
    }
  }

  function badgeInfo(product) {
    const store = STORE_META[product.store];
    if (product.badge) {
      return { badge: product.badge, cls: store ? store.cls : DEFAULT_BADGE.cls };
    }
    return store || DEFAULT_BADGE;
  }

  function buildCard(product) {
    const badge = badgeInfo(product);
    const { url, source } = resolveUrl(product);

    const card = document.createElement('article');
    card.className = 'card';
    card.dataset.id = product.id;
    card.dataset.category = product.category;
    card.dataset.store = product.store || '';
    card.dataset.linkSource = source;

    const top = document.createElement('div');
    top.className = 'card-top';

    const emoji = document.createElement('span');
    emoji.className = `card-emoji cat-${product.category}`;
    emoji.setAttribute('aria-hidden', 'true');
    emoji.textContent = product.emoji || '🛒';

    const badgeEl = document.createElement('span');
    badgeEl.className = `badge ${badge.cls}`;
    badgeEl.textContent = `PR · ${badge.badge}`;

    top.append(emoji, badgeEl);

    const name = document.createElement('h3');
    name.className = 'card-name';
    name.textContent = product.name;

    const desc = document.createElement('p');
    desc.className = 'card-desc';
    desc.textContent = product.desc || '';

    const foot = document.createElement('div');
    foot.className = 'card-foot';

    const price = document.createElement('p');
    price.className = 'card-price';
    const priceLabel = document.createElement('span');
    priceLabel.className = 'price-label';
    priceLabel.textContent = '参考価格';
    const priceValue = document.createElement('span');
    priceValue.className = 'price-value';
    priceValue.textContent = product.price || '価格を見る';
    const priceNote = document.createElement('span');
    priceNote.className = 'price-note';
    priceNote.textContent = product.priceNote || '2026年12月 参考';
    price.append(priceLabel, priceValue, priceNote);

    const link = document.createElement('a');
    link.className = 'card-link';
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener sponsored nofollow';
    link.dataset.productId = product.id;
    link.setAttribute('aria-label', `${product.name} を見る（新しいウィンドウ）`);
    link.textContent = '見る ';
    const arrow = document.createElement('span');
    arrow.className = 'arrow';
    arrow.setAttribute('aria-hidden', 'true');
    arrow.textContent = '↗';
    link.append(arrow);
    if (url === '#') {
      link.addEventListener('click', (event) => event.preventDefault());
    }

    foot.append(price, link);
    card.append(top, name, desc, foot);
    return card;
  }

  function renderTabs() {
    const pool = poolFor(state.q);
    document.querySelectorAll('.tab').forEach((btn) => {
      const cat = btn.dataset.cat;
      const count = cat === 'all' ? pool.length : pool.filter((p) => p.category === cat).length;
      const countEl = btn.querySelector('.tab-count');
      if (countEl) setCount(`tab:${cat}`, count, countEl);
      const active = cat === state.cat;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }

  /* 結果サマリー — 数字部分だけカウンター用スパンに分けて滑らかに切り替えます。 */
  function summaryParts(count) {
    const catLabel = CAT_LABELS[state.cat] || CAT_LABELS.all;
    const n = String(count);
    if (state.q) {
      const head = state.cat === 'all'
        ? `「${state.q}」の検索結果 `
        : `${catLabel} · 「${state.q}」の検索結果 `;
      return [head, n, '件'];
    }
    return state.cat === 'all' ? ['全商品 ', n, '点'] : [`${catLabel} `, n, '点'];
  }

  function summaryText(count) {
    return summaryParts(count).join('');
  }

  function renderSummary(count) {
    ensureSummaryNodes();
    const parts = summaryParts(count);
    summaryNodes.pre.nodeValue = parts[0];
    summaryNodes.post.nodeValue = parts[2];
    setCount('summary', count, summaryNodes.num);
  }

  let lastSignature = null;
  let forceCardEntrance = false;

  function render() {
    const visible = visibleProducts();
    const signature = visible.map((p) => p.id).join('|');
    const animateCards = forceCardEntrance || signature !== lastSignature;
    forceCardEntrance = false;
    lastSignature = signature;

    renderTabs();
    renderSummary(visible.length);

    /* リストが実際に変わった描画（ロード・タブ・検索）だけカードをスタッガー表示 */
    els.grid.classList.toggle('no-enter', !animateCards);
    els.grid.replaceChildren(...visible.map(buildCard));

    const empty = visible.length === 0;
    els.empty.hidden = !empty;
    if (empty) {
      const pool = poolFor(state.q);
      const elsewhere = state.cat !== 'all' ? pool.length : 0;
      if (els.emptyDesc) {
        els.emptyDesc.textContent = elsewhere > 0
          ? `「${CAT_LABELS[state.cat]}」にはなく、すべてのタブに ${elsewhere}件あります。`
          : '別の食材名で検索するか、すべてのタブから探してみてください。';
      }
      if (els.emptySwitch) els.emptySwitch.hidden = elsewhere === 0;
    }

    els.clear.hidden = state.q.length === 0;
    updateUrl();
  }

  function setQuery(value) {
    state.q = String(value || '').trim();
    if (els.input.value.trim() !== state.q) els.input.value = state.q;
    render();
  }

  function setCategory(cat) {
    state.cat = CATS.includes(cat) ? cat : 'all';
    forceCardEntrance = true; /* タブ切替は結果が同じでもカードを再表示する演出に */
    render();
  }

  function bindEvents() {
    els.input.addEventListener('input', () => setQuery(els.input.value));
    els.input.addEventListener('search', () => setQuery(els.input.value));
    els.input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        setQuery(els.input.value);
        els.input.blur();
      }
    });
    els.clear.addEventListener('click', () => {
      setQuery('');
      els.input.focus();
    });

    document.querySelectorAll('.tab').forEach((btn) => {
      btn.addEventListener('click', () => setCategory(btn.dataset.cat));
    });
    document.querySelectorAll('.quick-chip').forEach((chip) => {
      chip.addEventListener('click', () => {
        setQuery(chip.dataset.quick || '');
        els.input.focus();
      });
    });
    if (els.reset) {
      els.reset.addEventListener('click', () => {
        state.cat = 'all';
        state.q = '';
        els.input.value = '';
        forceCardEntrance = true;
        render();
        els.input.focus();
      });
    }
    if (els.emptySwitch) {
      els.emptySwitch.addEventListener('click', () => setCategory('all'));
    }
  }

  async function fetchJson(path) {
    const res = await fetch(path, { cache: 'no-store' });
    if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
    return res.json();
  }

  function readInitialState() {
    let params;
    try {
      params = new URLSearchParams(location.search);
    } catch (_) {
      params = new URLSearchParams('');
    }
    const q = params.get('q') || '';
    const cat = params.get('cat') || 'all';
    state.q = q.trim();
    state.cat = CATS.includes(cat) ? cat : 'all';
    els.input.value = state.q;
  }

  async function init() {
    els.input = document.getElementById('searchInput');
    els.clear = document.getElementById('searchClear');
    els.summary = document.getElementById('resultSummary');
    els.grid = document.getElementById('products');
    els.empty = document.getElementById('emptyState');
    els.emptyDesc = els.empty ? els.empty.querySelector('.empty-desc') : null;
    els.emptySwitch = document.getElementById('emptySwitch');
    els.reset = document.getElementById('resetFilters');
    els.loadError = document.getElementById('loadError');

    bindEvents();
    readInitialState();

    try {
      const [productsData, linksData] = await Promise.all([
        fetchJson('../data/products-ja.json'),
        fetchJson('../data/links-ja.json').catch(() => null)
      ]);
      const list = Array.isArray(productsData) ? productsData : (productsData && productsData.products);
      state.products = Array.isArray(list) ? list.filter((p) => p && p.id && p.name && CATS.includes(p.category)) : [];
      if (linksData && typeof linksData === 'object') {
        state.links = {
          searchTemplates: linksData.searchTemplates && typeof linksData.searchTemplates === 'object' ? linksData.searchTemplates : {},
          links: linksData.links && typeof linksData.links === 'object' ? linksData.links : {}
        };
      }
      render();
    } catch (err) {
      console.error('[ChefOnKeep JP] 商品データを読み込めませんでした:', err);
      els.summary.textContent = '商品を読み込めませんでした';
      if (els.loadError) els.loadError.hidden = false;
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
