# CTT Wire — free newsfeed app + specialised bots

Americo's idea, 2026-12-16: free newsfeed app, bot rewords feed articles
and rebrands them, banner ads only (never full-screen), not Google,
images included, plus Facebook bots specialised by topic:
**Football, Cricket, Politics, War** (+ Singapore, World, Tech, Business).

## The version that survives
Republishing reworded full articles gets pages/apps killed and earns $0.
CTT Wire does what every legit aggregator does, in our brand and voice:
our own headline + our own 2–3 sentence summary from the facts,
source credited, link to the original on every item, feed-supplied
thumbnail only with credit. Facts are free; their wording is not.

## Pieces (this folder)
- `bot/ctt_wire_bot.py` — stdlib-only RSS/Atom bot: fetch public feeds,
  dedupe, classify into channels, emit `wire.json` (app feed) +
  `facebook-queue.json` (draft posts per specialised Page).
  Drafts are flagged `needs_rewrite` — the scheduled agent rewrites in
  our voice before anything publishes. Test: `python3 bot/test_bot.py` ✔
- `android/` — Kotlin/Compose app skeleton (same pattern/versions as
  PocketLedger): channel chips, story cards, source link, dismissible
  bottom banner + in-feed house card every 4 stories from the live
  `ads.json`. No ads SDK, no tracking, no Google. Not yet built/signed.
- `docs/PLAN.md` — channels, Facebook bots, ads ladder, schedule fit,
  store route, risks.

## Money
Banner house ads from day one sell our own stuff (Android Bundle $29.99,
Everything $69.99, PocketLedger $4.99, Linux Audit S$499, custom builds).
Sold slots reuse the F-Droid sponsorship rate card (S$50/mo single,
S$120/mo all, Stripe SG). Third-party networks only when traffic
justifies them — see `docs/PLAN.md` ads ladder. Honest expectation:
funnel first, salary later; the Facebook Pages are the growth asset.

## Status
AUTO-POSTER BOT live 2026-12-17 (Americo: a bot posts the feeds, not
manual posting). `bot/auto_poster.py` + cron `ctt-wire-daily` HOURLY
(1 fresh post/Page/hour, staggered :05/:20/:35/:50 SGT, ad footer on
every post): fetch -> rewrite -> schedule-post inside
Facebook at channel slots, house-ad footer rotating, state dedupe.
See `bot/AUTO-POSTER.md`. Football Page live; Cricket/Politics/War
auto-start when their Pages exist.

## Branding
`branding/` — logo lockups, app icon (wired into Android res + manifest),
Page profiles/covers, feature/store covers, channel banners, house/sponsor
ad banners, post templates, sample article cards. Guide: `branding/BRAND.md`,
samples: `branding/SAMPLE-ARTICLES.md`, regenerate: `python3 branding/make_branding.py`.
