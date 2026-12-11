"""Daily idea generator. Runs in GitHub Actions (stdlib only).

- Decides whether today's ideas are due (Turkey time >= bildirim_saati and no file yet).
- Asks Gemini (free tier) for ideas; validates them; fills gaps from the fallback bank.
- Writes docs/data/gun/YYYY-MM-DD.json, updates docs/data/index.json, sends an ntfy push.

Env: GEMINI_API_KEY (optional), NTFY_TOPIC (optional), ZORLA=1 to regenerate today,
     GITHUB_REPOSITORY (to build the page URL), DRY_RUN=1 to skip the push.
"""
import json
import os
import random
import re
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DATA = ROOT / "docs" / "data"
DAY_DIR = DOCS_DATA / "gun"
TR = timezone(timedelta(hours=3))
GUNLER = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]

URUN_ANAHTAR = [
    ("8k", r"8\s*k"), ("5k", r"5\s*k"), ("4k", r"4\s*k"), ("aksiyon", r"aksiyon"),
    ("magsafe", r"magsafe|arka ekran"), ("konsol", r"konsol"), ("mikrofon", r"mikrofon"),
    ("dijital", r"dijital"),
]
REQUIRED = ["baslik", "kalip", "urun", "kim", "ilk_2_saniye", "ekran_yazisi", "cekim",
            "sure", "ses", "aciklama", "zorluk"]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def urun_anahtarlari(text):
    t = (text or "").lower()
    return [k for k, rx in URUN_ANAHTAR if re.search(rx, t)]


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def load_products():
    items = []
    for line in (ROOT / "urunler.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, feats = line.partition("|")
        items.append({"ad": name.strip(), "ozellikler": [f.strip() for f in feats.split(",") if f.strip()]})
    return items


def norm(s):
    return re.sub(r"[^a-zçğıöşü0-9 ]", "", (s or "").replace("İ", "i").replace("I", "ı").lower()).strip()


def similar(a, b, limit=0.82):
    a, b = norm(a), norm(b)
    return bool(a) and bool(b) and (a == b or SequenceMatcher(None, a, b).ratio() >= limit)


# ---------- special days ----------

def nth_weekday(year, month, weekday, n):
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def special_days(year, cfg):
    days = [
        (date(year, 1, 1), "Yılbaşı (yeni yıl)"), (date(year, 2, 14), "Sevgililer Günü (14 Şubat)"),
        (date(year, 3, 8), "Dünya Kadınlar Günü"), (date(year, 4, 23), "23 Nisan Çocuk Bayramı"),
        (nth_weekday(year, 5, 6, 2), "Anneler Günü"), (date(year, 6, 1), "Yaz başlangıcı / tatil sezonu"),
        (nth_weekday(year, 6, 6, 3), "Babalar Günü"), (date(year, 9, 15), "Okulların açılışı (yaklaşık)"),
        (nth_weekday(year, 11, 4, 4), "Black Friday / Efsane Cuma"), (date(year, 11, 24), "Öğretmenler Günü"),
        (date(year, 12, 31), "Yılbaşı gecesi"),
    ]
    for o in cfg.get("ozel_gunler", []):
        try:
            d = date.fromisoformat(o["tarih"])
            if d.year == year:
                days.append((d, o["ad"]))
        except (KeyError, ValueError):
            pass
    return days


def upcoming_special(today, cfg, within=21):
    out = []
    for y in (today.year, today.year + 1):
        for d, name in special_days(y, cfg):
            if 0 <= (d - today).days <= within:
                out.append((d, name))
    return sorted(out)


# ---------- state ----------

def load_history():
    days = []
    for p in sorted(DAY_DIR.glob("*.json")):
        days.append(read_json(p, {}))
    return days


def vote_state():
    return read_json(DOCS_DATA / "oylar.json", {}).get("oylar", {})


# ---------- Gemini ----------

IDEA_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "tur": {"type": "STRING", "enum": ["kisa", "urun"]},
        "baslik": {"type": "STRING"}, "kalip": {"type": "STRING"},
        "referans": {"type": "INTEGER", "nullable": True},
        "urun": {"type": "STRING"}, "kim": {"type": "STRING"},
        "ilk_2_saniye": {"type": "STRING"}, "ekran_yazisi": {"type": "STRING"},
        "cekim": {"type": "ARRAY", "items": {"type": "STRING"}},
        "sure": {"type": "STRING"}, "ses": {"type": "STRING"}, "aciklama": {"type": "STRING"},
        "zorluk": {"type": "INTEGER"},
        "ozellikler": {"type": "ARRAY", "items": {"type": "STRING"}},
        "kapanis": {"type": "STRING"},
    },
    "required": ["tur"] + REQUIRED,
}
RESPONSE_SCHEMA = {"type": "OBJECT", "properties": {"fikirler": {"type": "ARRAY", "items": IDEA_SCHEMA}},
                   "required": ["fikirler"]}


