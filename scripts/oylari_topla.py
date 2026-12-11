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


RID_RX = re.compile(r"^[a-z0-9]{6,20}$")


def add_request(msg, ev):
    """Queues a 'new ideas' request from the page for fikir_uret.py (docs/data/istekler.json)."""
    rid = str(msg.get("rid", ""))
    link = str(msg.get("link") or "").strip()[:500]
    if not RID_RX.match(rid) or (link and not re.match(r"^https?://\S+$", link)):
        return
    path = DATA / "istekler.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"bekleyen": [], "biten": []}
    if any(r["rid"] == rid for r in state["bekleyen"] + state["biten"]):
        return
    try:
        n = max(1, min(5, int(msg.get("n") or 3)))
    except (TypeError, ValueError):
        n = 3
    state["bekleyen"].append({
        "rid": rid, "metin": str(msg.get("metin") or "").strip()[:1000], "link": link or None, "n": n,
        "tur": "urun" if msg.get("tur") == "urun" else "kisa",
        "gundem_no": msg["gundem_no"] if isinstance(msg.get("gundem_no"), int) and 1 <= msg["gundem_no"] <= 20 else None,
        "t": datetime.fromtimestamp(ev.get("time", 0), timezone.utc).isoformat(timespec="seconds"),
    })
    path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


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
        if act == "istek":
            add_request(msg, ev)
            continue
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
