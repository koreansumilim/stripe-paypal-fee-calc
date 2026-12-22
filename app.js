/* ==========================================================================
   FeeClear — Stripe vs PayPal vs Square Fee & Reverse Payout Calculator
   --------------------------------------------------------------------------
   Rates checked 2026-12-23 against the providers' US pricing pages.
   - Stripe (US, standard pricing): 2.9% + $0.30 online card; +1.5% international
     cards; +1% if currency conversion is required; +0.5% manually entered cards;
     Terminal in-person 2.7% + $0.05; Stripe Billing add-on 0.7% of Billing volume;
     dispute fee $15.00; Instant Payouts 1.5% (min $0.50).
   - PayPal (US merchant, updated 2026-11-04): PayPal Checkout 3.49% + fixed fee
     (USD 0.49); card present via PayPal POS 2.29% + $0.09; +1.50% international
     commercial transactions; currency conversion spread 4.00% (goods/services).
   - Square (US, 2026 plans): Square Free online/invoice 3.3% + $0.30 (Online API
     2.9% + $0.30), in-person 2.6% + $0.15; Square Plus $49/mo: online 2.9% + $0.30,
     in-person 2.5% + $0.15; Square Premium $149/mo: online 2.9% + $0.30, in-person
     2.4% + $0.15; +1.5% international cards; Square settles in local currency
     (no currency conversion option modelled).
   Model: USD-denominated US merchant. No tax on fees, no negotiated/custom rates.
   ========================================================================== */
