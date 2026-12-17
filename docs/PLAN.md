# CTT Wire — plan (app + specialised bots + ads + schedule)
Built as prototype 2026-12-16 night on Americo's direction:
"a few bots for news, different topics — football, cricket, politics,
war — specialise it; they have ads, we make revenue; banner only;
not Google; get it all done plus our schedule, stick to our schedule."

## Channels / specialised bots
One bot engine, eight channels. Four hero bots Americo named, each with
its own Facebook Page identity (separate from AERA OS / Simoes CTT
Systems / Samaramas, same separation rule as Samaramas):
- **CTT Wire Football** — results, transfers, big matches
- **CTT Wire Cricket** — Tests, ODIs, T20, IPL/BBL seasons
- **CTT Wire Politics** — Singapore + world politics, elections
- **CTT Wire War** — conflicts/defence, sober tone, no gore, no rumour
Plus in-app channels: Singapore, World, Tech, Business.
App = one free app with channel chips (not four apps to maintain).
Facebook = the megaphone; each Page posts only its topic, max ~2/day
at launch spaced hours apart (flooding kills new Pages), summary +
image + source link, house-ad pinned post + Shop/CTA to our store.

## Editorial guardrails (non-negotiable, protects the asset)
Our headline + our 2–3 sentence summary from facts; source credited;
link always; feed thumbnail only with credit; public RSS only; no
paywall/login scraping; war/politics: no unverified claims, attribute
("X says…"), correct errors visibly. First week: Americo/Finch review
before posting; then loosen per channel.

## Ads ladder (banner only, never full-screen, no Google)
1. **Launch (now): house ads + direct sponsorship.** Existing live
   `ads.json` banner system; unsold = our bundles/PocketLedger/audit/
   custom builds. Sold: S$50/mo single, S$120/mo all placements,
   Stripe SG, live in 1 business day. Zero SDK, zero tracking,
   F-Droid-compliant, Huawei-safe.
2. **Traction (~1k daily users / Pages growing):** add ONE reputable
   non-Google banner network only if its policy allows news/politics
   content, Singapore payout works, and banner-only is enforceable.
   Research: `~/workspace/proactivity/newsfeed-app/AD-NETWORKS.md`.
   Reject any network requiring interstitials/popunders or sketchy
   creatives — one bad ad kills trust and store listings.
3. **Scale (~10k DAU):** direct sponsors first (Singapore SMBs, sports
   shops for Football/Cricket, IT firms for Tech), network as filler.
   Rate card rises with verified reach; never promise CPM we can't show.

## Schedule fit (existing schedule untouched)
Daily job `ctt-wire-daily` added in the early-morning gap
(~07:44 SGT, before 08:02 financials): fetch feeds → rewrite drafts →
wire.json + Facebook queue → report. Rest of day unchanged:
08:02 financials, 09:54 AERA, 11:07 followers/books, 12:30 PocketLedger
promo, 15:38 portfolio, 17:42 Samaramas, 18:59 stores, 21:05 Liburu.
Malay D2D runonce 2026-12-17 00:10 (+~14:10 retry) untouched.

## Build / store route
1. Finish app: wire.json hosting (GitHub Pages, $0), offline cache,
   pull-to-refresh, image loading with credit, settings/notifications.
2. GitHub repo SimoesCTT/ctt-wire, CI + signed release, full-source zip.
3. Free app stores: own store + Payhip free listing, Huawei on approval,
   itch when 20-project limit lifts, F-Droid later (house ads compliant).
   RuStore free listing possible. No paid store fees.
4. Facebook Pages created via browser pass (parent agent), styled like
   Simoes CTT Systems, pinned house-ad post, CTA to store.

## Risks, plainly
- News is crowded; growth = Facebook sharing + specialised topics,
  not store discovery. Football/Cricket travel furthest.
- Summary quality is the product; bot-voice = dead.
- Politics/war Pages attract arguments and reporting; moderation time
  is real. Sober, sourced, no bait headlines.
- Revenue at launch ≈ our own product funnel. Anyone promising news
  CPM riches at zero traffic is lying.

## Needs Americo's go
1. Create the 4 CTT Wire Facebook Pages (Football/Cricket/Politics/War)?
2. Approve first draft edition before anything posts (recommended)?
3. App name locked as CTT Wire?

## Research findings 2026-12-16 (verified, see proactivity/newsfeed-app/)
- Live bot run: 200 items before cap (football 6, cricket 89, politics 10,
  war 21, singapore 15, world 14, tech 28, business 17); per-channel cap
  30 added. Football is thin because BBC/ESPN feeds are terms-restricted
  and disabled in feeds.json pending review — football source is the
  first gap to close (permission or a permissive feed).
- Ad networks: launch house/direct only. No network pays via Stripe
  (PayPal/wire only). Banner eCPM SG ~US$0.14-0.35 modelled; 1k DAU
  ~US$15-60/mo, 10k DAU ~US$150-600/mo. Facebook Pages cannot carry
  third-party banners — funnel only. At 10k DAU add ONE SDK backfill:
  InMobi first (APAC, documented SG handling), Start.io second.
  Adsterra/Monetag = popunder/full-screen money formats, banned by our
  rule. Media.net/Taboola/MGID gated or web-only. Any SDK ends
  no-tracking + likely F-Droid eligibility — remote kill-switch required.
- RSS terms: public feed != republication licence. Guardian/BBC/ESPN/
  Politico restrictive for commercial use; disabled by default in
  feeds.json. Enabled launch set: CNA Asia/Business, Mothership,
  Al Jazeera, ESPNcricinfo, Breaking Defense, TechCrunch.
- Singapore: IMDA news licence triggers at 50k SG unique IPs/month
  (success problem, then UEN + S$50k bond); SG political content may
  need IMDA registration — check before SG Politics bot launches.
  POFMA/defamation: add no facts, attribute, correct fast.
- Facebook: cap whole operation ~6-8 posts/day across all bots at
  launch, spaced >=2h, ramp 3-4/day human-reviewed week 1, disclose
  automated curation, no identical cross-posts, no engagement bait.
