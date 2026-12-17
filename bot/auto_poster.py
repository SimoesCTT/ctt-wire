#!/usr/bin/env python3
"""CTT Wire AUTO-POSTER bot — the bot posts, not a human.

Pipeline (fully automated, runs from cron):
  1. plan     fetch RSS feeds -> dedupe vs persistent state -> classify
              -> out/queue.json (drafts flagged needs_rewrite) + out/wire.json
              (app feed with banner house ads embedded every 4 stories)
  2. rewrite  the scheduled agent (the bot's brain) rewrites each queued
              item in our own words, sets needs_rewrite=false, adds `text`.
              No item with needs_rewrite=true can ever be published.
  3. publish  discovers each Page by name via facebook-cli (so Cricket/
              Politics/War start posting automatically the day their Pages
              exist), appends a rotating house-ad footer, and SCHEDULES the
              post inside Facebook at the channel's slot time. Facebook then
              publishes it on its own — no human, no agent awake needed.
              Records every post in state/posted.json; never reposts.

Ads: Facebook Pages cannot carry third-party banners, so Page posts carry
a clearly-labelled rotating house-ad footer (our bundles/audit/sponsor
slot, from the live ads.json). The app feed carries banner house ads
every 4 stories. Never full-screen, no Google, no SDK, no tracking.
Paid network (InMobi first) only at traffic, per docs/PLAN.md.

Safety gates in publish: needs_rewrite=false, source link present in
text, <=1024 chars, HOURLY: per-page <=1/run and <=24/day, >=55min spacing,
<=96/day all pages (Americo 2026-12-17: every hour, ad revenue is the point),
URL never posted before, Page must exist (else item stays queued).
"""
import argparse, hashlib, json, re, subprocess, sys, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
from ctt_wire_bot import parse_feed, dedupe, CHANNELS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BOT = ROOT / "bot"
STATE = ROOT / "state"
OUT = ROOT / "out"
SGT = ZoneInfo("Asia/Singapore")
FB = "/opt/hatch/bin/facebook-cli"

# Strong signals only; a specialised feed's own channel wins ties.
STRONG = {
    "football": ["premier league", "champions league", "world cup", "fifa",
                 "transfer window", "striker", "la liga", "serie a",
                 "intercontinental cup", "penalty shootout", "footballer",
                 "football club", "goalkeeper", "uefa", "bundesliga",
                 "ligue 1", "europa league", "fa cup", "red card",
                 "hat-trick", "clean sheet", "football"],
    "cricket": ["wicket", "innings", "test match", "odi", "t20", "ipl",
                "batsman", "bowler", "ashes"],
    "politics": ["election", "parliament", "prime minister", "impeachment",
                 "senate", "congress vote", "referendum", "cabinet",
                 "opposition leader", "coalition government"],
    "war": ["airstrike", "missile strike", "ceasefire", "invasion",
            "artillery", "troops killed", "drone strike", "shelling",
            "fighter jet", "warship", "air force", "naval blockade"],
}

def load_json(p, default):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default

def save_json(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=False))

def config():
    return load_json(BOT / "config.json", {})

HERO = ("football", "cricket", "politics", "war")

def classify(item, default):
    # A specialised feed (ESPNcricinfo, Breaking Defense) is trusted:
    # its items stay in its channel. General feeds only enter a hero
    # channel on a strong word-boundary hit (no substring accidents
    # like "Strikers" -> football or "odi" inside another word).
    if default in HERO:
        return default
    hay = (item["headline_draft"] + " " + item["summary_draft"]).lower()
    best, score = default, 0
    for ch, words in STRONG.items():
        s = sum(1 for w in words
                if re.search(r"\b" + re.escape(w) + r"\b", hay))
        if s > score:
            best, score = ch, s
    return best

def fetch_items():
    feeds = load_json(BOT / "feeds.json", [])
    items, failed = [], []
    for feed in feeds:
        if not feed.get("url") or feed.get("enabled") is False:
            continue
        try:
            req = urllib.request.Request(feed["url"],
                                         headers={"User-Agent": "CTTWire/1.0"})
            data = urllib.request.urlopen(req, timeout=20).read()
            got = parse_feed(data, feed["source"], feed["channel"])
            for it in got:
                it["channel"] = classify(it, feed["channel"])
            items += got
        except Exception as e:
            failed.append(f"{feed['source']}: {e}")
    return dedupe(items), failed

def load_ads(cfg):
    try:
        req = urllib.request.Request(cfg["ads"]["feed_url"],
                                     headers={"User-Agent": "CTTWire/1.0"})
        ads = json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception:
        ads = load_json((BOT / cfg["ads"]["local_fallback"]).resolve(),
                        {"slots": []})
    today = datetime.now(SGT).date().isoformat()
    return [s for s in ads.get("slots", []) if s.get("active")
            and (not s.get("starts") or s["starts"] <= today)
            and (not s.get("ends") or today <= s["ends"])]

