"""One-off check: which Gemini models allow Google Search grounding on this (free) key.
Prints only status, error text from Google and a short answer; never the key."""
import json
import os
import urllib.error
import urllib.request

KEY = os.environ["GEMINI_API_KEY"].strip()
MODELS = ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3.1-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]
PROMPT = ("Bu hafta Türkiye'de Instagram Reels ve TikTok'ta viral olan akımlar, trend sesler ve video formatları neler? "
          "5 madde, kısa, her birinde kaynak.")

for model in MODELS:
    body = {"contents": [{"role": "user", "parts": [{"text": PROMPT}]}], "tools": [{"google_search": {}}]}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
    print(f"\n===== {model} =====")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode())
        cand = data["candidates"][0]
        gm = cand.get("groundingMetadata") or {}
        text = "".join(p.get("text", "") for p in cand["content"]["parts"])
        print("OK | search queries:", gm.get("webSearchQueries"), "| sources:", len(gm.get("groundingChunks", [])))
        print(text[:1500])
    except urllib.error.HTTPError as e:
        err = json.loads(e.read().decode() or "{}").get("error", {})
        print(f"HTTP {e.code}: {err.get('status')} - {str(err.get('message'))[:300]}")
    except Exception as e:  # noqa: BLE001
        print("ERROR", type(e).__name__, e)
