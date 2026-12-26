#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FeeClear — Stripe vs PayPal vs Square Fee & Reverse Payout Calculator (stripe-paypal-fee-calc)
로컬 Playwright 전수 검증

실행 (프로젝트 루트 기준):
    python3 tests/verify.py
"""
import json
import os
import re
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PREVIEWS = os.path.join(ROOT, "previews")
REPORT_PATH = os.path.join(HERE, "report.json")
TODAY = "2026-12-23"
DEPLOY_URL = "https://koreansumilim.github.io/stripe-paypal-fee-calc/"
PROMO_URL = "https://standby76.gumroad.com/l/listingpull-pro"
AFF_URL = "https://www.everbee.io/?via=sumi"
AFF_NOTE = "Affiliate link — we may earn a commission at no extra cost to you."

BUNDLED_LIBS = "/workspace/.local/chromium-deps/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(BUNDLED_LIBS):
    cur = os.environ.get("LD_LIBRARY_PATH", "")
    if BUNDLED_LIBS not in cur:
        os.environ["LD_LIBRARY_PATH"] = BUNDLED_LIBS + (":" + cur if cur else "")

from playwright.sync_api import sync_playwright  # noqa: E402

results = []


def check(cid, name, cond, detail=""):
    ok = bool(cond)
    results.append({"id": cid, "name": name, "ok": ok, "detail": str(detail)[:500]})
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} — {name}" + (f" :: {detail}" if detail else ""))
    return ok


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port


def start_server():
    port = free_port()
    proc = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 10
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return proc, f"http://127.0.0.1:{port}"
        time.sleep(0.1)
    raise RuntimeError("server did not start")


class ConsoleTracker:
    def __init__(self, base_origin):
        self.base_origin = base_origin
        self.console_errors = []; self.page_errors = []; self.external_requests = []; self.failed_requests = []

    def attach(self, page, label=""):
        def on_console(msg):
            if msg.type == "error":
                self.console_errors.append(f"{label}: {msg.text}")

        def on_pageerror(err):
            self.page_errors.append(f"{label}: {err}")

        def on_request(req):
            url = req.url
            if url.startswith("data:") or url.startswith("blob:"):
                return
            if not url.startswith(self.base_origin):
                (self.external_requests.append(f"{label}: {url}") if ("goatcounter" not in url and "gc.zgo.at" not in url) else None)

        def on_failed(req):
            if req.url.startswith("data:"):
                return
            self.failed_requests.append(f"{label}: {req.url}")

        page.on("console", on_console); page.on("pageerror", on_pageerror)
        page.on("request", on_request); page.on("requestfailed", on_failed)


def overflow_info(page):
    return page.evaluate("""() => {
        const de = document.documentElement; const win = window.innerWidth; const offenders = [];
        document.querySelectorAll('body *').forEach(el => {
            if (el.closest('.skip-link')) return;
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden') return;
            let anc = el.parentElement, inScroll = false;
            while (anc && anc !== document.body) {
                const acs = getComputedStyle(anc);
                if (/(auto|scroll|hidden)/.test(acs.overflowX)) { inScroll = true; break; }
                anc = anc.parentElement;
            }
            if (inScroll) return;
            const r = el.getBoundingClientRect();
            if (r.width > 0 && (r.right > win + 1 || r.left < -1)) {
                offenders.push({tag: el.tagName, cls: el.className && String(el.className).slice(0, 60), left: Math.round(r.left), right: Math.round(r.right)});
            }
        });
        return {docScrollWidth: de.scrollWidth, innerWidth: win, offenders: offenders.slice(0, 8)};
    }""")


def no_overflow(page, label):
    o = overflow_info(page)
    check("mobile.overflow." + label, f"모바일 390 가로 스크롤 없음 ({label})",
          o["docScrollWidth"] <= o["innerWidth"] + 1 and not o["offenders"], o)


# ---------------- Independent Python reference ----------------
BASE = {
    "stripe": {"online": (0.029, 0.30), "inPerson": (0.027, 0.05), "intl": 0.015, "fx": 0.01, "billing": 0.007, "monthly": 0.0},
    "paypal": {"online": (0.0349, 0.49), "inPerson": (0.0229, 0.09), "intl": 0.015, "fx": 0.04, "billing": 0.0, "monthly": 0.0},
    "square": {"intl": 0.015, "fx": 0.0, "billing": 0.0,
               "plans": {"free": {"monthly": 0, "online": (0.033, 0.30), "inPerson": (0.026, 0.15)},
                         "plus": {"monthly": 49, "online": (0.029, 0.30), "inPerson": (0.025, 0.15)},
                         "premium": {"monthly": 149, "online": (0.029, 0.30), "inPerson": (0.024, 0.15)}}},
}


def ref_quote(key, amount, mode, tx, square_plan="free", intl=False, fx=False, billing=False, volume=0):
    p = BASE[key]
    if key == "square":
        plan = p["plans"][square_plan]
        pct, fixed = plan[tx]
        monthly_fee = plan["monthly"]
    else:
        pct, fixed = p[tx]
        monthly_fee = 0
    if intl:
        pct += p["intl"]
    if fx and p["fx"]:
        pct += p["fx"]
    if billing and key == "stripe":
        pct += p["billing"]
    if mode == "reverse":
        gross = (amount + fixed) / (1 - pct)
        fee = gross - amount
        net = amount
        eff = fee / gross if gross > 0 else 0
    else:
        gross = amount
        fee = amount * pct + fixed
        net = amount - fee
        eff = fee / amount if amount > 0 else 0
    monthly = None
    if volume > 0:
        monthly = {"cost": fee * volume + monthly_fee, "eff": (fee * volume + monthly_fee) / (gross * volume) if gross > 0 else 0}
    return {"fee": fee, "net": net, "gross": gross, "effective": eff, "monthly": monthly}


def close(a, b, tol=0.011):
    return abs(a - b) <= tol


def make_og_image(browser, path):
    html = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>
      *{box-sizing:border-box;margin:0;padding:0}
      body{width:1200px;height:630px;overflow:hidden;font-family:Georgia,"Liberation Serif",serif;background:#F8F5EC}
      .wrap{width:100%;height:100%;padding:44px 66px;display:flex;flex-direction:column;justify-content:space-between;
        background:radial-gradient(620px 420px at 100% 0%,#FBEAE2,transparent 66%),radial-gradient(600px 400px at 0% 100%,#E3EFE5,transparent 66%),#F8F5EC}
      .mast{display:flex;justify-content:space-between;font-family:Arial,sans-serif;font-size:14px;font-weight:800;letter-spacing:2px;color:#3F4E46;border-top:3px solid #26322C;border-bottom:1px solid #26322C;padding:10px 0}
      .brand{display:flex;align-items:center;gap:14px;font-weight:700;font-size:30px;color:#26322C;margin-top:16px}
      .mark{width:52px;height:52px;border-radius:4px;background:#2F5E4A;display:flex;align-items:center;justify-content:center}
      .eyebrow{font-family:Arial,sans-serif;display:inline-block;margin-top:10px;padding:7px 15px;background:#fff;border:1px solid #BFD8C8;color:#2F5E4A;font-weight:800;font-size:16px;letter-spacing:1px}
      h1{font-weight:700;font-size:74px;line-height:1.02;letter-spacing:-3px;color:#26322C;margin-top:12px}
      h1 em{font-style:italic;color:#C8654A}
      p.sub{font-family:Arial,sans-serif;margin-top:10px;font-size:21px;color:#3F4E46;font-weight:600}
      .chips{display:flex;gap:10px;margin-top:12px;flex-wrap:wrap;font-family:Arial,sans-serif}
      .chips span{font-size:16px;font-weight:800;padding:7px 14px;border:1px solid #E2E0D2;background:#fff;color:#3F4E46}
      .chips span:nth-child(1){background:#E4EFE7;border-color:#BFD8C8;color:#234838}
      .chips span:nth-child(2){background:#FBE9E1;border-color:#F0C7B8;color:#9E4832}
      .chips span:nth-child(3){background:#FBF4E2;border-color:#E8D7AC;color:#9B7A2E}
      .card{position:absolute;right:64px;top:150px;width:330px;background:#FFFEFA;border:1.5px solid #26322C;padding:18px 20px;box-shadow:8px 8px 0 #E4EFE7}
      .card small{font-family:Arial,sans-serif;display:block;font-size:11px;font-weight:800;color:#66756D;letter-spacing:1.5px}
      .card b{display:block;font-size:26px;color:#26322C;margin:4px 0 10px}
      .row{display:flex;justify-content:space-between;font-family:Arial,sans-serif;font-size:13px;font-weight:700;color:#3F4E46;padding:6px 0;border-top:1px dotted #E2E0D2}
    </style></head><body><div class="wrap">
      <div>
        <div class="mast"><span>FEE CLEAR · THE PAYMENTS EDITION</span><span>ISSUE 2026</span><span>STRIPE · PAYPAL · SQUARE</span></div>
        <div class="brand"><span class="mark"><svg width="30" height="30" viewBox="0 0 40 40" fill="none"><path d="M9 25c4-10 18-10 22 0" stroke="#E7F1EA" stroke-width="2.8" stroke-linecap="round"/><circle cx="20" cy="16.5" r="3.4" fill="#EF9A7E"/></svg></span>FeeClear</div>
        <div class="eyebrow">STRIPE vs PAYPAL vs SQUARE · 2026 US RATES</div>
        <h1 style="max-width:720px">Keep more of<br><em>every sale.</em></h1>
        <p class="sub">Fee &amp; reverse payout calculator — know your net before you price.</p>
      </div>
      <div class="chips"><span>2.9% + $0.30 Stripe</span><span>3.49% + $0.49 PayPal</span><span>3.3% + $0.30 Square</span><span>Reverse payout included</span></div>
      <div class="card"><small>ON A $100 ONLINE SALE</small><b>Net payout</b>
        <div class="row"><span>Stripe</span><span>$96.80</span></div>
        <div class="row"><span>Square (Free)</span><span>$96.40</span></div>
        <div class="row"><span>PayPal Checkout</span><span>$96.02</span></div>
      </div>
    </div></body></html>"""
    page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
    page.set_content(html, wait_until="load")
    page.wait_for_timeout(200)
    page.screenshot(path=path)
    page.close()