(function () {
  'use strict';

  var CFG = window.FEE_CLEAR_CONFIG || {};

  var POLICY = {
    checked: '2026-12-23',
    providers: ['stripe', 'paypal', 'square'],
    stripe: {
      name: 'Stripe',
      online: { pct: 0.029, fixed: 0.30, label: '2.9% + $0.30' },
      inPerson: { pct: 0.027, fixed: 0.05, label: '2.7% + $0.05' },
      intlPct: 0.015,
      fxPct: 0.01,
      billingPct: 0.007,
      monthlyFee: 0,
      baseLabel: { online: 'Online card · 2.9% + $0.30', inPerson: 'Terminal in-person · 2.7% + $0.05' },
      source: 'https://stripe.com/payments/pricing'
    },
    paypal: {
      name: 'PayPal',
      online: { pct: 0.0349, fixed: 0.49, label: '3.49% + $0.49' },
      inPerson: { pct: 0.0229, fixed: 0.09, label: '2.29% + $0.09' },
      intlPct: 0.015,
      fxPct: 0.04,
      billingPct: 0,
      monthlyFee: 0,
      baseLabel: { online: 'PayPal Checkout · 3.49% + $0.49', inPerson: 'PayPal POS card present · 2.29% + $0.09' },
      source: 'https://www.paypal.com/us/business/paypal-business-fees'
    },
    square: {
      name: 'Square',
      intlPct: 0.015,
      fxPct: 0,
      billingPct: 0,
      baseLabel: { online: 'Online · Square Free 3.3% + $0.30', inPerson: 'In-person · Square Free 2.6% + $0.15' },
      planNames: { free: 'Square Free', plus: 'Square Plus ($49/mo)', premium: 'Square Premium ($149/mo)' },
      plans: {
        free: {
          monthly: 0,
          online: { pct: 0.033, fixed: 0.30, label: '3.3% + $0.30' },
          inPerson: { pct: 0.026, fixed: 0.15, label: '2.6% + $0.15' }
        },
        plus: {
          monthly: 49,
          online: { pct: 0.029, fixed: 0.30, label: '2.9% + $0.30' },
          inPerson: { pct: 0.025, fixed: 0.15, label: '2.5% + $0.15' }
        },
        premium: {
          monthly: 149,
          online: { pct: 0.029, fixed: 0.30, label: '2.9% + $0.30' },
          inPerson: { pct: 0.024, fixed: 0.15, label: '2.4% + $0.15' }
        }
      },
      source: 'https://squareup.com/us/en/pricing'
    }
  };

  /* ------------------------------------------------------------------ *
   *  Helpers
   * ------------------------------------------------------------------ */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function numOf(v) { var n = Number(String(v == null ? '' : v).replace(/[^0-9.\-]/g, '')); return isFinite(n) ? n : 0; }
  function clamp(v, lo, hi) { v = Number(v); if (!isFinite(v)) return lo; return Math.max(lo, Math.min(hi, v)); }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function fmtUSD(x) {
    var n = Number(x) || 0;
    return '$' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function fmtPct(x) { return (Math.round((Number(x) || 0) * 10000) / 100).toFixed(2) + '%'; }

  /* ------------------------------------------------------------------ *
   *  Pure calculation
   * ------------------------------------------------------------------ */
  function baseRate(key, txType, squarePlan) {
    var p = POLICY[key];
    if (key === 'square') {
      var plan = p.plans[squarePlan] || p.plans.free;
      return plan[txType] || plan.online;
    }
    return p[txType] || p.online;
  }

  function quoteFor(key, amount, opts) {
    var p = POLICY[key];
    var base = baseRate(key, opts.txType, opts.squarePlan);
    var pct = base.pct;
    var parts = [];
    if (opts.international) { pct += p.intlPct; parts.push('international +' + fmtPct(p.intlPct)); }
    if (opts.fx && p.fxPct) { pct += p.fxPct; parts.push('FX +' + fmtPct(p.fxPct)); }
    if (opts.billing && key === 'stripe') { pct += p.billingPct; parts.push('Billing +' + fmtPct(p.billingPct)); }
    var fixed = base.fixed;
    var monthlyFee = 0;
    if (key === 'square') {
      var plan = p.plans[opts.squarePlan] || p.plans.free;
      monthlyFee = plan.monthly;
    }

    var fee, net, gross, effective;
    if (opts.mode === 'reverse') {
      gross = (amount + fixed) / (1 - pct);
      fee = gross - amount;
      net = amount;
      effective = gross > 0 ? fee / gross : 0;
    } else {
      gross = amount;
      fee = amount * pct + fixed;
      net = amount - fee;
      effective = amount > 0 ? fee / amount : 0;
    }

    var monthly = null;
    if (opts.volume > 0) {
      var monthlyGross = gross * opts.volume;
      var monthlyCost = fee * opts.volume + monthlyFee;
      monthly = { gross: monthlyGross, cost: monthlyCost, effective: monthlyGross > 0 ? monthlyCost / monthlyGross : 0 };
    }

    return {
      key: key,
      name: p.name,
      base: base,
      baseLabel: p.baseLabel ? p.baseLabel[opts.txType] : base.label,
      basePct: base.pct,
      pct: pct,
      fixed: fixed,
      parts: parts,
      fee: fee,
      net: net,
      gross: gross,
      effective: effective,
      monthlyFee: monthlyFee,
      monthly: monthly
    };
  }

  function calcFees(raw) {
    raw = raw || {};
    var amount = Math.max(0, numOf(raw.amount));
    var mode = raw.mode === 'reverse' ? 'reverse' : 'forward';
    var txType = raw.txType === 'inPerson' ? 'inPerson' : 'online';
    var squarePlan = ['free', 'plus', 'premium'].indexOf(raw.squarePlan) >= 0 ? raw.squarePlan : 'free';
    var opts = {
      mode: mode,
      txType: txType,
      squarePlan: squarePlan,
      international: !!raw.international,
      fx: !!raw.fx,
      billing: !!raw.billing,
      volume: Math.max(0, Math.round(numOf(raw.volume)))
    };
    var quotes = POLICY.providers.map(function (key) { return quoteFor(key, amount, opts); });
    var best;
    if (mode === 'reverse') {
      best = quotes.slice().sort(function (a, b) { return a.gross - b.gross; })[0];
    } else {
      best = quotes.slice().sort(function (a, b) { return b.net - a.net; })[0];
    }
    var worst = quotes.slice().sort(function (a, b) {
      return mode === 'reverse' ? b.gross - a.gross : a.net - b.net;
    })[0];
    return {
      input: { amount: amount, mode: mode, txType: txType, squarePlan: squarePlan, international: opts.international, fx: opts.fx, billing: opts.billing, volume: opts.volume },
      quotes: quotes,
      best: best,
      worst: worst,
      spread: mode === 'reverse' ? (worst.gross - best.gross) : (best.net - worst.net)
    };
  }

  /* ------------------------------------------------------------------ *
   *  DOM
   * ------------------------------------------------------------------ */
  var state = { mode: 'forward' };

  function readForm() {
    return {
      amount: $('#fc-amount') ? $('#fc-amount').value : 100,
      mode: state.mode,
      txType: $('#fc-txtype') ? $('#fc-txtype').value : 'online',
      squarePlan: $('#fc-square-plan') ? $('#fc-square-plan').value : 'free',
      international: $('#fc-intl') ? $('#fc-intl').checked : false,
      fx: $('#fc-fx') ? $('#fc-fx').checked : false,
      billing: $('#fc-billing') ? $('#fc-billing').checked : false,
      volume: $('#fc-volume') ? $('#fc-volume').value : 0
    };
  }
  function setText(sel, text) { var el = $(sel); if (el) el.textContent = text; }

  function render() {
    var res = calcFees(readForm());
    var forward = res.input.mode !== 'reverse';

    $all('.mode-tab').forEach(function (btn) {
      var on = btn.getAttribute('data-mode') === res.input.mode;
      btn.classList.toggle('is-on', on); btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });

    var amountLabel = $('#fc-amount-label');
    if (amountLabel) amountLabel.innerHTML = forward ? 'Sale amount <span class="unit">USD</span>' : 'Target net payout <span class="unit">USD</span>';
    setText('#fc-amount-hint', forward
      ? 'Enter the amount you charge the customer. The calculator shows what lands in your account after each provider’s fee.'
      : 'Enter the amount you want to receive after fees. The calculator works backwards to the gross charge.');

    // best headline
    setText('#fc-best-kicker', forward ? 'Lowest fee for this sale' : 'Lowest gross charge for this payout');
    setText('#fc-best-name', res.best.name + ' is the cheapest here');
    setText('#fc-best-amount', forward ? fmtUSD(res.best.net) : fmtUSD(res.best.gross));
    setText('#fc-best-sub', forward
      ? 'Net payout on a ' + fmtUSD(res.input.amount) + ' sale · fee ' + fmtUSD(res.best.fee) + ' (' + fmtPct(res.best.effective) + ')'
      : 'Gross charge to net ' + fmtUSD(res.input.amount) + ' · fee ' + fmtUSD(res.best.fee) + ' (' + fmtPct(res.best.effective) + ')');
    setText('#fc-spread', res.input.amount > 0
      ? (forward ? 'Spread between cheapest and priciest: ' : 'Extra gross charge vs cheapest: ') + fmtUSD(res.spread)
      : 'Enter an amount to compare.');

    // per-provider cards
    res.quotes.forEach(function (q) {
      var root = $('#quote-' + q.key);
      if (root) root.classList.toggle('is-best', q.key === res.best.key);
      var main = $('#quote-' + q.key + '-main');
      var sub = $('#quote-' + q.key + '-sub');
      if (main) main.textContent = forward ? fmtUSD(q.net) : fmtUSD(q.gross);
      if (sub) sub.textContent = forward
        ? 'Fee ' + fmtUSD(q.fee) + ' · ' + fmtPct(q.effective) + ' effective'
        : 'Fee ' + fmtUSD(q.fee) + ' · ' + fmtPct(q.effective) + ' effective';
      var rate = $('#quote-' + q.key + '-rate');
      if (rate) rate.textContent = fmtPct(q.pct) + ' + ' + fmtUSD(q.fixed);
      var badge = $('#quote-' + q.key + '-badge');
      if (badge) {
        badge.textContent = q.key === res.best.key ? 'Best' : '';
        badge.hidden = q.key !== res.best.key;
      }
      var monthly = $('#quote-' + q.key + '-monthly');
      if (monthly) {
        if (q.monthly) monthly.textContent = 'Monthly at ' + res.input.volume + ' sales: ' + fmtUSD(q.monthly.cost) + ' fees · ' + fmtPct(q.monthly.effective) + ' effective' + (q.monthlyFee ? ' (incl. ' + fmtUSD(q.monthlyFee) + ' plan)' : '');
        else monthly.textContent = '';
        monthly.hidden = !q.monthly;
      }
    });

    // comparison table
    var tbody = $('#fc-compare-body');
    if (tbody) {
      var html = '';
      res.quotes.forEach(function (q) {
        html += '<tr' + (q.key === res.best.key ? ' class="is-best"' : '') + '>' +
          '<th scope="row">' + esc(q.name) + (q.key === res.best.key ? ' <em>Best</em>' : '') + '</th>' +
          '<td class="num">' + esc(q.base.label) + '</td>' +
          '<td class="num">' + (q.parts.length ? esc(q.parts.join(' · ')) : '—') + '</td>' +
          '<td class="num">' + fmtUSD(q.fee) + '</td>' +
          '<td class="num"><strong>' + fmtUSD(q.net) + '</strong></td>' +
          '<td class="num">' + fmtPct(q.effective) + '</td>' +
          '<td class="num"><strong>' + fmtUSD(q.gross) + '</strong></td>' +
          '<td class="num">' + (q.monthly ? fmtUSD(q.monthly.cost) + ' <small>(' + fmtPct(q.monthly.effective) + ')</small>' : '—') + '</td>' +
        '</tr>';
      });
      tbody.innerHTML = html;
    }

    // note line
    var note = $('#fc-note');
    if (note) {
      var bits = [];
      if (res.input.international) bits.push('international card +1.5%');
      if (res.input.fx) bits.push('currency conversion: Stripe +1% / PayPal 4% / Square n/a');
      if (res.input.billing) bits.push('Stripe Billing +0.7% (Stripe only)');
      if (res.input.txType === 'inPerson') bits.push('in-person card-present rates');
      note.textContent = bits.length ? 'Applied: ' + bits.join(' · ') + '.' : 'Standard US rates, USD settlement. Add international cards, currency conversion or in-person rates above.';
    }
  }

  /* URL query */
  function b(v) { return v ? '1' : '0'; }
  function setUrlQuery() {
    if (!history.replaceState) return;
    var f = readForm();
    var q = ['a=' + Math.round(numOf(f.amount) * 100) / 100, 'm=' + f.mode, 't=' + f.txType, 'sp=' + f.squarePlan,
      'intl=' + b(f.international), 'fx=' + b(f.fx), 'bill=' + b(f.billing), 'vol=' + Math.round(numOf(f.volume))].join('&');
    try { history.replaceState(null, '', '?' + q + location.hash); } catch (e) { /* ignore */ }
  }
  function setVal(sel, v) { var el = $(sel); if (el && v != null) el.value = v; }
  function setChk(sel, v) { var el = $(sel); if (el) el.checked = (v === '1'); }
  function applyQuery() {
    var p = new URLSearchParams(location.search);
    if (!p.toString()) return;
    if (p.has('a')) setVal('#fc-amount', p.get('a'));
    if (p.has('m')) state.mode = p.get('m') === 'reverse' ? 'reverse' : 'forward';
    if (p.has('t')) setVal('#fc-txtype', p.get('t'));
    if (p.has('sp')) setVal('#fc-square-plan', p.get('sp'));
    if (p.has('intl')) setChk('#fc-intl', p.get('intl'));
    if (p.has('fx')) setChk('#fc-fx', p.get('fx'));
    if (p.has('bill')) setChk('#fc-billing', p.get('bill'));
    if (p.has('vol')) setVal('#fc-volume', p.get('vol'));
  }
  function resetForm() {
    state.mode = 'forward';
    setVal('#fc-amount', 100);
    setVal('#fc-txtype', 'online');
    setVal('#fc-square-plan', 'free');
    setChk('#fc-intl', '0'); setChk('#fc-fx', '0'); setChk('#fc-billing', '0');
    setVal('#fc-volume', 0);
    render(); setUrlQuery();
  }

  function toast(msg) {
    var el = $('#toast'); if (!el) return;
    el.textContent = msg; el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.hidden = true; }, 2200);
  }
  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast(done); }, function () { fallbackCopy(text, done); });
    } else { fallbackCopy(text, done); }
  }
  function fallbackCopy(text, done) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select(); document.execCommand('copy'); document.body.removeChild(ta); toast(done);
    } catch (e) { toast('Copy failed — select the text and copy manually.'); }
  }
  function summaryText() {
    var res = calcFees(readForm());
    var forward = res.input.mode !== 'reverse';
    var lines = ['FeeClear — Stripe vs PayPal vs Square', (forward ? 'Sale ' : 'Target net ') + fmtUSD(res.input.amount) + ' · ' + res.input.txType + (res.input.international ? ' · international' : '') + (res.input.fx ? ' · currency conversion' : '')];
    res.quotes.forEach(function (q) {
      lines.push(q.name + ': fee ' + fmtUSD(q.fee) + ' · ' + (forward ? 'net ' + fmtUSD(q.net) : 'gross ' + fmtUSD(q.gross)) + ' · ' + fmtPct(q.effective));
    });
    lines.push('Cheapest: ' + res.best.name);
    return lines.join('\n');
  }

  /* Slots: own product card + affiliate inset */
  function renderSlots() {
    var promo = CFG.promoCard || {};
    var promoSlot = document.getElementById('promo-slot');
    if (promoSlot) {
      if (promo.enabled && promo.url) {
        promoSlot.hidden = false; promoSlot.setAttribute('data-slot-state', 'active');
        var bullets = Array.isArray(promo.bullets) && promo.bullets.length
          ? '<ul class="promo-bullets">' + promo.bullets.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '';
        promoSlot.innerHTML =
          '<aside class="promo-card" id="promo-card" aria-label="' + esc(promo.title || 'Recommended product') + '">' +
            '<div class="promo-body">' +
              '<span class="promo-badge">' + esc(promo.kicker || 'Recommended') + '</span>' +
              '<h3 class="promo-title">' + esc(promo.title || '') + '</h3>' +
              '<p class="promo-desc">' + esc(promo.description || '') + '</p>' + bullets +
              (promo.note ? '<p class="promo-note">' + esc(promo.note) + '</p>' : '') +
            '</div>' +
            '<div class="promo-action"><a class="btn btn-primary" id="promo-cta" href="' + esc(promo.url) + '" target="_blank" rel="' + esc(promo.rel || 'noopener sponsored') + '">' + esc(promo.ctaLabel || 'Check it out') + '</a></div>' +
          '</aside>';
      } else { promoSlot.hidden = true; promoSlot.setAttribute('data-slot-state', 'off'); promoSlot.innerHTML = ''; }
    }

    var aff = CFG.affiliateCard || {};
    var affSlot = document.getElementById('affiliate-slot');
    if (affSlot) {
      if (aff.enabled && aff.url) {
        affSlot.hidden = false; affSlot.setAttribute('data-slot-state', 'active');
        affSlot.innerHTML =
          '<aside class="affiliate-inset" id="affiliate-card" aria-label="' + esc(aff.tag || "Editor's tip") + '">' +
            '<p class="affiliate-line">' +
              '<span class="affiliate-tag">' + esc(aff.tag || "Editor's tip") + '</span> ' +
              '<strong>' + esc(aff.question || '') + '</strong> ' +
              '<span>' + esc(aff.text || '') + '</span> ' +
              '<a class="affiliate-cta" id="affiliate-cta" href="' + esc(aff.url) + '" target="_blank" rel="' + esc(aff.rel || 'sponsored noopener') + '">' + esc(aff.ctaLabel || 'Try free →') + '</a>' +
            '</p>' +
            '<p class="affiliate-note" id="affiliate-disclosure">' + esc(aff.note || 'Affiliate link — we may earn a commission at no extra cost to you.') + '</p>' +
          '</aside>';
      } else { affSlot.hidden = true; affSlot.setAttribute('data-slot-state', 'off'); affSlot.innerHTML = ''; }
    }
  }

  function init() {
    if (!$('#fee-form')) return;
    applyQuery();

    $all('.mode-tab').forEach(function (btn) {
      btn.addEventListener('click', function () { state.mode = btn.getAttribute('data-mode') === 'reverse' ? 'reverse' : 'forward'; render(); setUrlQuery(); });
    });
    var form = $('#fee-form');
    form.addEventListener('submit', function (e) { e.preventDefault(); render(); setUrlQuery(); });
    form.addEventListener('input', function () { render(); setUrlQuery(); });
    form.addEventListener('change', function () { render(); setUrlQuery(); });

    $all('.chip-btn[data-amount]').forEach(function (btn) {
      btn.addEventListener('click', function () { setVal('#fc-amount', btn.getAttribute('data-amount')); render(); setUrlQuery(); });
    });
    var reset = $('#fee-reset'); if (reset) reset.addEventListener('click', resetForm);
    var copyBtn = $('#copy-result'); if (copyBtn) copyBtn.addEventListener('click', function () { copyText(summaryText(), 'Copied the result.'); });
    var linkBtn = $('#copy-link'); if (linkBtn) linkBtn.addEventListener('click', function () { copyText(location.href.split('#')[0] + location.search, 'Link copied.'); });

    renderSlots();
    render();
  }

  window.FeeClearCalc = {
    POLICY: POLICY,
    quoteFor: quoteFor,
    calcFees: calcFees,
    fmtUSD: fmtUSD
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
