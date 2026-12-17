#!/usr/bin/env python3
"""CTT Wire bot — stdlib only.

Fetches public RSS/Atom feeds, dedupes, classifies into specialised
channels (football, cricket, politics, war, singapore, world, tech,
business), and writes:
  - wire.json          feed the Android app reads (static hosting, $0)
  - facebook-queue.json draft posts for the specialised Facebook bots

Editorial rule (locked): our own headline + our own 2-3 sentence summary
from the facts, source credited, link to original on every item.
This script NEVER copies article body text. It emits `summary_draft`
from the feed's own short description truncated, flagged
`needs_rewrite: true`; the scheduled agent rewrites it in our voice
before publishing. No item with needs_rewrite=true may be posted.
Images: only the thumbnail the feed itself supplies, with credit.
Ads: banner house ads only (ads.json), never full-screen.
"""
import hashlib, html, json, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

CHANNELS = ["football", "cricket", "politics", "war",
            "singapore", "world", "tech", "business"]

KEYWORDS = {
    "football": ["football", "premier league", "champions league", "fifa",
                 "world cup", "goal", "striker", "transfer"],
    "cricket": ["cricket", "wicket", "innings", "test match", "odi", "t20",
                "batsman", "bowler"],
    "politics": ["election", "parliament", "minister", "president", "vote",
                 "senate", "congress", "prime minister"],
    "war": ["war", "missile", "troops", "airstrike", "invasion", "ceasefire",
            "military", "drone strike", "artillery"],
    "singapore": ["singapore", "hdb", "mrt", "pap", "gst"],
    "tech": ["software", "chip", "ai ", "android", "linux", "rust"],
    "business": ["market", "stocks", "inflation", "bank", "trade", "economy"],
}

def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()

def classify(title, desc, default):
    hay = (title + " " + desc).lower()
    best, score = default, 0
    for ch, words in KEYWORDS.items():
        s = sum(1 for w in words if w in hay)
        if s > score:
            best, score = ch, s
    return best

def parse_feed(xml_bytes, source, default_channel):
    items = []
    root = ET.fromstring(xml_bytes)
    # RSS 2.0
    for it in root.iter("item"):
        def g(tag):
            el = it.find(tag)
            return clean(el.text) if el is not None and el.text else ""
        title, link, desc = g("title"), g("link"), g("description")
        thumb = ""
        for el in it.iter():
            if el.tag.endswith("thumbnail") or el.tag.endswith("content"):
                thumb = el.attrib.get("url", thumb)
        if title and link:
            items.append(make_item(title, link, desc, source,
                                   default_channel, thumb, g("pubDate")))
    # Atom
    ns = {"a": "http://www.w3.org/2005/Atom"}
    for it in root.findall("a:entry", ns):
        def ga(tag):
            el = it.find(f"a:{tag}", ns)
            return clean(el.text) if el is not None and el.text else ""
        link_el = it.find("a:link", ns)
        link = link_el.attrib.get("href", "") if link_el is not None else ""
        if ga("title") and link:
            items.append(make_item(ga("title"), link, ga("summary"), source,
                                   default_channel, "", ga("updated")))
    return items

def make_item(title, link, desc, source, default_channel, thumb, published):
    channel = classify(title, desc, default_channel)
    summary = desc[:280].rsplit(" ", 1)[0] if len(desc) > 280 else desc
    return {
        "id": hashlib.sha256(link.encode()).hexdigest()[:16],
        "channel": channel,
        "headline_draft": title,
        "summary_draft": summary,
        "needs_rewrite": True,   # agent rewrites in our voice before publish
        "source": source,
        "source_url": link,
        "image_url": thumb or None,
        "image_credit": source if thumb else None,
        "published": published,
    }

def dedupe(items):
    seen, out = set(), []
    for it in items:
        key = it["source_url"].split("?")[0].rstrip("/")
        title_key = re.sub(r"[^a-z0-9]", "", it["headline_draft"].lower())[:60]
        if key in seen or title_key in seen:
            continue
        seen.add(key); seen.add(title_key); out.append(it)
    return out

def facebook_queue(items, per_channel=2):
    """Draft posts, spaced by the scheduler. Never auto-post raw drafts."""
    queue, counts = [], {}
    for it in items:
        if counts.get(it["channel"], 0) >= per_channel:
            continue
        counts[it["channel"]] = counts.get(it["channel"], 0) + 1
        queue.append({
            "channel": it["channel"],
            "page": f"CTT Wire {it['channel'].title()}",
            "text_draft": (f"{it['headline_draft']}\n\n{it['summary_draft']}\n\n"
                           f"Source: {it['source']} — {it['source_url']}"),
            "image_url": it["image_url"],
            "needs_rewrite": True,
            "status": "draft",
        })
    return queue

def main(feeds_path, out_dir):
    feeds = json.loads(Path(feeds_path).read_text())
    all_items = []
    for feed in feeds:
        if not feed.get("url") or feed.get("enabled") is False:
            continue
        try:
            req = urllib.request.Request(feed["url"],
                                         headers={"User-Agent": "CTTWire/0.1"})
            data = urllib.request.urlopen(req, timeout=20).read()
            all_items += parse_feed(data, feed["source"], feed["channel"])
        except Exception as e:  # one dead feed must not kill the edition
            print(f"WARN {feed['source']}: {e}", file=sys.stderr)
    items = dedupe(all_items)
    capped, counts = [], {}
    for it in items:  # one prolific feed must not flood an edition
        if counts.get(it["channel"], 0) >= 30:
            continue
        counts[it["channel"]] = counts.get(it["channel"], 0) + 1
        capped.append(it)
    items = capped
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    wire = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "publisher": "CTT Wire (SimoesCTT)",
        "ads": {"type": "banner_house_only", "never_full_screen": True,
                "feed": "https://simoesctt.github.io/packages/ads.json",
                "in_feed_every": 8},
        "channels": CHANNELS,
        "items": items,
    }
    (out / "wire.json").write_text(json.dumps(wire, indent=2))
    (out / "facebook-queue.json").write_text(
        json.dumps(facebook_queue(items), indent=2))
    print(f"{len(items)} items, channels: "
          f"{ {c: sum(1 for i in items if i['channel']==c) for c in CHANNELS} }")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "feeds.json",
         sys.argv[2] if len(sys.argv) > 2 else "out")
