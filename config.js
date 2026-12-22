/* ==========================================================================
   FeeClear — Stripe vs PayPal vs Square Fee & Reverse Payout Calculator
   --------------------------------------------------------------------------
   Edit this file to change the site URL or the recommendation / affiliate cards.
   No build step: GitHub Pages serves these files as-is.

   1) siteUrl        — canonical · og:url · og:image · share links
   2) promoCard      — own product card below the result (English tool: own product only)
   3) affiliateCard  — one-line Editor's tip inset right below the fee reference table (EverBee)
   4) Fee rates, add-ons and FX rules live in app.js POLICY
      (checked against Stripe, PayPal and Square US pricing pages, 2026-12-23)
   ========================================================================== */
window.FEE_CLEAR_CONFIG = {
  siteName: 'FeeClear — Stripe vs PayPal vs Square Fee Calculator',
  publisherName: 'FeeClear',
  siteUrl: 'https://koreansumilim.github.io/stripe-paypal-fee-calc/',
  updated: '2026-12-23',

  /* Recommended-product card (natural, palette-matched tip card below the result).
     English tool — own product card only. */
  promoCard: {
    enabled: true,
    kicker: '💡 Seller side toolkit',
    title: 'Selling on Etsy or Shopify too? Pull listings, tags and reviews before you price',
    description: 'ListingPull Pro — export Etsy & Shopify listings, 13 hidden SEO tags, MP4 videos, HD photos and 1–3★ review pain-points to Excel (.xlsx) in one click. $9.99 once, no monthly subscription.',
    bullets: ['13 hidden SEO tags', 'MP4 videos · HD photos', '1–3★ review pain-points', 'Etsy & Shopify · Excel'],
    ctaLabel: 'See ListingPull Pro ($9.99)',
    url: 'https://standby76.gumroad.com/l/listingpull-pro',
    note: 'One-time payment · Lifetime license · 100% local in your browser',
    rel: 'noopener sponsored'
  },

  /* Editor's tip inset — sits right below the main fee reference table.
     One-line natural tip + small gray affiliate disclosure. */
  affiliateCard: {
    enabled: true,
    tag: "Editor's tip",
    question: 'Want to know which Etsy keywords actually bring buyers?',
    text: 'EverBee shows search volume, competition and estimated revenue for Etsy keywords and tags right inside your browser.',
    ctaLabel: 'Try EverBee free →',
    url: 'https://www.everbee.io/?via=sumi',
    note: 'Affiliate link — we may earn a commission at no extra cost to you.',
    rel: 'sponsored noopener'
  }
};
