# FeeClear — Stripe vs PayPal vs Square Fee & Reverse Payout Calculator (`stripe-paypal-fee-calc`)

`https://koreansumilim.github.io/stripe-paypal-fee-calc/`

2026년 미국 기준 Stripe · PayPal · Square의 결제 수수료를 비교하고, 국제카드·통화환전·월 플랜 요금까지 반영해 **순수령액(net)** 또는 **목표 순수령액을 위한 청구액(gross, reverse payout)**을 계산하는 영문 무료 웹툴입니다. 2026-12-23 배포.

## 구성

| 파일 | 설명 |
| --- | --- |
| `index.html` | 매거진 마스트헤드 히어로 · 계산기 · 비교표 · 2026 수수료 레퍼런스 표 · EverBee 에디터 팁 인셋 · 가이드 4편 · FAQ 10문항 · 공식 출처 · JSON-LD(FAQPage·WebApplication) |
| `styles.css` | 파스텔 세이지 + 코랄/아이보리, 에디토리얼 매거진 카드 레이아웃, 모바일 390px 대응 |
| `app.js` | 수수료 계산 · reverse payout(gross-up) · 슬롯 렌더 (`window.FeeClearCalc`) |
| `config.js` | `siteUrl`, 자사 상품 카드(`promoCard`: ListingPull Pro $9.99), 제휴 에디터 팁 인셋(`affiliateCard`: EverBee) |
| `robots.txt` / `sitemap.xml` | 검색 크롤링·사이트맵 (lastmod 2026-12-23) |
| `previews/` | OG 이미지(1200×630) 및 스크린샷 |
| `tests/verify.py` | 로컬 Playwright 전수 검증 (`python3 tests/verify.py`) + `tests/report.json` |

**쿠팡 배너 없음** (영문 웹툴 규칙: 자사 상품 카드 + 해외 제휴 인셋만 사용).

## 수수료 기준 (2026-12-23 공식 US 페이지 확인)

| 항목 | Stripe | PayPal | Square |
| --- | --- | --- | --- |
| 온라인 국내 카드 | 2.9% + $0.30 | 3.49% + $0.49 (Checkout) | 3.3% + $0.30 (Free website/invoice) · 2.9% + $0.30 (Online API) |
| 대면 결제 | 2.7% + $0.05 (Terminal) | 2.29% + $0.09 (POS) | 2.6% + $0.15 (Free) / 2.5% + $0.15 (Plus) / 2.4% + $0.15 (Premium) |
| 해외 카드 | +1.5% | +1.50% | +1.5% |
| 통화환전 | +1% | 4.00% spread (goods/services) | 미제공(현지통화 정산) |
| 월 플랜 | $0 | $0 | Free $0 · Plus $49 · Premium $149 / location |
| 분쟁 | $15.00 | PayPal 정책 | Square 정책 |
| 인스턴트 정산 | 1.5% (min $0.50) | 1.5% (min $0.50) | 표준 정산 |

- Stripe Billing add-on 0.7%(선택), Stripe 수동입력 +0.5%.
- Reverse payout 공식: `gross = (net + fixed fee) ÷ (1 − percentage fee)`.
- 결과 예시($100 온라인): Stripe $96.80(fee $3.20) · Square $96.40(fee $3.60) · PayPal $96.02(fee $3.98).
- $100 국제카드 + 통화환전: Stripe fee $5.70(net $94.30) · Square fee $5.10(net $94.90) · PayPal fee $9.48(net $90.52).
- $100 대면: PayPal POS fee $2.38(net $97.62) · Stripe Terminal $2.75 · Square Free $2.75.
- Reverse $100 net: Stripe charge $103.30 · Square $103.72 · PayPal $104.12.

## 수익화 슬롯

- **자사 상품 카드** `promoCard`: `ListingPull Pro` — `https://standby76.gumroad.com/l/listingpull-pro` ($9.99, one-time).
- **제휴 에디터 팁 인셋** `affiliateCard`: 본문 수수료 레퍼런스 표 바로 아래 — EverBee `https://www.everbee.io/?via=sumi`, `rel="sponsored noopener"`, 하단 11px 회색 고지 `"Affiliate link — we may earn a commission at no extra cost to you."`
