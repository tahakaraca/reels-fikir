"""Collects votes that the page posted to the ntfy vote topic and stores them in docs/data/oylar.json.

ntfy keeps messages ~12 hours, so this runs every 20 minutes (with the daily workflow).
Message body sent by the page: {"id": "2026-12-12-3", "a": "like|dislike|clear|shot|unshot"}
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
ID_RX = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{1,2}$")
ACTIONS = {"like", "dislike", "clear", "shot", "unshot"}


def main():
    site = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
    topic = site["oy_konusu"]
    path = DATA / "oylar.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"oylar": {}, "islenen": []}
    seen = set(state.get("islenen", []))
    with urllib.request.urlopen(f"https://ntfy.sh/{topic}/json?poll=1&since=all", timeout=60) as r:
        lines = r.read().decode("utf-8").splitlines()
    events = []
    for line in lines:
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("event") == "message" and ev.get("id") not in seen:
            events.append(ev)
    changed = False
    for ev in sorted(events, key=lambda e: e.get("time", 0)):
        state.setdefault("islenen", []).append(ev["id"])
        changed = True
        try:
            msg = json.loads(ev.get("message", ""))
        except json.JSONDecodeError:
            continue
        iid, act = str(msg.get("id", "")), msg.get("a")
        if not ID_RX.match(iid) or act not in ACTIONS:
            continue
        t = datetime.fromtimestamp(ev.get("time", 0), timezone.utc).isoformat(timespec="seconds")
        v = state["oylar"].setdefault(iid, {})
        if act in ("like", "dislike"):
            v["oy"] = act
        elif act == "clear":
            v["oy"] = None
        elif act == "shot":
            v["cekildi"] = True
            v["cekildi_t"] = msg.get("t") or t
        elif act == "unshot":
            v["cekildi"] = False
        v["t"] = t
    state["islenen"] = state.get("islenen", [])[-2000:]
    if changed:
        path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"votes: {len(events)} new events", file=sys.stderr)


if __name__ == "__main__":
    main()
