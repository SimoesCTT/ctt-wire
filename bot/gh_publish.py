#!/usr/bin/env python3
"""CTT Wire GitHub Actions publisher.

GitHub cannot use Muse's facebook-cli connector or agent rewrite, so
this mode: (1) builds post text from the factual feed headline + our
own framing + source credit/link (no article body, no copied summary),
(2) schedule-posts via the Facebook Graph API using Page access tokens
from the FB_PAGE_TOKENS_JSON Actions secret:
  {"football": {"page_id": "123", "token": "..."}, ...}
Publishing only happens when CTT_GH_PUBLISH=1 (Actions variable) AND
the secret is present; otherwise it is queue-only and exits cleanly.
Tokens are never printed.
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import auto_poster as ap  # noqa: E402

ICON = {"football": "⚽", "cricket": "🏏", "politics": "🏛️", "war": "🪖"}


def make_text(item):
    head = (item.get("headline_draft") or "").strip().rstrip(".")
    return (f"{ICON.get(item['channel'], '📰')} {head}\n\n"
            f"Via {item['source']}. Full story: {item['source_url']}")


def graph_schedule(page_id, token, text, unix):
    data = urllib.parse.urlencode({
        "message": text, "published": "false",
        "scheduled_publish_time": str(unix),
        "access_token": token}).encode()
    req = urllib.request.Request(
        f"https://graph.facebook.com/v21.0/{page_id}/feed", data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def main():
    cfg = ap.config()
    queue = ap.load_json(ap.OUT / "queue.json", [])
    for item in queue:
        if item.get("status") == "queued":
            item["text"] = make_text(item)
            item["needs_rewrite"] = False
    ap.save_json(ap.OUT / "queue.json", queue)
    if os.environ.get("CTT_GH_PUBLISH") != "1":
        print(json.dumps({"mode": "queue-only",
                          "reason": "CTT_GH_PUBLISH != 1 (local cron still poster)",
                          "queued": len(queue)}))
        return
    try:
        creds = json.loads(os.environ.get("FB_PAGE_TOKENS_JSON") or "{}")
    except Exception:
        creds = {}
    if not creds:
        print(json.dumps({"mode": "queue-only",
                          "reason": "FB_PAGE_TOKENS_JSON secret missing",
                          "queued": len(queue)}))
        return
    state, ads = ap.posted_state(), ap.load_ads(cfg)
    today = datetime.now(ap.SGT).date().isoformat()
    results = []
    for item in queue:
        if item.get("status") in ("published", "scheduled"):
            continue
        err = ap.validate(item, cfg)
        cred = creds.get(item["channel"]) or {}
        if err or not cred.get("page_id") or not cred.get("token"):
            results.append({"channel": item["channel"],
                            "skipped": err or "no Page token for channel"})
            continue
        key = item["source_url"].split("?")[0].rstrip("/")
        if key in state["posted_urls"]:
            item["status"] = "duplicate_skipped"
            continue
        footer = ap.ad_footer(ads, state["ad_counter"], cfg, item["channel"])
        text = item["text"].strip()
        if footer and len(text) + len(footer) <= cfg["limits"]["max_text_chars"]:
            text += footer
        unix, when = ap.slot_unix(item["slot_sgt"])
        try:
            receipt = graph_schedule(cred["page_id"], cred["token"], text, unix)
            post_id = receipt.get("id")
        except urllib.error.HTTPError as e:
            # FB error code/message only - never token/URL/body echo
            try:
                err = json.loads(e.read()).get("error", {})
                detail = {k: err.get(k) for k in
                          ("message", "type", "code", "error_subcode")}
            except Exception:
                detail = {}
            results.append({"channel": item["channel"], "ok": False,
                            "error": f"HTTP {e.code}", "fb_error": detail})
            continue
        except Exception as e:  # never log token-bearing URL/body
            results.append({"channel": item["channel"], "ok": False,
                            "error": type(e).__name__})
            continue
        if post_id:
            item["status"] = "scheduled"
            item["post_url"] = f"https://facebook.com/{post_id}"
            state["posted_urls"][key] = item["post_url"]
            state["posts"].append({"channel": item["channel"],
                                   "page": item["page"], "date_sgt": today,
                                   "scheduled_sgt": str(when),
                                   "post_url": item["post_url"],
                                   "source_url": item["source_url"]})
            state["ad_counter"] += 1
            results.append({"channel": item["channel"], "ok": True,
                            "scheduled_sgt": str(when)})
    ap.save_json(ap.OUT / "queue.json", queue)
    ap.save_json(ap.STATE / "posted.json", state)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