def gemini_call(model, key, prompt, use_schema=True):
    gen = {"responseMimeType": "application/json", "temperature": 1.0}
    if use_schema:
        gen["responseSchema"] = RESPONSE_SCHEMA
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gen}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.loads(r.read().decode("utf-8"))
    parts = data["candidates"][0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(text)


def list_flash_models(key):
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                 headers={"x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    names = [m["name"].split("/", 1)[1] for m in data.get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    flash = [n for n in names if "flash" in n and not any(x in n for x in ("tts", "image", "live", "audio", "embedding"))]
    return sorted(flash, reverse=True)


def validate(idea, tur):
    if not isinstance(idea, dict):
        return None
    idea = dict(idea)
    idea["tur"] = tur
    for k in REQUIRED:
        v = idea.get(k)
        if k == "cekim":
            if not isinstance(v, list) or len([x for x in v if str(x).strip()]) < 2:
                return None
            idea[k] = [str(x).strip() for x in v if str(x).strip()]
        elif k == "zorluk":
            try:
                idea[k] = min(3, max(1, int(v)))
            except (TypeError, ValueError):
                return None
        elif not isinstance(v, str) or not v.strip():
            return None
        else:
            idea[k] = v.strip()
    if tur == "urun":
        feats = idea.get("ozellikler") or []
        if not isinstance(feats, list) or len(feats) < 2 or not str(idea.get("kapanis", "")).strip():
            return None
    else:
        idea.pop("ozellikler", None)
        idea.pop("kapanis", None)
    ref = idea.get("referans")
    idea["referans"] = ref if isinstance(ref, int) and 1 <= ref <= 40 else None
    return idea


def build_prompt(ctx):
    analiz = (ROOT / "ANALIZ.md").read_text(encoding="utf-8")
    analiz = analiz.split("## En çok izlenen 40 Reels")[0].strip()
    lines = [
        "Sen Türkiye'de Instagram Reels için içerik fikri üreten deneyimli bir sosyal medya yaratıcı yönetmenisin.",
        "Taha ve eşi Sude, kamera/teknoloji hediye ürünleri satan bir mağaza için Reels çekiyor.",
        "Fikirler nokta atışı ve ÇEKİME HAZIR olmalı: telefonla, evde/şehirde, 5 dk - yarım günde çekilebilir.",
        "Instagram'dan görüntü, ses ya da metin birebir kopyalanmaz; fikir uyarlanır.",
        "",
        "## Referans sayfa analizi",
        analiz,
        "",
        "## Ürünler (yalnızca bunları kullan; özellik uydurma, verilenleri kullan)",
    ]
    for p in ctx["products"]:
        lines.append(f"- {p['ad']}" + (f": {', '.join(p['ozellikler'])}" if p["ozellikler"] else ""))
    lines += ["", "## Biçim örnekleri (aynı kalite ve ayrıntıda yaz)"]
    lines += [json.dumps(e, ensure_ascii=False) for e in ctx["examples"]]
    lines += ["", f"## Bugün: {ctx['today'].isoformat()} ({GUNLER[ctx['today'].weekday()]})"]
    if ctx["special"]:
        lines.append("Yaklaşan özel günler (en az bir fikir buna uygun olsun): " +
                     "; ".join(f"{d.isoformat()} {n}" for d, n in ctx["special"]))
    if ctx.get("gundem"):
        lines += ["", "## Bu haftanın Türkiye gündemi ve akımları (web aramasından)",
                  "Kısa fikirlerden en az 2 tanesi bunlardan birine dayansın (uygun olanları seç, zorlama):"]
        lines += [f"- {g}" for g in ctx["gundem"]]
    if ctx["liked"]:
        lines += ["", "## Beğenilen/çekilen fikirler (bu tarzdan daha çok üret, ama aynısını tekrarlama)"]
        lines += [f"- {i['baslik']} | {i['kalip']} | {i['urun']}" for i in ctx["liked"][-25:]]
    if ctx["disliked"]:
        lines += ["", "## Elenen fikirler (bunlara benzeyen HİÇBİR fikir üretme)"]
        lines += [f"- {i['baslik']} | {i['kalip']} | {i['urun']} | \"{i['ekran_yazisi']}\"" for i in ctx["disliked"][-40:]]
    if ctx["recent_titles"]:
        lines += ["", "## Son günlerde gönderilen başlıklar (tekrar etme, benzerini de üretme)"]
        lines.append("; ".join(ctx["recent_titles"][-150:]))
    lines += ["", "## İstenen"]
    lines.append(f"{ctx['n_short']} adet tur=\"kisa\" fikir: 6-15 sn (anı videosu 30 sn'ye kadar), POV/duygu/şaka/"
                 "paylaşım tetikleyen, izleyicinin kendini ya da birini etiketleyeceği bir an. "
                 "Her fikir farklı kalıp ve mümkünse farklı ürün olsun. Taha+Sude çift dinamiğini kullan.")
    if ctx["ref_targets"]:
        lines.append("Bu kısa fikirlerden ilk " + str(len(ctx["ref_targets"])) +
                     " tanesi şu en çok izlenen referans Reels'lerin uyarlaması olsun (her birine 'referans' alanına numarasını yaz):")
        lines += [f"  #{r['no']} ({r['izlenme']}): {r['aciklama']}" for r in ctx["ref_targets"]]
        lines.append("Diğer fikirlerde referans null olabilir.")
    if ctx["n_urun"]:
        names = ", ".join(p["ad"] for p in ctx["urun_products"])
        lines.append(f"Ayrıca {ctx['n_urun']} adet tur=\"urun\" ürün özellik videosu fikri, ürün(ler): {names}. "
                     "İlk 3 saniye çok ilgi çekici (ilk_2_saniye alanına yaz), ürünün 3-4 öne çıkan özelliği "
                     "('ozellikler' listesi, sadece verilen özelliklerden; az ise kutudan bakılacak özelliği tarif et), "
                     "'kapanis' cümlesi; konuşmalı, 30-60 sn.")
    lines += ["", "Alanlar: tur, baslik (kısa ad), kalip (14 kalıptan biri ya da Önce/sonra, Yarış, Tahmin oyunu, Ürün sihri), "
              "referans (1-40 ya da null), urun, kim (Taha / Sude / ikisi / sadece eller), ilk_2_saniye (ekranda ne görünüyor), "
              "ekran_yazisi (videonun üstündeki tek satır, küçük harf, emoji olabilir), cekim (2-4 adımlık liste, sırayla), "
              "sure (ör. '8 sn'), ses (trend ses tipi / ASMR / konuşma), aciklama (Instagram açıklaması, paylaşım/etiket çağrısıyla), "
              "zorluk (1: 5 dk, 2: 1 saat, 3: yarım gün). urun türünde ayrıca ozellikler ve kapanis.",
              "Yalnızca JSON döndür: {\"fikirler\": [...]}"]
    return "\n".join(lines)


def gemini_reason(code, msg):
    if "API_KEY_INVALID" in msg or code in (401, 403):
        return "Gemini anahtarı geçersiz (yenisini al, GitHub'a ekle)"
    if code == 429:
        return "Gemini günlük ücretsiz kotası doldu"
    return f"Gemini hata verdi (kod {code})"


def ask_gemini(ctx, key, models, uyarilar):
    prompt = build_prompt(ctx)
    last_reason = None
    tried = []
    candidates = list(models)
    for attempt in range(2):
        for model in candidates:
            if model in tried:
                continue
            tried.append(model)
            for use_schema in (True, False):
                try:
                    data = gemini_call(model, key, prompt, use_schema)
                    items = data.get("fikirler") if isinstance(data, dict) else data
                    if isinstance(items, list) and items:
                        log(f"gemini ok: {model} ({len(items)} ideas)")
                        return items, model
                    log(f"gemini {model}: empty/invalid JSON shape")
                except urllib.error.HTTPError as e:
                    msg = e.read().decode("utf-8", "replace")[:300]
                    log(f"gemini {model} HTTP {e.code}: {msg}")
                    last_reason = gemini_reason(e.code, msg)
                    if "API_KEY_INVALID" in msg or e.code in (401, 403):
                        log("API key rejected: using bank")
                        uyarilar.append(last_reason)
                        return None, None
                    if e.code == 400 and use_schema:
                        continue  # retry without schema
                    break
                except Exception as e:  # noqa: BLE001 - any failure falls back to the bank
                    log(f"gemini {model} error: {type(e).__name__}: {e}")
                    last_reason = "Gemini'ye ulaşılamadı ya da cevabı bozuktu"
                    if use_schema:
                        continue
                    break
        if attempt == 0:
            try:
                candidates = list_flash_models(key)[:3]
                log(f"configured models failed, trying discovered: {candidates}")
            except Exception as e:  # noqa: BLE001
                log(f"model discovery failed: {e}")
                break
    uyarilar.append(last_reason or "Gemini fikir üretemedi")
    return None, None


# ---------- trends (Groq browser search) ----------

def get_trends(key, today, models, uyarilar):
    """Asks a Groq model with built-in browser search for this week's Turkish Reels/TikTok trends."""
    prompt = (
        f"Bugün {today.isoformat()}. Web'de ara: bu hafta Türkiye'de Instagram Reels ve TikTok'ta viral olan akımlar, "
        "trend sesler/şarkılar, video formatları ve herkesin konuştuğu gündem konuları (dizi, maç, olay, hava, özel gün). "
        "Hediye, kamera, teknoloji, çiftler, nostalji ve oyunla ilgili olanlara öncelik ver. "
        "Bulamadığın şeyi uydurma; emin olmadığın tarihli bilgiyi yazma. "
        "En sonda 'GUNDEM:' yazan bir satır koy ve altına en fazla 8 madde yaz, her madde tek satır: "
        "akım/konu - kısaca ne olduğu - bir kamera/teknoloji hediye mağazasının Reels'ine nasıl uyarlanır."
    )
    reason = None
    for model in models:
        body = {"model": model, "messages": [{"role": "user", "content": prompt}],
                "tools": [{"type": "browser_search"}], "tool_choice": "required",
                "reasoning_effort": "low", "max_completion_tokens": 4000}
        req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
                                     data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                                              "User-Agent": "reels-fikir/1.0"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.loads(r.read().decode("utf-8"))
            text = data["choices"][0]["message"].get("content") or ""
            text = re.sub(r"【[^】]*】", "", text)
            if "GUNDEM:" in text:
                text = text.rsplit("GUNDEM:", 1)[1]
            lines = [ln.strip(" *-•\t") for ln in text.strip().splitlines() if ln.strip(" *-•\t")]
            lines = [re.sub(r"^\d+[.)]\s*", "", ln) for ln in lines][:8]
            if lines:
                log(f"trends ok: {model} ({len(lines)} items)")
                return lines
            reason = "Groq gündem araması boş döndü"
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:300]
            log(f"groq {model} HTTP {e.code}: {msg}")
            if e.code == 401:
                uyarilar.append("Groq anahtarı geçersiz (yenisini al, GitHub'a ekle)")
                return None
            reason = ("Groq günlük ücretsiz kotası doldu" if e.code == 429 else
                      f"Groq gündem araması hata verdi (kod {e.code})")
        except Exception as e:  # noqa: BLE001 - trends are optional
            log(f"groq {model} error: {type(e).__name__}: {e}")
            reason = "Groq'a ulaşılamadı"
    uyarilar.append(reason or "Gündem araması yapılamadı")
    return None


# ---------- fallback bank ----------

def in_season(mmdd, today):
    """Seasonal bank ideas are used from 21 days before until 3 days after their date."""
    m, d = map(int, mmdd.split("-"))
    for y in (today.year - 1, today.year, today.year + 1):
        if -3 <= (date(y, m, d) - today).days <= 21:
            return True
    return False


def pick_from_bank(bank, n, tur, ctx, taken):
    allowed_keys = ctx["product_keys"]
    liked_k = {i["kalip"] for i in ctx["liked"]}
    liked_u = {i["urun"].lower() for i in ctx["liked"]}
    dis_k = {i["kalip"] for i in ctx["disliked"]}
    dis_pairs = {(i["kalip"], tuple(urun_anahtarlari(i["urun"]))) for i in ctx["disliked"]}
    target_refs = {r["no"] for r in ctx["ref_targets"]}
    used_refs = ctx["used_refs"]
    urun_keys = set()
    for p in ctx.get("urun_products", []):
        urun_keys.update(urun_anahtarlari(p["ad"]))
    avoid_titles = ctx["recent_titles"] + [i["baslik"] for i in ctx["disliked"]] + [t["baslik"] for t in taken]

    def eligible(i, allow_used):
        if i["tur"] != tur:
            return False
        if i["urun_anahtar"] and not set(i["urun_anahtar"]) <= allowed_keys:
            return False
        if not allow_used and i["id"] in ctx["used_bank"]:
            return False
        if i["id"] in ctx["disliked_bank"]:
            return False
        if (i["kalip"], tuple(i["urun_anahtar"])) in dis_pairs:
            return False
        if i.get("ozel_gun") and not in_season(i["ozel_gun"], ctx["today"]):
            return False
        if any(similar(i["baslik"], t) for t in avoid_titles):
            return False
        return True

    def score(i):
        s = random.random()
        if i.get("referans") in target_refs:
            s += 4
        elif ctx["ilk_etap"] and i.get("referans") and i["referans"] not in used_refs:
            s += 2
        if i["kalip"] in liked_k:
            s += 1.5
        if i["urun"].lower() in liked_u:
            s += 1
        if i["kalip"] in dis_k:
            s -= 1.5
        if i.get("ozel_gun"):
            s += 3
        if tur == "urun" and urun_keys & set(i["urun_anahtar"]):
            s += 5
        return s

    out = []
    for allow_used in (False, True):
        pool = sorted((i for i in bank if eligible(i, allow_used)), key=score, reverse=True)
        kalips = {t["kalip"] for t in taken}
        for i in pool:
            if len(out) >= n:
                break
            if i in out or (tur == "kisa" and i["kalip"] in kalips and len(pool) > n * 3):
                continue
            out.append(i)
            kalips.add(i["kalip"])
        if len(out) >= n:
            break
    result = []
    for i in out[:n]:
        idea = {k: v for k, v in i.items() if k not in ("id", "urun_anahtar", "kaynak", "ozel_gun")}
        idea["bank_id"] = i["id"]
        if tur == "urun":
            feats = next((p["ozellikler"] for p in ctx["products"]
                          if set(urun_anahtarlari(p["ad"])) & set(i["urun_anahtar"])), [])
            idea["ozellikler"] = feats[:4] if len(feats) >= 2 else (
                feats + ["Kutudaki/sitedeki en çarpıcı özellik (ör. çözünürlük, pil, ekran)",
                         "Günlük kullanımda en çok işe yarayan özellik", "Hediye kutusundan çıkan ekstralar"])[:4]
        result.append(idea)
    return result


# ---------- notify ----------

def page_url(cfg):
    if cfg.get("sayfa_adresi"):
        return cfg["sayfa_adresi"]
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in repo:
        owner, name = repo.split("/", 1)
        return f"https://{owner.lower()}.github.io/{name}/"
    return ""


def notify(topic, day, url):
    kisa = [i for i in day["fikirler"] if i["tur"] == "kisa"]
    urun = [i for i in day["fikirler"] if i["tur"] == "urun"]
    title = f"🎬 Bugünün {len(kisa)} Reels fikri" + (" + ürün videosu" if urun else "")
    lines = [f"{n}. {i['baslik']} ({i['urun']}, {i['sure']})" for n, i in enumerate(kisa, 1)]
    lines += [f"🎥 Ürün videosu: {i['baslik']}" for i in urun]
    if day.get("gundem"):
        lines.append("📈 Gündem araması yapıldı")
    if day.get("kaynak") == "yedek":
        lines.append("(Bugün yedek fikir bankasından)")
    lines += [f"⚠️ {u}" for u in day.get("uyarilar", [])]
    lines.append("Tam liste için dokun 👆")
    payload = {"topic": topic, "title": title, "message": "\n".join(lines),
               "tags": ["clapper", "warning"] if day.get("uyarilar") else ["clapper"]}
    if day.get("uyarilar"):
        payload["title"] = "⚠️ " + title + " (uyarı var)"
        payload["priority"] = 4
    if url:
        payload["click"] = f"{url}#{day['tarih']}"
        payload["actions"] = [{"action": "view", "label": "Fikirleri aç", "url": payload["click"]}]
    req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        log(f"ntfy: {r.status}")


# ---------- main ----------

def main():
    cfg = read_json(ROOT / "ayarlar.json", {})
    site = read_json(DOCS_DATA / "site.json", {})
    hedef = {"kisa": int(cfg.get("aylik_hedef_kisa", 20)), "urun": int(cfg.get("aylik_hedef_urun", 5))}
    if site and site.get("hedef") != hedef:
        site["hedef"] = hedef
        write_json(DOCS_DATA / "site.json", site)
    now = datetime.now(TR)
    today = date.fromisoformat(os.environ["TARIH"]) if os.environ.get("TARIH") else now.date()
    force = os.environ.get("ZORLA") in ("1", "true", "True")
    out_path = DAY_DIR / f"{today.isoformat()}.json"
    hh, mm = (int(x) for x in cfg.get("bildirim_saati", "08:30").split(":"))
    if not force:
        if out_path.exists():
            log("today's ideas already exist")
            return
        if not os.environ.get("TARIH") and (now.hour, now.minute) < (hh, mm):
            log(f"not due yet ({now:%H:%M} < {hh:02d}:{mm:02d})")
            return

    products = load_products()
    product_keys = set()
    for p in products:
        product_keys.update(urun_anahtarlari(p["ad"]))
    bank = read_json(ROOT / "data" / "bank.json", [])
    refs = read_json(ROOT / "data" / "referanslar.json", [])
    history = [d for d in load_history() if d.get("tarih") != today.isoformat()]
    votes = vote_state()

    all_ideas = [i for d in history for i in d.get("fikirler", [])]
    cutoff = (today - timedelta(days=cfg.get("tekrar_kontrol_gun", 60))).isoformat()
    recent_titles = [i["baslik"] for d in history if d.get("tarih", "") >= cutoff for i in d.get("fikirler", [])]
    liked, disliked = [], []
    for i in all_ideas:
        v = votes.get(i.get("id"), {})
        if v.get("oy") == "dislike":
            disliked.append(i)
        elif v.get("oy") == "like" or v.get("cekildi"):
            liked.append(i)
    used_refs = {i["referans"] for i in all_ideas if i.get("referans")}
    ref_targets = []
    if cfg.get("ilk_etap_referans", True):
        ref_targets = [r for r in refs if r["no"] not in used_refs][: cfg.get("ilk_etap_gunluk_referans", 3)]

    n_short = int(cfg.get("gunluk_kisa_fikir", 5))
    is_urun_day = GUNLER[today.weekday()] == cfg.get("urun_videosu_gunu", "pazartesi").lower()
    n_urun = int(cfg.get("urun_videosu_sayisi", 1)) if is_urun_day else 0
    last_feat = {}
    for d in history:
        for i in d.get("fikirler", []):
            if i["tur"] == "urun":
                for k in urun_anahtarlari(i["urun"]) or [i["urun"].lower()]:
                    last_feat[k] = d["tarih"]

    def feat_key(p):
        ks = urun_anahtarlari(p["ad"]) or [p["ad"].lower()]
        return min(last_feat.get(k, "0000") for k in ks)
    urun_products = sorted(products, key=feat_key)[:n_urun] if n_urun else []

    bank_examples = [i for i in bank if i.get("kaynak") in ("ornek", "referans")]
    examples = [{k: v for k, v in i.items() if k not in ("id", "urun_anahtar", "kaynak", "referans_url", "ozel_gun")}
                for i in random.sample(bank_examples, min(5, len(bank_examples)))]
    ctx = dict(today=today, products=products, product_keys=product_keys, examples=examples,
               special=upcoming_special(today, cfg), liked=liked, disliked=disliked,
               recent_titles=recent_titles, ref_targets=ref_targets, used_refs=used_refs,
               n_short=n_short, n_urun=n_urun, urun_products=urun_products,
               ilk_etap=cfg.get("ilk_etap_referans", True),
               used_bank={i.get("bank_id") for i in all_ideas if i.get("bank_id")},
               disliked_bank={i.get("bank_id") for i in disliked if i.get("bank_id")})

    uyarilar = []
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    ctx["gundem"] = None
    if groq_key:
        ctx["gundem"] = get_trends(groq_key, today, cfg.get("groq_modelleri", ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]),
                                   uyarilar)
    else:
        log("no GROQ_API_KEY: skipping trends")

    kisa, urun, model = [], [], None
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        uyarilar.append("Gemini anahtarı yok: fikirler yedek bankadan")
    if key:
        items, model = ask_gemini(ctx, key, cfg.get("gemini_modelleri", ["gemini-3.8-flash"]), uyarilar)
        avoid = recent_titles + [i["baslik"] for i in disliked]
        for raw in items or []:
            tur = raw.get("tur") if isinstance(raw, dict) and raw.get("tur") in ("kisa", "urun") else "kisa"
            idea = validate(raw, tur)
            if not idea:
                log(f"rejected (schema): {str(raw)[:80]}")
                continue
            if any(similar(idea["baslik"], t) for t in avoid) or any(
                    similar(idea["ekran_yazisi"], d["ekran_yazisi"]) for d in disliked):
                log(f"rejected (repeat): {idea['baslik']}")
                continue
            target = kisa if tur == "kisa" else urun
            if len(target) < (n_short if tur == "kisa" else n_urun):
                target.append(idea)
                avoid.append(idea["baslik"])
    else:
        log("no GEMINI_API_KEY: using bank")

    from_bank = 0
    if len(kisa) < n_short:
        extra = pick_from_bank(bank, n_short - len(kisa), "kisa", ctx, kisa)
        kisa += extra
        from_bank += len(extra)
    if len(urun) < n_urun:
        extra = pick_from_bank(bank, n_urun - len(urun), "urun", ctx, urun)
        urun += extra
        from_bank += len(extra)

    ref_by_no = {r["no"]: r for r in refs}
    fikirler = []
    for n, idea in enumerate(kisa + urun, 1):
        idea["id"] = f"{today.isoformat()}-{n}"
        if idea.get("referans") in ref_by_no:
            idea["referans_url"] = ref_by_no[idea["referans"]]["url"]
        else:
            idea["referans"] = None
            idea.pop("referans_url", None)
        fikirler.append(idea)

    kaynak = "gemini" if model and from_bank == 0 else ("karisik" if model else "yedek")
    if model and from_bank:
        uyarilar.append(f"Gemini'nin {from_bank} fikri elendi, yerine yedek bankadan geldi")
    day = {"tarih": today.isoformat(), "uretildi": now.isoformat(timespec="minutes"),
           "kaynak": kaynak, "model": model, "gundem": ctx["gundem"], "uyarilar": uyarilar,
           "fikirler": fikirler}
    if force:
        # Regenerated ideas reuse today's ids: drop votes cast on the replaced ideas.
        state = read_json(DOCS_DATA / "oylar.json", {"oylar": {}, "islenen": []})
        stale = [k for k in state.get("oylar", {}) if k.startswith(today.isoformat() + "-")]
        if stale:
            for k in stale:
                del state["oylar"][k]
            write_json(DOCS_DATA / "oylar.json", state)
            log(f"cleared {len(stale)} votes of replaced ideas")
    write_json(out_path, day)
    index = read_json(DOCS_DATA / "index.json", {"gunler": []})
    index["gunler"] = sorted(set(index["gunler"]) | {today.isoformat()}, reverse=True)
    write_json(DOCS_DATA / "index.json", index)
    log(f"wrote {out_path.name}: {len(kisa)} short + {len(urun)} product, source={kaynak}")

    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if topic and not os.environ.get("DRY_RUN"):
        try:
            notify(topic, day, page_url(cfg))
        except Exception as e:  # noqa: BLE001 - ideas are saved even if the push fails
            log(f"ntfy failed: {e}")


if __name__ == "__main__":
    main()