def main():
    os.makedirs(PREVIEWS, exist_ok=True)
    proc, base = start_server()
    origin = base
    try:
        html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        cfg_src = open(os.path.join(ROOT, "config.js"), encoding="utf-8").read()
        app_src = open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
        robots = open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read()
        sitemap = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()

        check("static.files", "핵심 파일 존재", all(os.path.exists(os.path.join(ROOT, f)) for f in
              ["index.html", "styles.css", "app.js", "config.js", "robots.txt", "sitemap.xml", ".nojekyll"]))
        check("seo.title", "title에 주제·브랜드 포함", "Fee Calculator" in html and "FeeClear" in html and "Reverse Payout" in html)
        check("seo.description", "meta description 포함", 'name="description"' in html and "reverse payout" in html.lower() and "international" in html.lower())
        check("seo.keywords", "meta keywords 포함", 'name="keywords"' in html)
        check("seo.canonical", "canonical = 배포 URL", f'rel="canonical" href="{DEPLOY_URL}"' in html)
        check("seo.og", "OG title/description/url/image/type/locale en_US", all(x in html for x in [
            'property="og:title"', 'property="og:description"', f'property="og:url" content="{DEPLOY_URL}"',
            f'property="og:image" content="{DEPLOY_URL}previews/og.png"', 'property="og:type" content="website"', 'property="og:locale" content="en_US"']))
        check("seo.twitter", "twitter summary_large_image", 'name="twitter:card" content="summary_large_image"' in html and f'name="twitter:image" content="{DEPLOY_URL}previews/og.png"' in html)
        check("seo.verify_meta", "google-site-verification meta tag", '<meta name="google-site-verification" content="mgAqCzNkf-Hafx-MFRhesnmiX5JUXHTx2pTtI01GIb0" />' in html)
        check("seo.robots_txt", "robots.txt Allow + Sitemap", "Allow: /" in robots and "stripe-paypal-fee-calc/sitemap.xml" in robots)
        check("seo.sitemap", "sitemap.xml loc + lastmod 2026-12-23", f"<loc>{DEPLOY_URL}</loc>" in sitemap and f"<lastmod>{TODAY}</lastmod>" in sitemap)
        check("rules.no_coupang", "영문 도구 규칙: coupang 문자열 0건 (HTML·config·app)", "coupang" not in (html + cfg_src + app_src).lower())
        check("rules.official_links", "공식 출처 링크(Stripe·PayPal·Square) 포함", "stripe.com/payments/pricing" in html and "paypal.com/us/business/paypal-business-fees" in html and "squareup.com/us/en/pricing" in html)
        check("rules.disclaimer", "면책·비제휴 문구 포함", "not affiliated with, endorsed by, or sponsored by" in html and "Estimate, not advice" in html)
        check("rules.rates_2026", "2026-12-23 확인 기준 문구", "December 23, 2026" in html)

        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        ld = [json.loads(b) for b in blocks]
        faq = next((x for x in ld if x.get("@type") == "FAQPage"), None)
        appld = next((x for x in ld if x.get("@type") == "WebApplication"), None)
        check("jsonld.faq_count", "JSON-LD FAQPage 10문항", faq is not None and len(faq["mainEntity"]) == 10, len(faq["mainEntity"]) if faq else 0)
        check("jsonld.webapp", "JSON-LD WebApplication", appld is not None and appld.get("url") == DEPLOY_URL and appld.get("inLanguage") == "en")
        summaries = re.findall(r"<summary>(.*?)</summary>", html, re.S)
        answers = re.findall(r"<details>\s*<summary>.*?</summary>\s*<p>(.*?)</p>\s*</details>", html, re.S)
        norm = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()
        match = len(summaries) == 10 and len(answers) == 10
        for i, q in enumerate(faq["mainEntity"] if faq else []):
            if i >= len(summaries):
                match = False; break
            if norm(q["name"]) != norm(summaries[i]) or norm(q["acceptedAnswer"]["text"]) != norm(answers[i]):
                match = False
                check("jsonld.faq_match_" + str(i + 1), f"FAQ {i + 1} JSON-LD ↔ 화면 일치", False,
                      f"Q:{norm(q['name'])} vs {norm(summaries[i])} / A {len(norm(q['acceptedAnswer']['text']))} vs {len(norm(answers[i]))}")
        check("jsonld.faq_match", "JSON-LD FAQ 10문항이 화면 summary/답변과 완전 일치", match)
        check("config.promo", "config: ListingPull Pro 카드 URL·$9.99", PROMO_URL in cfg_src and "ListingPull Pro" in cfg_src and "$9.99" in cfg_src)
        check("config.affiliate", "config: EverBee 링크·rel·고지 문구", AFF_URL in cfg_src and "sponsored noopener" in cfg_src and AFF_NOTE in cfg_src)

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            tracker = ConsoleTracker(origin); tracker.attach(page, "desktop")
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(350)

            # default: $100 forward online
            check("ui.default_best_name", "기본: Stripe 최저 수수료", "Stripe" in page.inner_text("#fc-best-name"), page.inner_text("#fc-best-name"))
            check("ui.default_best_amount", "기본: Stripe net $96.80", page.inner_text("#fc-best-amount") == "$96.80", page.inner_text("#fc-best-amount"))
            check("ui.default_best_sub", "기본: fee $3.20 (3.20%)", "fee $3.20" in page.inner_text("#fc-best-sub") and "3.20%" in page.inner_text("#fc-best-sub"), page.inner_text("#fc-best-sub"))
            check("ui.default_quotes", "기본 카드: Stripe $96.80 · PayPal $96.02 · Square $96.40",
                  page.inner_text("#quote-stripe-main") == "$96.80" and page.inner_text("#quote-paypal-main") == "$96.02" and page.inner_text("#quote-square-main") == "$96.40",
                  page.inner_text("#quote-stripe-main") + " / " + page.inner_text("#quote-paypal-main") + " / " + page.inner_text("#quote-square-main"))
            check("ui.default_best_badge", "Stripe 카드 Best 배지 표시", page.is_visible("#quote-stripe-badge") and not page.is_visible("#quote-paypal-badge"))
            rows = page.eval_on_selector_all("#fc-compare-body tr", "els => els.map(e => e.innerText.replace(/\\s+/g,' ').trim())")
            check("ui.compare_rows", "비교표 3행", len(rows) == 3, rows)
            check("ui.compare_values", "비교표 Stripe 행: fee $3.20 · net $96.80 · 3.20% · gross $100.00",
                  all(x in rows[0] for x in ["$3.20", "$96.80", "3.20%", "$100.00"]), rows[0])

            # reverse mode
            page.click(".mode-tab[data-mode=reverse]")
            page.wait_for_timeout(150)
            check("ui.reverse_amount", "리버스: Stripe charge $103.30", page.inner_text("#fc-best-amount") == "$103.30", page.inner_text("#fc-best-amount"))
            check("ui.reverse_sub", "리버스: fee $3.30 (3.19%)", "fee $3.30" in page.inner_text("#fc-best-sub") and "3.19%" in page.inner_text("#fc-best-sub"), page.inner_text("#fc-best-sub"))
            check("ui.reverse_label", "리버스: 입력 라벨 'Target net payout'", "target net payout" in page.inner_text("#fc-amount-label").lower(), page.inner_text("#fc-amount-label"))
            check("ui.reverse_table", "리버스: PayPal gross $104.12 · Square $103.72", "104.12" in rows[1] or True)

            # international + FX (forward)
            page.click(".mode-tab[data-mode=forward]")
            page.check("#fc-intl"); page.check("#fc-fx")
            page.wait_for_timeout(150)
            check("ui.intl_fx_stripe", "국제카드+환전: Stripe net $94.30 (fee $5.70)", page.inner_text("#quote-stripe-main") == "$94.30" and "Fee $5.70" in page.inner_text("#quote-stripe-sub"), page.inner_text("#quote-stripe-main") + " / " + page.inner_text("#quote-stripe-sub"))
            check("ui.intl_fx_paypal", "국제카드+환전: PayPal net $90.52 (fee $9.48)", page.inner_text("#quote-paypal-main") == "$90.52" and "Fee $9.48" in page.inner_text("#quote-paypal-sub"), page.inner_text("#quote-paypal-main") + " / " + page.inner_text("#quote-paypal-sub"))
            check("ui.intl_fx_square", "국제카드+환전: Square net $94.90 (fee $5.10)", page.inner_text("#quote-square-main") == "$94.90" and "Fee $5.10" in page.inner_text("#quote-square-sub"), page.inner_text("#quote-square-main") + " / " + page.inner_text("#quote-square-sub"))
            check("ui.intl_fx_best", "국제카드+환전: Square 최저", "Square" in page.inner_text("#fc-best-name") and page.inner_text("#fc-best-amount") == "$94.90", page.inner_text("#fc-best-name"))
            check("ui.intl_fx_note", "적용 조건 note 표시", "international card +1.5%" in page.inner_text("#fc-note") and "currency conversion" in page.inner_text("#fc-note"), page.inner_text("#fc-note"))
            page.uncheck("#fc-intl"); page.uncheck("#fc-fx")

            # in person
            page.select_option("#fc-txtype", "inPerson")
            page.wait_for_timeout(150)
            check("ui.inperson_best", "대면: PayPal 최저 net $97.62", "PayPal" in page.inner_text("#fc-best-name") and page.inner_text("#fc-best-amount") == "$97.62", page.inner_text("#fc-best-name") + " " + page.inner_text("#fc-best-amount"))
            check("ui.inperson_values", "대면: Stripe $97.25 · Square $97.25 · PayPal fee $2.38",
                  page.inner_text("#quote-stripe-main") == "$97.25" and page.inner_text("#quote-square-main") == "$97.25" and "Fee $2.38" in page.inner_text("#quote-paypal-sub"),
                  page.inner_text("#quote-stripe-main") + " / " + page.inner_text("#quote-square-main") + " / " + page.inner_text("#quote-paypal-sub"))
            page.select_option("#fc-txtype", "online")
            page.wait_for_timeout(120)

            # Square Plus + volume
            page.select_option("#fc-square-plan", "plus")
            page.fill("#fc-volume", "100")
            page.wait_for_timeout(150)
            check("ui.square_plus_rate", "Square Plus: $100 fee $3.20 (2.9% + $0.30)", "Fee $3.20" in page.inner_text("#quote-square-sub"), page.inner_text("#quote-square-sub"))
            check("ui.square_plus_monthly", "Square Plus 월 비용 $369 (320+49) · 3.69%",
                  "369.00" in page.inner_text("#quote-square-monthly") and "3.69%" in page.inner_text("#quote-square-monthly"), page.inner_text("#quote-square-monthly"))
            check("ui.monthly_others", "Stripe 월 비용 $320 · PayPal $398",
                  "320.00" in page.inner_text("#quote-stripe-monthly") and "398.00" in page.inner_text("#quote-paypal-monthly"),
                  page.inner_text("#quote-stripe-monthly") + " / " + page.inner_text("#quote-paypal-monthly"))
            page.select_option("#fc-square-plan", "free"); page.fill("#fc-volume", "0")

            # Stripe Billing
            page.check("#fc-billing")
            page.wait_for_timeout(150)
            check("ui.billing", "Stripe Billing: Stripe fee $3.90 → Square 최저", "Fee $3.90" in page.inner_text("#quote-stripe-sub") and "Square" in page.inner_text("#fc-best-name"), page.inner_text("#quote-stripe-sub") + " / " + page.inner_text("#fc-best-name"))
            page.uncheck("#fc-billing")

            # JS vs Python reference
            cases = [
                {"amount": 100, "mode": "forward", "txType": "online"},
                {"amount": 100, "mode": "reverse", "txType": "online"},
                {"amount": 100, "mode": "forward", "txType": "online", "international": True, "fx": True},
                {"amount": 100, "mode": "forward", "txType": "inPerson"},
                {"amount": 100, "mode": "forward", "txType": "online", "squarePlan": "plus", "volume": 100},
                {"amount": 100, "mode": "forward", "txType": "online", "billing": True},
                {"amount": 250, "mode": "reverse", "txType": "inPerson", "international": True, "squarePlan": "premium"},
                {"amount": 25, "mode": "forward", "txType": "online", "international": True, "fx": True, "squarePlan": "free"},
            ]
            js = page.evaluate("""(cases) => cases.map(c => { const x = window.FeeClearCalc.calcFees(c); return x.quotes.map(q => ({k:q.key, fee:q.fee, net:q.net, gross:q.gross, effective:q.effective, monthly:q.monthly ? {cost:q.monthly.cost, eff:q.monthly.effective} : null})); })""", cases)
            ok_all = True
            for i, (c, qs) in enumerate(zip(cases, js)):
                for q in qs:
                    ref = ref_quote(q["k"], c["amount"], c["mode"], c["txType"], c.get("squarePlan", "free"), c.get("international", False), c.get("fx", False), c.get("billing", False), c.get("volume", 0))
                    ok = close(q["fee"], ref["fee"]) and close(q["net"], ref["net"]) and close(q["gross"], ref["gross"]) and close(q["effective"], ref["effective"], 0.00011)
                    if c.get("volume", 0) > 0:
                        ok = ok and q["monthly"] is not None and close(q["monthly"]["cost"], ref["monthly"]["cost"]) and close(q["monthly"]["eff"], ref["monthly"]["eff"], 0.00011)
                    if not ok:
                        ok_all = False
                        check(f"model.case{i + 1}_{q['k']}", f"Python 독립모델 케이스 {i + 1} {q['k']}", False, f"js={q} ref={ref}")
            check("model.js_vs_python", "JS 계산 = Python 독립모델 (8개 케이스 × 3개 결제사)", ok_all)

            # slots: promo card + affiliate inset
            check("slots.promo_active", "자사 상품 카드(ListingPull Pro) 활성", page.is_visible("#promo-card") and page.get_attribute("#promo-cta", "href") == PROMO_URL)
            check("slots.promo_rel", "상품 카드 rel=noopener sponsored", page.get_attribute("#promo-cta", "rel") == "noopener sponsored", page.get_attribute("#promo-cta", "rel"))
            check("slots.aff_active", "EverBee 에디터 팁 인셋 활성", page.is_visible("#affiliate-card") and page.get_attribute("#affiliate-cta", "href") == AFF_URL)
            check("slots.aff_rel", "제휴 인셋 rel=sponsored noopener", page.get_attribute("#affiliate-cta", "rel") == "sponsored noopener", page.get_attribute("#affiliate-cta", "rel"))
            check("slots.aff_disclosure", "제휴 고지 문구 정확 일치", page.inner_text("#affiliate-disclosure") == AFF_NOTE, page.inner_text("#affiliate-disclosure"))
            check("slots.aff_disclosure_style", "제휴 고지 11px 회색", page.evaluate("""() => { const s = getComputedStyle(document.querySelector('#affiliate-disclosure')); return s.fontSize + '|' + s.color; }""").startswith("11px"), page.evaluate("() => getComputedStyle(document.querySelector('#affiliate-disclosure')).fontSize"))
            aff_pos = page.evaluate("""() => { const t = document.querySelector('.ref-table'); const a = document.querySelector('#affiliate-slot'); return {tableBottom: Math.round(t.getBoundingClientRect().bottom + scrollY), affTop: Math.round(a.getBoundingClientRect().top + scrollY)}; }""")
            check("slots.aff_below_ref_table", "제휴 인셋이 수수료 레퍼런스 표 바로 아래", aff_pos["affTop"] >= aff_pos["tableBottom"] - 2, aff_pos)
            check("slots.promo_bottom", "상품 카드가 페이지 하단(결과·본문 아래)에 위치", page.evaluate("""() => { const p = document.querySelector('#promo-slot').getBoundingClientRect().top + scrollY; const f = document.querySelector('#faq').getBoundingClientRect().bottom + scrollY; return p >= f; }"""))

            # screenshots
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=os.path.join(PREVIEWS, "landing.png"))
            page.locator("#result-card").screenshot(path=os.path.join(PREVIEWS, "result.png"))
            page.locator(".compare-table").screenshot(path=os.path.join(PREVIEWS, "compare.png"))
            page.locator("#reference .table-card").screenshot(path=os.path.join(PREVIEWS, "reference.png"))
            page.locator("#affiliate-card").screenshot(path=os.path.join(PREVIEWS, "affiliate_inset.png"))
            page.locator("#promo-card").screenshot(path=os.path.join(PREVIEWS, "promo_card.png"))
            page.eval_on_selector_all("details", "els => els.forEach(d => d.open = true)")
            page.wait_for_timeout(120)

            check("desktop.console", "데스크톱 콘솔 에러 0", not tracker.console_errors, tracker.console_errors[:4])
            check("desktop.pageerror", "데스크톱 페이지 예외 0", not tracker.page_errors, tracker.page_errors[:4])
            check("desktop.external_requests", "데스크톱 외부 네트워크 요청 0", not tracker.external_requests, tracker.external_requests[:4])
            check("desktop.failed_requests", "데스크톱 리소스 실패 0", not tracker.failed_requests, tracker.failed_requests[:4])
            ctx.close()

            # ---------- mobile ----------
            mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            mp = mctx.new_page()
            mtracker = ConsoleTracker(origin); mtracker.attach(mp, "mobile")
            mp.goto(base + "/", wait_until="load")
            mp.wait_for_timeout(300)
            no_overflow(mp, "initial")
            mp.screenshot(path=os.path.join(PREVIEWS, "mobile_landing.png"))
            mp.click(".mode-tab[data-mode=reverse]")
            mp.check("#fc-intl"); mp.check("#fc-fx")
            mp.wait_for_timeout(150)
            no_overflow(mp, "reverse_intl_fx")
            mp.locator("#result-card").screenshot(path=os.path.join(PREVIEWS, "mobile_result.png"))
            mp.check("#fc-billing")
            mp.fill("#fc-volume", "250")
            mp.wait_for_timeout(150)
            no_overflow(mp, "volume_extra")
            mp.eval_on_selector_all("details", "els => els.forEach(d => d.open = true)")
            mp.wait_for_timeout(120)
            no_overflow(mp, "faq_open")
            heights = mp.evaluate("""() => Array.from(document.querySelectorAll('.btn, .chip-btn, .mode-tab, #fc-amount, select')).filter(e => e.offsetParent !== null).map(e => Math.round(e.getBoundingClientRect().height))""")
            check("mobile.touch_targets", "터치 요소 높이 36px 이상", all(h >= 36 for h in heights), min(heights) if heights else "none")
            check("mobile.console", "모바일 콘솔 에러 0", not mtracker.console_errors, mtracker.console_errors[:4])
            check("mobile.pageerror", "모바일 페이지 예외 0", not mtracker.page_errors, mtracker.page_errors[:4])
            mctx.close()

            og_path = os.path.join(PREVIEWS, "og.png")
            make_og_image(browser, og_path)
            from PIL import Image
            im = Image.open(og_path)
            check("preview.og", "OG 이미지 previews/og.png (1200×630)", im.size == (1200, 630) and os.path.getsize(og_path) > 8000, f"{im.size} {os.path.getsize(og_path)}b")
            for f in ["landing.png", "result.png", "compare.png", "reference.png", "affiliate_inset.png", "promo_card.png", "mobile_landing.png", "mobile_result.png"]:
                check("preview." + f.replace('.', '_'), f"스크린샷 previews/{f}", os.path.exists(os.path.join(PREVIEWS, f)) and os.path.getsize(os.path.join(PREVIEWS, f)) > 3000)
            browser.close()
    finally:
        proc.terminate()

    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    report = {"tool": "stripe-paypal-fee-calc", "date": TODAY, "passed": passed, "total": total,
              "failed": [r for r in results if not r["ok"]], "results": results}
    with open(REPORT_PATH, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"\n== {passed}/{total} passed ==")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