def ad_footer(ads, n, cfg, channel=None):
    """Rotating, labelled ad footer for a Page post.

    Every Nth post is the sponsor slot: a PAID sponsor (type
    "sponsored", optionally channel-targeted via "channels":
    ["football"] or ["all"]) if one is live, else the open
    "Your ad here" slot that sells it. Other posts rotate house ads.
    """
    if not ads:
        return ""
    every = cfg["ads"].get("sponsor_slot_every_n_posts", 4)
    if every and n % every == every - 1:
        paid = [a for a in ads if a.get("type") == "sponsored"
                and (not a.get("channels") or "all" in a["channels"]
                     or channel in a["channels"])]
        if paid:
            a = paid[(n // every) % len(paid)]
            return (f"\n\n— Sponsored: {a['headline']}. {a['body']} {a['url']}")
        sponsor = [a for a in ads if a.get("type") == "sponsor-slot"]
        if sponsor:
            a = sponsor[0]
            return (f"\n\n— Ad: {a['headline']}. {a['body']} {a['url']}")
    house = [a for a in ads if a.get("type") == "house"] or ads
    a = house[n % len(house)]
    return f"\n\n— CTT Wire is free. {a['headline']} — {a['url']}"

def posted_state():
    return load_json(STATE / "posted.json",
                     {"posted_urls": {}, "posts": [], "ad_counter": 0})

def next_slot_sgt(ch_cfg, now, taken, spacing_min=55):
    """Next hourly slot >11min ahead, >=spacing from any taken slot."""
    for day_off in (0, 1):
        day = (now + timedelta(days=day_off)).date()
        for slot in ch_cfg["slots_sgt"]:
            dt = datetime.strptime(f"{day} {slot}", "%Y-%m-%d %H:%M").replace(tzinfo=SGT)
            if dt < now + timedelta(minutes=11):
                continue
            if any(abs((dt - t).total_seconds()) < spacing_min * 60 for t in taken):
                continue
            return dt
    return None

def taken_slots(state, channel):
    out = []
    for p in state["posts"]:
        if p.get("channel") != channel or not p.get("scheduled_sgt"):
            continue
        try:
            out.append(datetime.fromisoformat(p["scheduled_sgt"]))
        except Exception:
            pass
    return out

def plan():
    cfg = config()
    items, failed = fetch_items()
    state = posted_state()
    seen = set(state["posted_urls"])
    fresh = [i for i in items
             if i["source_url"].split("?")[0].rstrip("/") not in seen]
    # App feed: cap 30/channel, banner house ad embedded every 4 stories
    ads = load_ads(cfg)
    capped, counts = [], {}
    for it in fresh:
        if counts.get(it["channel"], 0) >= 30:
            continue
        counts[it["channel"]] = counts.get(it["channel"], 0) + 1
        capped.append(it)
    feed_items, n = [], 0
    for it in capped:
        feed_items.append(it)
        n += 1
        if ads and n % cfg["ads"]["in_feed_every"] == 0:
            a = ads[(n // cfg["ads"]["in_feed_every"] - 1) % len(ads)]
            feed_items.append({"id": f"ad-{a['id']}-{n}", "channel": "ad",
                               "type": "banner_house_ad", "headline": a["headline"],
                               "body": a["body"], "url": a["url"],
                               "image_url": a.get("image"), "dismissible": True,
                               "never_full_screen": True})
    wire = {"generated": datetime.now(timezone.utc).isoformat(),
            "publisher": "CTT Wire (SimoesCTT)", "channels": CHANNELS,
            "ads": {"type": "banner_house_only", "never_full_screen": True,
                    "feed": cfg["ads"]["feed_url"],
                    "in_feed_every": cfg["ads"]["in_feed_every"]},
            "items": feed_items}
    save_json(OUT / "wire.json", wire)
    # Facebook queue: specialised channels only, HOURLY 1/Page/run
    today = datetime.now(SGT).date().isoformat()
    done_today = {}
    for p in state["posts"]:
        if p.get("date_sgt") == today:
            done_today[p["channel"]] = done_today.get(p["channel"], 0) + 1
    queue = []
    now = datetime.now(SGT)
    for ch, ch_cfg in cfg["channels"].items():
        # HOURLY: at most 1 fresh post per Page per run, next staggered
        # slot, never within spacing of an already-scheduled post.
        room = min(ch_cfg.get("max_posts_per_run", 1),
                   ch_cfg["max_posts_per_day"] - done_today.get(ch, 0))
        slot_dt = next_slot_sgt(ch_cfg, now, taken_slots(state, ch),
                                cfg["limits"].get("min_spacing_minutes_per_page", 55))
        if room <= 0 or slot_dt is None:
            continue
        for it in [i for i in fresh if i["channel"] == ch][:room]:
            queue.append({
                "channel": ch, "page": ch_cfg["page_name"],
                "slot_sgt": slot_dt.strftime("%Y-%m-%d %H:%M"), "status": "queued",
                "needs_rewrite": True,
                "headline_draft": it["headline_draft"],
                "summary_draft": it["summary_draft"],
                "source": it["source"], "source_url": it["source_url"],
                "image_url": it["image_url"], "image_credit": it["image_credit"],
                "text": None})
    save_json(OUT / "queue.json", queue)
    print(json.dumps({"fresh": len(fresh),
                      "by_channel": {c: counts.get(c, 0) for c in CHANNELS},
                      "queued_for_facebook": len(queue),
                      "queue_channels": [q["channel"] for q in queue],
                      "ads_loaded": len(ads), "failed_feeds": failed}, indent=2))
    return queue

def discover_pages():
    """page_name -> page_id for Pages Americo manages (auto-discovery)."""
    out = subprocess.run([FB, "pages", "list", "--limit", "20"],
                         capture_output=True, text=True, timeout=60)
    data = json.loads(out.stdout)
    return {r["name"]: r["page_id"] for r in data.get("data", []) if r.get("name")}

def slot_unix(slot_sgt):
    dt = datetime.strptime(slot_sgt, "%Y-%m-%d %H:%M").replace(tzinfo=SGT)
    now = datetime.now(SGT)
    if dt < now + timedelta(minutes=11):  # FB needs >=10 min ahead
        dt = now + timedelta(minutes=11)
    return int(dt.timestamp()), dt

def validate(item, cfg):
    if item.get("needs_rewrite"):
        return "needs_rewrite still true"
    text = (item.get("text") or "").strip()
    if not text:
        return "no rewritten text"
    if item["source_url"] not in text:
        return "source link missing from text"
    if len(text) > cfg["limits"]["max_text_chars"]:
        return "text over 1024 chars"
    return None

def publish(dry_run=False):
    cfg = config()
    queue = load_json(OUT / "queue.json", [])
    state = posted_state()
    ads = load_ads(cfg)
    pages = {} if dry_run else discover_pages()
    today = datetime.now(SGT).date().isoformat()
    results = []
    for item in queue:
        if item.get("status") in ("published", "scheduled"):
            continue
        err = validate(item, cfg)
        if err:
            results.append({"channel": item["channel"], "skipped": err})
            continue
        url_key = item["source_url"].split("?")[0].rstrip("/")
        if url_key in state["posted_urls"]:
            item["status"] = "duplicate_skipped"
            continue
        todays = [p for p in state["posts"] if p.get("date_sgt") == today]
        if len(todays) >= cfg["limits"]["max_posts_all_pages_per_day"]:
            results.append({"channel": item["channel"], "skipped": "daily cap"})
            continue
        if sum(1 for p in todays if p["channel"] == item["channel"]) >= \
                cfg["channels"][item["channel"]]["max_posts_per_day"]:
            results.append({"channel": item["channel"], "skipped": "channel cap"})
            continue
        _, when0 = slot_unix(item["slot_sgt"])
        spacing = cfg["limits"].get("min_spacing_minutes_per_page", 55)
        if any(abs((when0 - t).total_seconds()) < spacing * 60
               for t in taken_slots(state, item["channel"])):
            results.append({"channel": item["channel"],
                            "skipped": "hourly spacing: a post is already scheduled this hour"})
            continue
        page_id = pages.get(item["page"])
        if not dry_run and not page_id:
            results.append({"channel": item["channel"],
                            "skipped": f"Page '{item['page']}' does not exist yet — stays queued"})
            continue
        footer = ad_footer(ads, state["ad_counter"], cfg, item["channel"])
        text = item["text"].strip()
        if footer and len(text) + len(footer) <= cfg["limits"]["max_text_chars"]:
            text += footer
        unix, when = slot_unix(item["slot_sgt"])
        if dry_run:
            results.append({"channel": item["channel"], "dry_run": True,
                            "page": item["page"], "would_schedule_sgt": str(when),
                            "text": text})
            state["ad_counter"] += 1
            continue
        cmd = [FB, "pages", "posts", "create", "--page-id", page_id,
               "--text", text, "--privacy", "PUBLIC",
               "--scheduled-publish-time", str(unix)]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        try:
            receipt = json.loads(out.stdout)
        except Exception:
            receipt = {"raw_stdout": out.stdout[:500], "stderr": out.stderr[:500]}
        ok = receipt.get("state") in ("scheduled", "published")
        results.append({"channel": item["channel"], "page": item["page"],
                        "state": receipt.get("state"), "post_url": receipt.get("post_url"),
                        "scheduled_sgt": str(when), "ok": ok,
                        "error": None if ok else receipt})
        if ok:  # only record success; failure stays queued for next run
            item["status"] = receipt["state"]
            item["post_url"] = receipt.get("post_url")
            state["posted_urls"][url_key] = receipt.get("post_url")
            state["posts"].append({"channel": item["channel"], "page": item["page"],
                                    "date_sgt": today, "scheduled_sgt": str(when),
                                    "post_url": receipt.get("post_url"),
                                    "source_url": item["source_url"]})
            state["ad_counter"] += 1
    save_json(OUT / "queue.json", queue)
    if not dry_run:
        save_json(STATE / "posted.json", state)
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return results

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["plan", "publish", "pages"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.mode == "plan":
        plan()
    elif a.mode == "publish":
        publish(dry_run=a.dry_run)
    else:
        print(json.dumps(discover_pages(), indent=2))
