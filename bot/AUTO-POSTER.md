# CTT Wire auto-poster bot — how it posts by itself

Americo, 2026-12-17 (said three times): **a bot posts the news feeds** —
not Finch posting manually, not drafts waiting for approval.
First edition approved 2026-12-17. This is that bot.

## The loop (no human in it)
Cron runs the bot **every hour**, Asia/Singapore (Americo 2026-12-17:
"Bot needs to post more... every hour... the point of it is to make
money from ads, so why limit it"):
- `ctt-wire-daily` — hourly interval run (the old twice-daily
  morning/afternoon jobs were consolidated into this one)
- **1 fresh post per Page per hour**, staggered so Pages never burst
  together: Football :05, Cricket :20, Politics :35, War :50.
  Up to 24/Page/day, 96/day across all Pages — but only when a fresh,
  rewritten, source-linked story actually exists. No reposts, no
  invented filler to hit a quota.

Each run:
1. `python3 bot/auto_poster.py plan`
   Fetches the enabled RSS feeds (`bot/feeds.json`), dedupes against
   `state/posted.json` (nothing is ever posted twice), classifies into
   Football / Cricket / Politics / War (+ Singapore/World/Tech/Business
   for the app), writes:
   - `out/wire.json` — app feed, banner house ad embedded every 4 stories
   - `out/queue.json` — max 1 post per specialised Page this hour,
     at its next staggered slot (Football :05, Cricket :20,
     Politics :35, War :50 SGT)
2. The bot rewrites each queued item in our own words (own headline,
   own 2–3 sentence summary from the facts, source credited + linked),
   sets `needs_rewrite=false`. Anything not rewritten cannot publish —
   enforced in code, not by promise.
3. `python3 bot/auto_poster.py publish`
   - Discovers Pages by name via facebook-cli every run, so Cricket /
     Politics / War start posting automatically the day their Pages
     exist (Football already live; the other three were Facebook
     rate-limited 2026-12-16, creation retry scheduled 2026-12-17 11:07).
     Missing Page = item stays queued, never an error, never posted to
     the wrong Page.
   - Appends a rotating, labelled house-ad footer (Android Bundle,
     Everything Bundle, Linux Audit, and every 4th post the
     "Your ad here — S$50/mo" sponsor slot) from the live
     https://simoesctt.github.io/packages/ads.json
   - **Schedules the post inside Facebook** at its slot time
     (`--scheduled-publish-time`). Facebook publishes it on its own —
     nobody needs to be awake or tap anything at post time.
   - Records success in `state/posted.json` only on
     `state: scheduled|published`; failures stay queued for the next run.

## Ads / money, plainly
- Facebook Pages cannot carry third-party banner ads. Page posts carry
  our house-ad footer + sponsor slot; that is the funnel.
- The app feed (`wire.json`) carries banner house ads every 4 stories,
  dismissible, never full-screen, no Google, no SDK, no tracking.
- Sold sponsor slots (ALL CTT Pages product, set up 2026-12-17):
  S$120/mo all Pages + app banner, S$300/3mo, S$50/mo single channel,
  paid via Singapore Stripe link/invoice per sponsor. Paid creative
  = ads.json type "sponsored" with channels ["all"]/channel + starts/ends;
  bot labels it "Sponsored:", expiry automatic. Sales pack:
  ~/workspace/ctt-wire/ads/ (SPONSOR-SALES-CTT-WIRE.md, index.html,
  PITCH.md, sponsor-tracker.csv).
- Paid network (InMobi first, banner-only) only when traffic justifies
  it — see `docs/PLAN.md`. No network pays via Stripe.

## Guardrails enforced in code (`bot/auto_poster.py`, `bot/config.json`)
needs_rewrite gate · source link must be in the text · ≤1024 chars ·
≤1 post/Page/hour · ≤24/Page/day · ≤96/day all Pages · ≥55min spacing/Page · URL never reposted ·
specialised feeds trusted for their channel, general feeds enter a hero
channel only on strong keyword hits (classifier misfiles fixed
2026-12-17: "Strikers" no longer files as football).

## Files
- `bot/auto_poster.py` — the bot (plan / publish / pages, `--dry-run`)
- `bot/config.json` — channels, Pages, slots, caps, ad policy
- `bot/feeds.json` — enabled/disabled sources (terms-restricted feeds off)
- `state/posted.json` — persistent dedupe + post log + ad rotation counter
- `out/queue.json`, `out/wire.json` — current edition
- Tests: `python3 bot/test_bot.py && python3 bot/test_auto.py`

## Known gaps
- Football has no enabled specialised feed (BBC/ESPN/Guardian terms
  restrict commercial use) — it fills only from general-feed hits, so
  some hours it posts nothing. Closing this needs a permissive football feed
  or permission.
- Each scheduled-post creation still passes Facebook's connector
  approval policy; if a card appears it is one tap per post at bot-run
  time (hourly bot run), never at publish time. Hourly posting
  means that card, if Facebook shows it, can appear hourly — that is
  Facebook's connector policy, not a bot limit.
