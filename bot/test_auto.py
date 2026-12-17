import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import auto_poster as ap

cfg = ap.config()
# classifier: specialised feed trusted, no substring accidents
assert ap.classify({"headline_draft": "Strikers win", "summary_draft": ""},
                   "cricket") == "cricket"
assert ap.classify({"headline_draft": "Oil tanker sunk", "summary_draft": "crew missing"},
                   "world") == "world"
assert ap.classify({"headline_draft": "FIFA World Cup final", "summary_draft": ""},
                   "world") == "football"
# gates
base = {"channel": "football", "page": "CTT Wire Football",
        "slot_sgt": "2026-12-17 17:30", "source_url": "https://x.example/a"}
assert ap.validate({**base, "needs_rewrite": True, "text": "hi https://x.example/a"}, cfg)
assert ap.validate({**base, "needs_rewrite": False, "text": "no link"}, cfg)
assert ap.validate({**base, "needs_rewrite": False,
                    "text": "Own words. Source: X — https://x.example/a"}, cfg) is None
# ad footer rotation + sponsor slot
ads = [{"id": "a", "type": "house", "headline": "Bundle $29.99", "body": "b", "url": "https://s.example"},
       {"id": "s", "type": "sponsor-slot", "headline": "Your ad here", "body": "b", "url": "https://s.example/ads"}]
assert "Bundle" in ap.ad_footer(ads, 0, cfg)
assert "Ad: Your ad here" in ap.ad_footer(ads, 3, cfg)
print("OK auto_poster classifier, gates, ad rotation")

# hourly: caps + next staggered slot + spacing
assert all(c["max_posts_per_day"] == 24 and c["max_posts_per_run"] == 1
           and len(c["slots_sgt"]) == 24 for c in cfg["channels"].values())
assert cfg["limits"]["max_posts_all_pages_per_day"] == 96
assert cfg["ads"]["in_feed_every"] == 4 and cfg["ads"]["post_footer_every"] == 1
from datetime import datetime
now = datetime(2026, 12, 17, 10, 30, tzinfo=ap.SGT)
assert ap.next_slot_sgt(cfg["channels"]["football"], now, []).strftime("%H:%M") == "11:05"
assert ap.next_slot_sgt(cfg["channels"]["cricket"], now, []).strftime("%H:%M") == "11:20"
taken = [datetime(2026, 12, 17, 11, 5, tzinfo=ap.SGT)]
assert ap.next_slot_sgt(cfg["channels"]["football"], now, taken).strftime("%H:%M") == "12:05"
print("OK hourly caps, staggered slots, spacing, ad density")

# paid sponsor: channel-targeted, takes sponsor slot, labelled Sponsored
paid = ads + [{"id": "p", "type": "sponsored", "channels": ["cricket"],
               "headline": "Cricket Gear Co", "body": "Bats", "url": "https://gear.example"}]
assert "Sponsored: Cricket Gear Co" in ap.ad_footer(paid, 3, cfg, "cricket")
assert "Ad: Your ad here" in ap.ad_footer(paid, 3, cfg, "football")
print("OK paid sponsor targeting")
