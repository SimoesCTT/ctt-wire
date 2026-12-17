import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from ctt_wire_bot import parse_feed, dedupe, facebook_queue

xml = Path(__file__).parent.parent.joinpath("fixtures/sample.xml").read_bytes()
items = dedupe(parse_feed(xml, "Sample", "world"))
assert len(items) == 3, items                      # duplicate removed
channels = {i["channel"] for i in items}
assert channels == {"football", "war", "cricket"}, channels
assert all(i["needs_rewrite"] and i["source_url"] for i in items)
assert items[0]["image_credit"] == "Sample"
q = facebook_queue(items)
assert len(q) == 3 and all(x["status"] == "draft" for x in q)
print("OK 3 items, channels", sorted(channels), "queue", len(q))
