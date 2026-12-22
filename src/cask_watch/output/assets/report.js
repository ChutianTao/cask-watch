(function() {
  const RAW = JSON.parse(document.getElementById('whisky-data').textContent);
  const STORAGE_KEY = 'cask_watch_manual_cny_v1';

  let manualOverrides = {};
  try {
    manualOverrides = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') || {};
  } catch (_) { manualOverrides = {}; }

  const state = {
    rateCny: RAW.rate_cny_to_cad || 0.19,
    rateGbp: RAW.rate_gbp_to_cad || 1.72,
    rateEur: RAW.rate_eur_to_cad || 1.47,
    scope: 'all',           // 'core' (小名单) | 'all' (大名单)
    tags: new Set(),        // Multi-select AND tag filter (empty = ALL)
    views: new Set(),       // Independent multi-select toggles: 'SALE' | 'GOOD_VAL' | 'UNDER_90' | 'CA_WIN'
    focusedSku: null,       // Clicking a promo spotlight chip focuses/toggles that SKU
    saleExpanded: false,    // Collapsed by default: show first 4 on-sale chips (1 row) for aligned height
    query: '',
    sort: 'ca_cheaper',
    openSkus: new Set(),
  };

  const ICONS = {
    search: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    chevron: '<svg class="ico ico-sm chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>',
    tag: '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2H2v10l9.29 9.29c.94.94 2.48.94 3.42 0l6.58-6.58c.94-.94.94-2.48 0-3.42L12 2Z"/><circle cx="7" cy="7" r="1.2" fill="currentColor" stroke="none"/></svg>',
    reset: '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>',
  };

  const BOTTLE_SVG = "data:image/svg+xml;utf8," + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 120" fill="none">' +
    '<rect x="25" y="6" width="14" height="10" rx="2" fill="#9a4d0e"/>' +
    '<path d="M27 16h10v16l11 14v62a6 6 0 0 1-6 6H22a6 6 0 0 1-6-6V46l11-14V16z" fill="#b45309" fill-opacity="0.16" stroke="#9a4d0e" stroke-width="2"/>' +
    '<rect x="20" y="58" width="24" height="30" rx="2" fill="#9a4d0e" fill-opacity="0.28"/>' +
    '</svg>'
  );

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function buzzLabel(src) {
    const map = {
      'xiaohongshu': '小红书', 'douyin': '抖音', 'bilibili': 'B站',
      'zhihu': '知乎', 'youtube': 'YouTube', 'reddit-r/Scotch': 'r/Scotch', 'reddit-r/whiskey': 'r/whiskey',
      'LCBO-OnSale': 'LCBO 促销', 'LCBO-TopSeller': 'LCBO 热销'
    };
    return map[src] || src;
  }

  let lockedSkuOrder = null;

  function saveManual(sku, val) {
    if (val === '' || val == null || isNaN(Number(val)) || Number(val) <= 0) {
      delete manualOverrides[sku];
    } else {
      manualOverrides[sku] = Number(val);
    }
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(manualOverrides)); } catch (_) {}
    render({ preserveOrder: true });
  }

  function clearFilters() {
    state.tags.clear();
    state.views.clear();
    state.focusedSku = null;
    state.query = '';
    render();
  }

  function hasActiveFilters() {
    return state.tags.size > 0 || state.views.size > 0 || state.focusedSku !== null || state.query.trim() !== '';
  }

  const TAG_ORDER = ['Single Malt', 'Scotch', 'Japanese', 'Irish', 'Canadian', 'Rye', 'Bourbon', 'Blended Malt', 'Blended'];

  function itemTags(it) {
    if (Array.isArray(it.tags) && it.tags.length > 0) return it.tags;
    return it.category ? [it.category] : [];
  }

  function computeItems() {
    return RAW.items.map(item => {
      const lcboLocal = item.lcbo ? item.lcbo.price_local : null;
      const lcboVol = item.lcbo ? (item.lcbo.volume_ml || 750) : 750;
      const lcboCad750 = lcboLocal != null ? (lcboLocal / lcboVol) * 750 : null;
      const breakEvenCny700 = lcboCad750 != null && state.rateCny > 0
        ? (lcboCad750 * (700 / 750)) / state.rateCny : null;
      const breakEvenGbp700 = lcboCad750 != null && state.rateGbp > 0
        ? (lcboCad750 * (700 / 750)) / state.rateGbp : null;
      const breakEvenEur700 = lcboCad750 != null && state.rateEur > 0
        ? (lcboCad750 * (700 / 750)) / state.rateEur : null;

      const manualCny = manualOverrides[item.sku];
      const hasManual = manualCny != null && manualCny > 0;
      const baseCnCny = hasManual ? manualCny : (item.cn ? item.cn.price_cny : null);
      const cnVol = hasManual ? 700 : (item.cn ? (item.cn.volume_ml || 700) : 700);
      const cnCad750 = baseCnCny != null ? ((baseCnCny * state.rateCny) / cnVol) * 750 : null;
      const cnCny700 = baseCnCny != null ? (baseCnCny / cnVol) * 700 : null;

      let savingsPct = null;
      let diffCad750 = null;
      let ratio = null;
      if (lcboCad750 != null && cnCad750 != null && lcboCad750 > 0 && cnCad750 > 0) {
        diffCad750 = lcboCad750 - cnCad750;
        savingsPct = (diffCad750 / lcboCad750) * 100;
        ratio = lcboCad750 / cnCad750;
      }

      let winner = 'NONE';
      if (savingsPct != null) {
        if (savingsPct >= 3) winner = 'CN';
        else if (savingsPct <= -3) winner = 'CA';
        else winner = 'TIE';
      }

      const discountCad = (item.lcbo && item.lcbo.discount_cad) ? Number(item.lcbo.discount_cad) : 0;
      const isOnSale = Boolean(item.lcbo && item.lcbo.is_on_sale && discountCad > 0);
      const regPriceLocal = (item.lcbo && item.lcbo.regular_price_local) ? Number(item.lcbo.regular_price_local) : null;
      const sellRank = (item.lcbo && item.lcbo.sell_rank_monthly) ? Number(item.lcbo.sell_rank_monthly) : null;

      return Object.assign({}, item, {
        _lcboCad750: lcboCad750,
        _cnCny700: cnCny700,
        _cnCad750: cnCad750,
        _hasManual: hasManual,
        _manualVal: hasManual ? manualCny : '',
        _breakEvenCny: breakEvenCny700,
        _breakEvenGbp: breakEvenGbp700,
        _breakEvenEur: breakEvenEur700,
        _savingsPct: savingsPct,
        _diffCad750: diffCad750,
        _ratio: ratio,
        _winner: winner,
        _isOnSale: isOnSale,
        _discountCad: discountCad,
        _regPriceLocal: regPriceLocal,
        _sellRank: sellRank,
      });
    });
  }

  function filterAndSort(enriched, preserveOrder) {
    const q = state.query.trim().toLowerCase();
    let list = enriched.filter(it => {
      if (state.focusedSku && it.sku !== state.focusedSku) return false;
      if (state.tags.size > 0) {
        const itTags = itemTags(it);
        for (const t of state.tags) {
          if (!itTags.includes(t)) return false;
        }
      }
      if (state.views.has('SALE') && !it._isOnSale) return false;
      if (state.views.has('GOOD_VAL') && (it._ratio == null || it._ratio > 1.5)) return false;
      if (state.views.has('UNDER_90')) {
        if (!it.lcbo || it.lcbo.price_local > 90) return false;
      }
      if (state.views.has('CA_WIN') && it._winner !== 'CA') return false;
      if (q) {
        const hay = (it.brand + ' ' + it.label_en + ' ' + it.name_cn + ' ' + it.tasting_notes + ' ' + (it.community_reviews || []).join(' ') + ' ' + it.buzz_notes + ' ' + itemTags(it).join(' ') + ' ' + it.sku).toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (preserveOrder && lockedSkuOrder) {
      const idxMap = new Map(lockedSkuOrder.map((sku, idx) => [sku, idx]));
      list.sort((a, b) => (idxMap.get(a.sku) ?? 9999) - (idxMap.get(b.sku) ?? 9999));
      return list;
    }

    list.sort((a, b) => {
      switch (state.sort) {
        case 'discount_desc':
          return (b._discountCad || 0) - (a._discountCad || 0) || (a._ratio ?? 99) - (b._ratio ?? 99);
        case 'lcbo_asc':
          return (a._lcboCad750 ?? 9999) - (b._lcboCad750 ?? 9999);
        case 'age_desc':
          return (b.age_years ?? 0) - (a.age_years ?? 0) || (a._ratio ?? 99) - (b._ratio ?? 99);
        case 'ca_cheaper':
        default:
          return (a._ratio ?? 99) - (b._ratio ?? 99);
      }
    });
    lockedSkuOrder = list.map(it => it.sku);
    return list;
  }

  function summarize(all) {
    const withBoth = all.filter(i => i._savingsPct != null);
    const cnWins = withBoth.filter(i => i._winner === 'CN');
    const caWins = withBoth.filter(i => i._winner === 'CA');
    const onSaleItems = all
      .filter(i => i._isOnSale)
      .sort((a, b) => (b._discountCad || 0) - (a._discountCad || 0) || (a._ratio ?? 99) - (b._ratio ?? 99));
    const goodValueCnt = withBoth.filter(i => i._ratio != null && i._ratio <= 1.5).length;
    const topCn = [...withBoth].sort((a, b) => b._savingsPct - a._savingsPct).slice(0, 3);
    const topCa = [...withBoth].sort((a, b) => a._savingsPct - b._savingsPct).slice(0, 3);
    const noCnCnt = all.length - withBoth.length;
    return { total: all.length, onSaleItems, onSaleCnt: onSaleItems.length, goodValueCnt, cnWins: cnWins.length, caWins: caWins.length, noCnCnt, topCn, topCa };
  }

  function tagsFrom(all) {
    const present = new Set();
    all.forEach(i => itemTags(i).forEach(t => present.add(t)));
    const ordered = TAG_ORDER.filter(t => present.has(t));
    const extras = Array.from(present).filter(t => !TAG_ORDER.includes(t)).sort();
    return ['ALL', ...ordered, ...extras];
  }

  function renderCard(it) {
    const isOpen = state.openSkus.has(it.sku);
    const pct = it._savingsPct;
    let fwin = '<div class="float-win fwin-none">暂无国内价</div>';
    if (it._cnCny700 != null) {
      fwin = '<div class="float-win fwin-tie">基本持平</div>';
      if (it._winner === 'CN') fwin = `<div class="float-win fwin-cn">国内省 ${pct.toFixed(0)}%</div>`;
      else if (it._winner === 'CA') fwin = `<div class="float-win fwin-ca">LCBO 省 ${Math.abs(pct).toFixed(0)}%</div>`;
    }

    const ratioClass = it._ratio != null ? (it._ratio <= 1.05 ? 'great' : (it._ratio <= 1.5 ? 'good' : '')) : '';
    const discPct = (it._isOnSale && it._regPriceLocal) ? Math.round((it._discountCad / it._regPriceLocal) * 100) : 0;
    const hasDistinctCn = Boolean(it.name_cn && it.name_cn.trim().toLowerCase() !== (it.label_en || '').trim().toLowerCase());
    const overseasBe = (it._breakEvenGbp != null || it._breakEvenEur != null)
      ? `英淘 ≤ £${it._breakEvenGbp ? it._breakEvenGbp.toFixed(0) : '—'} · 欧淘 ≤ €${it._breakEvenEur ? it._breakEvenEur.toFixed(0) : '—'}`
      : '';

    return `
      <article class="bcard ${isOpen ? 'open' : ''} ${it._isOnSale ? 'is-sale' : ''}">
        <div class="bcard-stage">
          <div class="float-top-left">
            ${itemTags(it).map(t => `<span class="float-pill">${esc(t)}</span>`).join('')}
            <span class="float-pill mono">${it.age_years ? it.age_years + '年' : 'NAS'}${it.abv ? ' · ' + it.abv + '%' : ''}</span>
          </div>
          ${fwin}
          ${it._isOnSale ? `<div class="float-sale mono">${ICONS.tag} LCBO 立减 $${it._discountCad.toFixed(0)}${discPct > 0 ? ' (-' + discPct + '%)' : ''}</div>` : ''}
          <img src="${esc(it.thumbnail_url || BOTTLE_SVG)}" alt="${esc(it.label_en)}" loading="lazy" onerror="this.onerror=null;this.src='${BOTTLE_SVG}'" />
        </div>

        <div class="bcard-body">
          <div class="bcard-head">
            <div class="bcard-cn">${esc(it.label_en)}</div>
            ${it._ratio != null ? `<span class="ratio-badge mono ${ratioClass}" title="LCBO 750ml 折算价 / 国内 750ml 折算价">${it._ratio.toFixed(2)}×</span>` : ''}
          </div>
          <div class="bcard-subrow">
            ${hasDistinctCn ? `<span class="bcard-sub">${esc(it.name_cn)}</span>` : ''}
            <span class="bcard-meta mono">
              <span>SKU ${esc(it.sku)}</span>${it.lcbo && it.lcbo.rating != null ? `<span>·</span><span class="rating-chip" title="LCBO 站内评分${it.lcbo.review_count ? '（' + it.lcbo.review_count + ' 条评价）' : ''}">★ ${it.lcbo.rating.toFixed(1)}${it.lcbo.review_count ? `<span class="rating-cnt">(${it.lcbo.review_count})</span>` : ''}</span>` : ''}
            </span>
          </div>

          <div class="price-split">
            <div class="ps-col ${it._isOnSale ? 'on-sale' : ''}">
              <div class="ps-head">
                <span>${it._isOnSale ? 'LCBO 促销价' : 'LCBO 含税'}</span>
                ${it._isOnSale
                  ? `<span class="ps-sale-pill mono">省 $${it._discountCad.toFixed(0)}</span>`
                  : `<span>${it.lcbo && !it.lcbo.in_stock ? '缺货' : (it.lcbo ? it.lcbo.volume_ml + 'ml' : '')}</span>`}
              </div>
              <div class="ps-main mono ${it._winner === 'CA' ? 'win-ca' : (it._isOnSale ? 'sale-px' : '')}">
                <span>${it.lcbo ? '$' + it.lcbo.price_local.toFixed(2) : '—'}</span>
                ${it._isOnSale && it._regPriceLocal ? `<span class="ps-strike">$${it._regPriceLocal.toFixed(2)}</span>` : ''}
              </div>
              <div class="ps-sub mono">${it._lcboCad750 ? '$' + it._lcboCad750.toFixed(2) + ' / 750ml' : ''}</div>
            </div>
            <div class="ps-col">
              <div class="ps-head"><span>国内成交</span><span>${it._hasManual ? '手填' : '700ml'}</span></div>
              <div class="ps-main mono ${it._winner === 'CN' ? 'win-cn' : ''}">${it._cnCny700 != null ? '¥' + it._cnCny700.toFixed(0) : '—'}</div>
              <div class="ps-sub mono">${it._cnCad750 != null ? '≈ $' + it._cnCad750.toFixed(2) + ' / 750ml' : ''}</div>
            </div>
          </div>

          <div class="bcard-ref mono">
            ${it._cnCny700 != null
              ? `<span>打平线: 国内 ≤ ¥${it._breakEvenCny ? it._breakEvenCny.toFixed(0) : '—'}</span><span>${it.cn && it.cn.low_cny ? '区间 ¥' + it.cn.low_cny.toFixed(0) + '~' + it.cn.high_cny.toFixed(0) : ''}</span>`
              : `<span>国内暂无匹配报价 · 点下方链接直查</span><span></span>`}
          </div>

          <div class="notes-wrap">
            ${(it.tasting_notes || (!it.community_reviews?.length && it.buzz_notes)) ? `
              <div>
                <div class="note-sec-label">工艺与风味</div>
                <div class="tasting-copy">${esc(it.tasting_notes || it.buzz_notes)}</div>
              </div>
            ` : ''}
            ${(it.community_reviews && it.community_reviews.length) ? `
              <div class="review-box">
                <div class="review-head">
                  <span class="note-sec-label" style="margin:0;color:var(--copper)">社区评价</span>
                  <div class="social-tags" style="margin:0">
                    ${it.buzz_sources.slice(0, 3).map(s => `<span class="stag" style="background:#fff">${esc(buzzLabel(s))}</span>`).join('')}
                  </div>
                </div>
                <ul class="review-list">
                  ${it.community_reviews.map(r => `<li>${esc(r)}</li>`).join('')}
                </ul>
              </div>
            ` : (it.lcbo && it.lcbo.rating != null ? `
              <div class="review-box">
                <div class="review-head">
                  <span class="note-sec-label" style="margin:0;color:var(--copper)">LCBO 买家评分</span>
                  <span class="stag mono" style="background:#fff;color:#b45309">★ ${it.lcbo.rating.toFixed(1)} / 5.0</span>
                </div>
                <ul class="review-list">
                  <li>安省 LCBO 实名评价 ${it.lcbo.review_count || 0} 条${it._sellRank ? ' · 月销量排名 #' + it._sellRank : ''}</li>
                </ul>
              </div>
            ` : (it.buzz_sources.length ? `
              <div class="social-tags">${it.buzz_sources.map(s => `<span class="stag">${esc(buzzLabel(s))}</span>`).join('')}</div>
            ` : ''))}
          </div>

          <div class="bcard-foot">
            <div class="blink-group">
              <a class="blink" href="${esc(it.links.jd)}" target="_blank" rel="noopener">京东</a>
              <a class="blink" href="${esc(it.links.taobao)}" target="_blank" rel="noopener">淘宝</a>
              <a class="blink" href="${esc(it.links.smzdm)}" target="_blank" rel="noopener">值得买</a>
              <a class="blink" href="${esc(it.links.lcbo)}" target="_blank" rel="noopener">LCBO</a>
            </div>
            <button type="button" class="bmore-btn" data-toggle="${esc(it.sku)}" aria-expanded="${isOpen ? 'true' : 'false'}">
              <span>${isOpen ? '收起' : `好价明细 (${it.cn ? it.cn.samples.length : 0})`}</span>
              ${ICONS.chevron}
            </button>
          </div>

          <div class="bcard-drawer">
            ${it.cn && it.cn.samples.length ? it.cn.samples.slice(0, 5).map(s => `
              <a class="bsample" href="${esc(s.url || it.links.cn_market)}" target="_blank" rel="noopener">
                <span class="bsample-title">[${esc(s.mall)}] ${esc(s.title)}</span>
                <span class="mono" style="font-weight:700;white-space:nowrap">¥${s.price_700.toFixed(0)}</span>
              </a>
            `).join('') : '<div style="color:var(--ink-3);padding:4px 0">暂无近期爆料帖，当前使用跨境常规成交参考价。</div>'}
            ${(overseasBe || it.links.twe || it.links.mom || it.links.finedrams) ? `
              <div class="boverseas">
                ${overseasBe ? `<span class="mono">${overseasBe} (700ml)</span>` : '<span>英/欧直查</span>'}
                <div class="blink-group">
                  ${it.links.twe ? `<a class="blink" href="${esc(it.links.twe)}" target="_blank" rel="noopener">TWE</a>` : ''}
                  ${it.links.mom ? `<a class="blink" href="${esc(it.links.mom)}" target="_blank" rel="noopener">MoM</a>` : ''}
                  ${it.links.finedrams ? `<a class="blink" href="${esc(it.links.finedrams)}" target="_blank" rel="noopener">FineDrams</a>` : ''}
                </div>
              </div>
            ` : ''}
            <div class="bmanual">
              <label>手填实付价 (¥/700ml):
                <input class="mono" type="number" placeholder="如 238" data-manual="${esc(it.sku)}" value="${esc(it._manualVal)}" />
              </label>
              ${it._hasManual ? `<button type="button" class="btn-reset" data-reset="${esc(it.sku)}">${ICONS.reset} 重置</button>` : ''}
            </div>
          </div>
        </div>
      </article>
    `;
  }

  function render(opts) {
    const preserveOrder = Boolean(opts && opts.preserveOrder);
    const activeEl = document.activeElement;
    const focusAttr = activeEl ? (activeEl.getAttribute('data-search') != null ? 'search' : activeEl.getAttribute('data-fx')) : null;
    const cursorPos = (activeEl && typeof activeEl.selectionStart === 'number') ? activeEl.selectionStart : null;

    const allComputed = computeItems();
    const isDiscover = Boolean(RAW.is_discovery);
    document.body.classList.toggle('mode-discover', isDiscover);
    if (isDiscover) {
      document.title = 'CaskWatch Discover · LCBO 实时选品雷达';
    }
    const coreItems = allComputed.filter(i => (i.tier || 'core') === 'core');
    const hasExtended = !isDiscover && coreItems.length > 0 && allComputed.length > coreItems.length;
    const all = (hasExtended && state.scope === 'core') ? coreItems : allComputed;
    const discSaleCount = allComputed.filter(i => i._isOnSale).length;
    const discTopCount = allComputed.length - discSaleCount;
    const cats = tagsFrom(all);
    for (const t of Array.from(state.tags)) {
      if (!cats.includes(t)) state.tags.delete(t);
    }
    const visible = filterAndSort(all, preserveOrder);
    const stats = summarize(all);
    const cnShare = stats.cnWins + stats.caWins > 0
      ? Math.round((stats.cnWins / (stats.cnWins + stats.caWins)) * 100) : 50;

    const root = document.getElementById('app');
    root.innerHTML = `
      <div class="container">
        <header class="gal-header">
          <div class="gal-brand">
            <div class="gal-mark" aria-hidden="true">${isDiscover ? 'D' : 'C'}</div>
            <div>
              <div class="gal-title-row">
                <h1 class="gal-h1">CaskWatch</h1>
                ${isDiscover
                  ? `<span class="mode-badge mode-badge-discover"><span class="mode-dot" aria-hidden="true"></span>LIVE DISCOVER</span>`
                  : `<span class="mode-badge mode-badge-curated"><span class="mode-dot" aria-hidden="true"></span>CURATED LIST</span>`}
              </div>
              <div class="gal-sub">${isDiscover
                ? `LCBO 实时促销 & 热销榜自动选品 · 折扣含金量 & LCBO 贝叶斯评分筛选 · 更新于 ${esc(RAW.generated_at)}`
                : `安省 LCBO 含税实价 vs 国内京东/天猫真实好价中位 · 统一折算 750ml · 更新于 ${esc(RAW.generated_at)}`}</div>
            </div>
          </div>
          <div class="gal-header-right">
            ${isDiscover ? `
            <div class="discover-summary-pill mono" title="本次 LCBO 实时选品构成">
              实时选品 ${allComputed.length} 款 · 促销 ${discSaleCount} · 热销 ${discTopCount}
            </div>
            ` : (hasExtended ? `
            <div class="scope-switch" role="group" aria-label="切换榜单范围">
              <button type="button" class="scope-btn ${state.scope === 'core' ? 'active' : ''}" data-scope="core" aria-pressed="${state.scope === 'core' ? 'true' : 'false'}">
                精选小名单 <span class="scope-count mono">${coreItems.length}</span>
              </button>
              <button type="button" class="scope-btn ${state.scope === 'all' ? 'active' : ''}" data-scope="all" aria-pressed="${state.scope === 'all' ? 'true' : 'false'}">
                扩展大名单 <span class="scope-count mono">${allComputed.length}</span>
              </button>
            </div>
            ` : '')}
            <div class="fx-pill" role="group" aria-label="实时汇率微调">
              <label>1 CNY = <input class="mono" type="number" step="0.001" data-fx="cny" value="${state.rateCny}" aria-label="人民币兑加币汇率" /> CAD</label>
              <label>1 GBP = <input class="mono" type="number" step="0.01" data-fx="gbp" value="${state.rateGbp}" aria-label="英镑兑加币汇率" /> CAD</label>
              <label>1 EUR = <input class="mono" type="number" step="0.01" data-fx="eur" value="${state.rateEur}" aria-label="欧元兑加币汇率" /> CAD</label>
            </div>
          </div>
        </header>

        <section class="hero-bento" aria-label="榜单概览">
          <div class="bento-tile">
            <div class="tile-head">
              <span class="tile-tag tag-rose">LCBO 最值得买 TOP 3</span>
              <span class="tile-sub">750ml 同口径</span>
            </div>
            <div class="top-list">
              ${stats.topCa.map((x, idx) => `
                <button type="button" class="top-item ${state.focusedSku === x.sku ? 'active' : ''}" data-focus-sku="${esc(x.sku)}" title="点击聚焦：${esc(x.label_en)}">
                  <span class="top-left">
                    <span class="top-rank mono">${idx + 1}</span>
                    <span class="top-name">${esc(x.label_en)}</span>
                  </span>
                  <span class="top-metrics mono">
                    <span class="top-px">$${x._lcboCad750.toFixed(0)} · ¥${x._cnCny700.toFixed(0)}</span>
                    <span class="top-pill top-pill-rose">${x._ratio.toFixed(2)}×</span>
                  </span>
                </button>
              `).join('')}
            </div>
          </div>

          <div class="bento-tile">
            <div class="tile-head">
              <span class="tile-tag tag-mint">国内买差价最大 TOP 3</span>
              <span class="tile-sub">700ml 好价中位</span>
            </div>
            <div class="top-list">
              ${stats.topCn.map((x, idx) => `
                <button type="button" class="top-item ${state.focusedSku === x.sku ? 'active' : ''}" data-focus-sku="${esc(x.sku)}" title="点击聚焦：${esc(x.label_en)}">
                  <span class="top-left">
                    <span class="top-rank mono">${idx + 1}</span>
                    <span class="top-name">${esc(x.label_en)}</span>
                  </span>
                  <span class="top-metrics mono">
                    <span class="top-px">¥${x._cnCny700.toFixed(0)} · $${x._lcboCad750.toFixed(0)}</span>
                    <span class="top-pill top-pill-mint">-${x._savingsPct.toFixed(0)}%</span>
                  </span>
                </button>
              `).join('')}
            </div>
          </div>

          <div class="bento-tile">
            <div class="tile-head">
              <span class="tile-tag tag-warm">${stats.total} 款威士忌跨区分布</span>
              <span class="tile-sub mono">1 CAD ≈ ¥${(1 / state.rateCny).toFixed(2)}</span>
            </div>
            <div class="split-body">
              <div class="split-nums">
                <div class="split-stat">
                  <span class="split-stat-num mono" style="color:var(--mint)">${stats.cnWins}</span>
                  <span class="split-stat-lbl">国内更便宜</span>
                </div>
                <div class="split-stat split-stat-right">
                  <span class="split-stat-num mono" style="color:var(--rose)">${stats.caWins}</span>
                  <span class="split-stat-lbl">LCBO 更便宜</span>
                </div>
              </div>
              <div class="split-meter" role="img" aria-label="国内更便宜 ${stats.cnWins} 款，LCBO 更便宜 ${stats.caWins} 款">
                <div class="split-cn" style="width:${cnShare}%"></div>
              </div>
            </div>
            <div class="split-foot">LCBO 促销 ${stats.onSaleCnt} 款 · ≤1.5× 值得买 ${stats.goodValueCnt} 款</div>
          </div>
        </section>

        ${stats.onSaleCnt > 0 ? (() => {
          const SALE_PREVIEW_COUNT = 4;
          const hasMoreSales = stats.onSaleItems.length > SALE_PREVIEW_COUNT;
          const isCollapsed = hasMoreSales && !state.saleExpanded;
          const shownSales = isCollapsed
            ? stats.onSaleItems.slice(0, SALE_PREVIEW_COUNT * 2)
            : stats.onSaleItems;
          return `
        <section class="sale-ribbon" aria-label="LCBO 当前正在打折">
          <div class="sale-head">
            <span class="sale-title">${ICONS.tag} LCBO 本期正在打折（${stats.onSaleCnt} 款）</span>
            <div class="sale-head-actions">
              <button type="button" class="chip chip-sale ${state.views.has('SALE') ? 'active' : ''}" data-view="SALE" aria-pressed="${state.views.has('SALE') ? 'true' : 'false'}">
                ${state.views.has('SALE') ? '取消只看促销' : '只看这 ' + stats.onSaleCnt + ' 款促销'}
              </button>
              ${hasMoreSales ? `
              <button type="button" class="chip ${state.saleExpanded ? 'open' : ''}" data-toggle-sale aria-expanded="${state.saleExpanded ? 'true' : 'false'}">
                ${state.saleExpanded ? '收起' : '展开全部 ' + stats.onSaleCnt + ' 款'} ${ICONS.chevron}
              </button>
              ` : ''}
            </div>
          </div>
          <div class="sale-grid-wrap ${isCollapsed ? 'is-collapsed' : ''}">
            <div class="sale-grid">
              ${shownSales.map(x => {
                const discPct = x._regPriceLocal ? Math.round((x._discountCad / x._regPriceLocal) * 100) : 0;
                const isFocused = state.focusedSku === x.sku;
                return `
                  <button type="button" class="sale-chip ${isFocused ? 'active' : ''}" data-focus-sku="${esc(x.sku)}" aria-pressed="${isFocused ? 'true' : 'false'}">
                    <div style="min-width:0">
                      <div class="sale-chip-name" title="${esc(x.name_cn)}">${esc(x.label_en)}</div>
                      <div class="sale-chip-sub mono">$${x.lcbo.price_local.toFixed(2)} <span style="text-decoration:line-through">$${x._regPriceLocal.toFixed(2)}</span>${x._ratio ? ' · ' + x._ratio.toFixed(2) + '×' : ''}</div>
                    </div>
                    <div class="sale-chip-right mono">
                      <div class="sale-chip-off">立减 $${x._discountCad.toFixed(0)}</div>
                      ${discPct > 0 ? `<div class="sale-chip-pct">-${discPct}%</div>` : ''}
                    </div>
                  </button>
                `;
              }).join('')}
            </div>
            ${isCollapsed ? `
              <button type="button" class="sale-fade" data-toggle-sale title="展开全部 ${stats.onSaleCnt} 款促销" aria-label="展开全部 ${stats.onSaleCnt} 款促销"></button>
            ` : ''}
          </div>
        </section>
          `;
        })() : ''}

        <section class="controls-panel" aria-label="筛选与排序">
          <div class="controls-row">
            <div class="filter-group" role="group" aria-label="标签筛选（可多选组合）">
              <span class="filter-label">标签</span>
              ${cats.map(c => {
                const isActive = c === 'ALL' ? state.tags.size === 0 : state.tags.has(c);
                return `<button type="button" class="chip ${isActive ? 'active' : ''}" data-cat="${esc(c)}" aria-pressed="${isActive ? 'true' : 'false'}">${c === 'ALL' ? '全部' : esc(c)}</button>`;
              }).join('')}
            </div>
          </div>

          <div class="controls-row">
            <div class="filter-group" role="group" aria-label="快捷视图筛选">
              <span class="filter-label">筛选</span>
              ${stats.onSaleCnt > 0 ? `<button type="button" class="chip chip-sale ${state.views.has('SALE') ? 'active' : ''}" data-view="SALE" aria-pressed="${state.views.has('SALE') ? 'true' : 'false'}">${ICONS.tag} LCBO 促销 (${stats.onSaleCnt})</button>` : ''}
              <button type="button" class="chip chip-sale ${state.views.has('GOOD_VAL') ? 'active' : ''}" data-view="GOOD_VAL" aria-pressed="${state.views.has('GOOD_VAL') ? 'true' : 'false'}">LCBO ≤1.5× 值得买</button>
              <button type="button" class="chip ${state.views.has('UNDER_90') ? 'active' : ''}" data-view="UNDER_90" aria-pressed="${state.views.has('UNDER_90') ? 'true' : 'false'}">口粮好价 (LCBO ≤$90)</button>
              <button type="button" class="chip chip-rose ${state.views.has('CA_WIN') ? 'active' : ''}" data-view="CA_WIN" aria-pressed="${state.views.has('CA_WIN') ? 'true' : 'false'}">LCBO 更便宜</button>
            </div>
          </div>

          <div class="controls-row controls-row-tools">
            <div class="filter-group" role="group" aria-label="排序方式">
              <span class="filter-label">排序</span>
              <div class="sort-group">
                <button type="button" class="sort-btn ${state.sort === 'ca_cheaper' ? 'active' : ''}" data-sort="ca_cheaper" aria-pressed="${state.sort === 'ca_cheaper' ? 'true' : 'false'}">LCBO 最划算</button>
                <button type="button" class="sort-btn ${state.sort === 'discount_desc' ? 'active' : ''}" data-sort="discount_desc" aria-pressed="${state.sort === 'discount_desc' ? 'true' : 'false'}">促销立减优先</button>
                <button type="button" class="sort-btn ${state.sort === 'lcbo_asc' ? 'active' : ''}" data-sort="lcbo_asc" aria-pressed="${state.sort === 'lcbo_asc' ? 'true' : 'false'}">LCBO 价格 ↑</button>
                <button type="button" class="sort-btn ${state.sort === 'age_desc' ? 'active' : ''}" data-sort="age_desc" aria-pressed="${state.sort === 'age_desc' ? 'true' : 'false'}">年份 ↓</button>
              </div>
            </div>
            <div class="search-sort">
              <div class="search-wrap">
                ${ICONS.search}
                <input class="search-input" type="search" placeholder="搜酒名 / 品牌 / SKU..." data-search value="${esc(state.query)}" aria-label="搜索酒款" />
              </div>
            </div>
          </div>
        </section>

        <div class="result-bar">
          <span class="mono">显示 ${visible.length} / ${all.length} 款</span>
          ${hasActiveFilters() ? `<button type="button" class="btn-reset" data-clear-filters>${ICONS.reset} 重置全部筛选</button>` : ''}
        </div>

        <section class="bottle-grid">
          ${visible.length ? visible.map(it => renderCard(it)).join('') : `
            <div class="empty-state">
              <p>没有符合当前筛选条件的酒款。</p>
              <button type="button" class="btn-reset" data-clear-filters>${ICONS.reset} 清空筛选</button>
            </div>
          `}
        </section>
      </div>
    `;

    if (focusAttr === 'search') {
      const el = root.querySelector('[data-search]');
      if (el) { el.focus(); if (cursorPos != null) el.setSelectionRange(cursorPos, cursorPos); }
    } else if (focusAttr) {
      const el = root.querySelector(`[data-fx="${focusAttr}"]`);
      if (el) el.focus();
    }
  }

  document.addEventListener('click', e => {
    if (e.target.closest('[data-clear-filters]')) { clearFilters(); return; }

    if (e.target.closest('[data-toggle-sale]')) {
      state.saleExpanded = !state.saleExpanded;
      render();
      return;
    }

    // List scope switch: core (小名单) vs all (大名单)
    const scopeBtn = e.target.closest('[data-scope]');
    if (scopeBtn) {
      const next = scopeBtn.getAttribute('data-scope');
      if (state.scope !== next) {
        state.scope = next;
        state.focusedSku = null;
        lockedSkuOrder = null;
        render();
      }
      return;
    }

    // Promo chip: click to focus SKU, click again to unselect
    const focusBtn = e.target.closest('[data-focus-sku]');
    if (focusBtn) {
      const sku = focusBtn.getAttribute('data-focus-sku');
      if (state.focusedSku === sku) {
        state.focusedSku = null;
      } else {
        state.focusedSku = sku;
        state.tags.clear();
        state.views.clear();
        state.query = '';
        state.openSkus.add(sku);
      }
      render();
      return;
    }

    // Tag filter: multi-select AND; clicking 'ALL' clears selection, clicking an active tag toggles it off
    const catBtn = e.target.closest('[data-cat]');
    if (catBtn) {
      const next = catBtn.getAttribute('data-cat');
      state.focusedSku = null;
      if (next === 'ALL') {
        state.tags.clear();
      } else if (state.tags.has(next)) {
        state.tags.delete(next);
      } else {
        state.tags.add(next);
      }
      render();
      return;
    }

    // Quick view filter: independent multi-select toggles (click again to deselect)
    const viewBtn = e.target.closest('[data-view]');
    if (viewBtn) {
      const next = viewBtn.getAttribute('data-view');
      state.focusedSku = null;
      if (state.views.has(next)) state.views.delete(next);
      else state.views.add(next);
      render();
      return;
    }

    // Sort segmented buttons
    const sortBtn = e.target.closest('[data-sort]');
    if (sortBtn) {
      state.sort = sortBtn.getAttribute('data-sort');
      render();
      return;
    }

    const resetBtn = e.target.closest('[data-reset]');
    if (resetBtn) { e.stopPropagation(); saveManual(resetBtn.getAttribute('data-reset'), ''); return; }

    const toggleEl = e.target.closest('[data-toggle]');
    if (toggleEl && !e.target.closest('a, input, button:not([data-toggle])')) {
      const sku = toggleEl.getAttribute('data-toggle');
      if (state.openSkus.has(sku)) state.openSkus.delete(sku);
      else state.openSkus.add(sku);
      render();
    }
  });

  document.addEventListener('input', e => {
    if (e.target.matches('[data-search]')) {
      state.focusedSku = null;
      state.query = e.target.value;
      render();
    }
  });

  document.addEventListener('change', e => {
    if (e.target.matches('[data-fx]')) {
      const which = e.target.getAttribute('data-fx');
      const v = parseFloat(e.target.value);
      if (v > 0) {
        if (which === 'cny') state.rateCny = v;
        if (which === 'gbp') state.rateGbp = v;
        if (which === 'eur') state.rateEur = v;
        render({ preserveOrder: true });
      }
    } else if (e.target.matches('[data-manual]')) {
      saveManual(e.target.getAttribute('data-manual'), e.target.value);
    }
  });

  render();
})();
