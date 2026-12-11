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
        "gundem_no": {"type": "INTEGER", "nullable": True},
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
        "Düzgün Türkçe yaz: ç, ğ, ı, İ, ö, ş, ü harflerini mutlaka kullan (ör. 'şekerlerim', 'anı yaşa').",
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
        k = ctx.get("gundem_min", 2)
        lines += ["", "## Bu haftanın Türkiye gündemi ve akımları (web aramasından)",
                  "🔥 olanların kaynağı var, gerçekten yayılmış. 🔎 olanlar Türkiye'de bugün Google'da gerçekten çok "
                  "aranan konular (Reels akımı değil): ürünlere doğal bağlanabiliyorsa (maç izleme anı, dizi finali, kar, "
                  "özel gün gibi) 1-2 fikirde kullan, siyaset/ölüm/kaza gibi hassas konuları ASLA kullanma, uymuyorsa zorlama. "
                  "İşaretsiz olanlar DOĞRULANMAMIŞ: gerçek bir akımmış gibi anlatma ('herkes bunu yapıyor' deme), sadece ilham al.",
                  ("Uygunsa bunlardan yararlan:" if ctx.get("istek") else
                   f"Kısa fikirlerden en az {k} tanesi bu maddelerden birine dayansın; her biri FARKLI bir maddeye, "
                   "önce 🔥 olanlar."),
                  "Bir maddeye dayanan fikirde 'gundem_no' alanına o maddenin numarasını yaz; dayanmayanlarda null."]
        lines += [f"{n}. {g}" for n, g in enumerate(ctx["gundem"], 1)]
    if ctx["liked"]:
        lines += ["", "## Beğenilen/çekilen fikirler (bu tarzdan daha çok üret, ama aynısını tekrarlama)"]
        lines += [f"- {i['baslik']} | {i['kalip']} | {i['urun']}" for i in ctx["liked"][-25:]]
    if ctx["disliked"]:
        lines += ["", "## Elenen fikirler (bunlara benzeyen HİÇBİR fikir üretme)"]
        lines += [f"- {i['baslik']} | {i['kalip']} | {i['urun']} | \"{i['ekran_yazisi']}\"" for i in ctx["disliked"][-40:]]
    if ctx["recent_titles"]:
        lines += ["", "## Son günlerde gönderilen başlıklar (tekrar etme, benzerini de üretme)"]
        lines.append("; ".join(ctx["recent_titles"][-150:]))
    istek = ctx.get("istek")
    if istek:
        lines += ["", "## Taha'nın özel isteği (EN ÖNCELİKLİ: fikirler buna göre olsun)"]
        lines.append(istek.get("metin") or "Özel bir not yok: bugünkülerden tamamen farklı, taze fikirler ver.")
        if istek.get("link"):
            lines.append(f"Taha şu videoyu uyarlamak istiyor: {istek['link']}")
            if istek.get("link_ozet"):
                lines.append(f"Web aramasıyla bu video hakkında bulunanlar: {istek['link_ozet']}")
            else:
                lines.append("Bu videonun içeriğini göremiyorsun: Taha'nın açıklamasına dayan; açıklama yoksa "
                             "platformdan ve bağlantıdan anlaşılanla genel bir uyarlama yap, uydurma ayrıntı ekleme.")
            lines.append("Videonun görüntüsü/sesi/metni birebir kopyalanmaz; fikir bizim ürünlere ve Taha+Sude'ye uyarlanır.")
        if ctx.get("bugun_basliklar"):
            lines.append("Bugün zaten verilen fikirler (bunlara benzemesin): " + "; ".join(ctx["bugun_basliklar"]))
    lines += ["", "## İstenen"]
    if ctx["n_short"]:
        lines.append(f"{ctx['n_short']} adet tur=\"kisa\" fikir: 6-15 sn (anı videosu 30 sn'ye kadar), POV/duygu/şaka/"
                     "paylaşım tetikleyen, izleyicinin kendini ya da birini etiketleyeceği bir an. "
                     "Her fikir farklı kalıp ve mümkünse farklı ürün olsun. Taha+Sude çift dinamiğini kullan.")
    if ctx["ref_targets"]:
        lines.append("Bu kısa fikirlerden ilk " + str(len(ctx["ref_targets"])) +
                     " tanesi şu en çok izlenen referans Reels'lerin uyarlaması olsun (her birine 'referans' alanına numarasını yaz):")
        lines += [f"  #{r['no']} ({r['izlenme']}): {r['aciklama']}" for r in ctx["ref_targets"]]
        lines.append("Diğer fikirlerde referans null olabilir.")
    if ctx["n_urun"]:
        names = ", ".join(p["ad"] for p in ctx["urun_products"]) or "isteğe en uygun ürün(ler)"
        lines.append(f"{'Ayrıca ' if ctx['n_short'] else ''}{ctx['n_urun']} adet tur=\"urun\" ürün özellik videosu fikri, ürün(ler): {names}. "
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

def clean_lines(text, marker):
    """Keeps the list after the last marker line, without citation marks, bullets or markdown."""
    text = re.sub(r"【[^】]*】", "", text or "")
    parts = re.split(rf"(?im)^[#*\s]*{marker}[*\s]*$|{marker}", text)
    if len(parts) > 1:
        text = parts[-1]
    out = []
    for ln in text.splitlines():
        ln = re.sub(r"\*\*|__|`", "", ln).strip(" *-•\t#")
        ln = re.sub(r"^\d+[.)]\s*", "", ln).strip()
        if ln and not re.fullmatch(marker, ln, re.I):
            out.append(ln)
    return out


def groq_search(key, models, prompt):
    """Returns (text, error_code) from the first Groq model that answers with browser search."""
    err = None
    # Browser search sometimes fails with "output_parse_failed": retry each model a few times.
    for model in [m for m in models for _ in range(3)]:
        body = {"model": model, "messages": [{"role": "user", "content": prompt}],
                "tools": [{"type": "browser_search"}], "tool_choice": "required",
                "reasoning_effort": "low", "max_completion_tokens": 12000}
        req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
                                     data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                                              "User-Agent": "reels-fikir/1.0"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.loads(r.read().decode("utf-8"))
            choice = data["choices"][0]
            content = choice["message"].get("content") or ""
            log(f"groq {model}: finish={choice.get('finish_reason')} chars={len(content)} usage={data.get('usage', {}).get('completion_tokens')}")
            if content.strip():
                return content, None
            err = None
        except urllib.error.HTTPError as e:
            log(f"groq {model} HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")
            err = e.code
            if e.code in (401, 429):
                break
        except Exception as e:  # noqa: BLE001
            log(f"groq {model} error: {type(e).__name__}: {e}")
            err = "net"
    return None, err


def link_summary(key, link, models):
    """Best effort: what web search can tell about a video link (Instagram usually blocks this)."""
    prompt = (f"Şu videoyu web'de ara ve içeriğini anlat: {link} . Videoda ne oluyor, ekran yazısı/ses/format ne, "
              "neden ilgi çekiyor? Bulamazsan uydurma, sadece 'BULUNAMADI' yaz. "
              "En sonda 'OZET:' satırından sonra en fazla 4 madde yaz.")
    text, _ = groq_search(key, models, prompt)
    if not text or "BULUNAMADI" in text.upper():
        return None
    lines = clean_lines(text, r"[OÖ]ZET\s*:?")[:4]
    return " ".join(lines) or None

def google_trends(limit, uyarilar):
    """Today's top Google searches in Turkey (public RSS, real data). Items are marked with 🔎."""
    import xml.etree.ElementTree as ET
    ns = {"ht": "https://trends.google.com/trending/rss"}
    try:
        req = urllib.request.Request("https://trends.google.com/trending/rss?geo=TR",
                                     headers={"User-Agent": "Mozilla/5.0 (reels-fikir)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            root = ET.fromstring(r.read())
    except Exception as e:  # noqa: BLE001 - optional source
        log(f"google trends error: {type(e).__name__}: {e}")
        uyarilar.append("Google Trendler okunamadı")
        return []

    def traffic(s):
        m = re.match(r"([\d.,]+)\s*([KMB]?)", s or "")
        if not m:
            return 0
        return float(m.group(1).replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]

    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        tr = it.findtext("ht:approx_traffic", default="", namespaces=ns).strip()
        news = it.find("ht:news_item", ns)
        haber = news.findtext("ht:news_item_title", default="", namespaces=ns).strip() if news is not None else ""
        url = news.findtext("ht:news_item_url", default="", namespaces=ns).strip() if news is not None else ""
        if title:
            items.append((traffic(tr), f"🔎 {title} - Türkiye'de bugün Google'da {tr} arama"
                          + (f" - haber: {haber}" if haber else "") + (f" ({url})" if url else "")))
    items.sort(key=lambda x: -x[0])
    log(f"google trends: {len(items)} items")
    return [s for _, s in items[:limit]]


def count_strong(gundem):
    return sum(1 for g in gundem or [] if g.startswith("🔥"))


def get_trends(key, today, models, uyarilar):
    """Asks a Groq model with built-in browser search for this week's Turkish Reels/TikTok trends."""
    prompt = (
        f"Bugün {today.isoformat()}. Web'de ara: bu hafta Türkiye'de Instagram Reels ve TikTok'ta viral olan akımlar, "
        "trend sesler/şarkılar, video formatları ve herkesin konuştuğu gündem konuları (dizi, maç, olay, hava, özel gün). "
        "Hediye, kamera, teknoloji, çiftler, nostalji ve oyunla ilgili olanlara öncelik ver. "
        "Bulamadığın şeyi uydurma; emin olmadığın tarihli bilgiyi yazma. "
        "En sonda 'GUNDEM:' yazan bir satır koy ve altına en fazla 10 madde yaz. Her madde TEK satır ve TAM OLARAK şu biçimde:\n"
        "GUCLU | akım/konu - kısaca ne olduğu - kamera/teknoloji hediye mağazasının Reels'ine nasıl uyarlanır | https://kaynak-adresi\n"
        "ya da aynı biçimde ZAYIF ile başlayan satır. GUCLU sadece şu durumda: arama sonuçlarında bu hafta Türkiye'de gerçekten "
        "yayıldığını gösteren bir kaynak bulduysan VE ürünlere doğal şekilde uyarlanabiliyorsa. Satırın sonuna o kaynağın tam "
        "adresini yaz. Kaynak bulamadığın her madde ZAYIF'tır. Önce GUCLU olanları yaz."
    )
    text, err = groq_search(key, models, prompt)
    lines = []
    for ln in (clean_lines(text, r"G[UÜ]NDEM\s*:?") if text else []):
        m = re.match(r"(?i)^(g[uü][cç]l[uü]|zay[ıi]f)\s*[|:–-]?\s*(.+)", ln)
        body = (m.group(2) if m else ln).strip(" |-–")
        url = re.search(r"https?://[^\s|)\]]+", body)
        if url and re.search(r"//(www\.)?(example|kaynak|site|domain)\.|kaynak-adresi|localhost", url.group(0), re.I):
            url = None  # placeholder addresses are not a source
        body = re.sub(r"\s*\|?\s*\(?(kaynak:?)?\s*https?://[^\s|)\]]+\)?", "", body, flags=re.I).strip(" |-–")
        strong = bool(m and m.group(1).lower().startswith("g") and url)  # strong only with a source
        lines.append(("🔥 " if strong else "") + body + (f" ({url.group(0)})" if url else ""))
    lines = sorted(lines, key=lambda s: not s.startswith("🔥"))[:10]
    if lines:
        log(f"trends ok ({len(lines)} items, {count_strong(lines)} strong)")
        if not count_strong(lines):
            log("trends raw tail: " + (text or "")[-700:].replace("\n", " / "))
        return lines
    uyarilar.append({401: "Groq anahtarı geçersiz (yenisini al, GitHub'a ekle)",
                     429: "Groq günlük ücretsiz kotası doldu",
                     "net": "Groq'a ulaşılamadı",
                     None: "Groq gündem araması boş döndü"}.get(err, f"Groq gündem araması hata verdi (kod {err})"))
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


def push(cfg, title, lines, date_str, warn=False):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic or os.environ.get("DRY_RUN"):
        log(f"(push skipped) {title}")
        return
    payload = {"topic": topic, "title": title, "message": "\n".join(lines),
               "tags": ["warning"] if warn else ["clapper"]}
    if warn:
        payload["priority"] = 4
    url = page_url(cfg)
    if url:
        payload["click"] = f"{url}#{date_str}"
        payload["actions"] = [{"action": "view", "label": "Fikirleri aç", "url": payload["click"]}]
    try:
        req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            log(f"ntfy: {r.status}")
    except Exception as e:  # noqa: BLE001 - ideas are saved even if the push fails
        log(f"ntfy failed: {e}")


def notify_daily(cfg, day, kisa, urun, uyarilar):
    title = (f"🔥 Gündem yoğun: bugün {len(kisa)} Reels fikri" if day.get("yogun") else
             f"🎬 Bugünün {len(kisa)} Reels fikri") + (" + ürün videosu" if urun else "")
    lines = [f"{n}. {i['baslik']} ({i['urun']}, {i['sure']})" for n, i in enumerate(kisa, 1)]
    lines += [f"🎥 Ürün videosu: {i['baslik']}" for i in urun]
    if day.get("gundem"):
        n_google = sum(1 for g in day["gundem"] if g.startswith("🔎"))
        lines.append(f"📈 Gündem: {count_strong(day['gundem'])} güçlü akım"
                     + (f", Google'da çok aranan {n_google} konu" if n_google else ""))
    if day.get("kaynak") == "yedek":
        lines.append("(Bugün yedek fikir bankasından)")
    lines += [f"⚠️ {u}" for u in uyarilar]
    lines.append("Tam liste için dokun 👆")
    if uyarilar:
        title = "⚠️ " + title + " (uyarı var)"
    push(cfg, title, lines, day["tarih"], warn=bool(uyarilar))


# ---------- context and generation ----------

def build_ctx(cfg, today, day_ideas):
    products = load_products()
    product_keys = set()
    for p in products:
        product_keys.update(urun_anahtarlari(p["ad"]))
    bank = read_json(ROOT / "data" / "bank.json", [])
    refs = read_json(ROOT / "data" / "referanslar.json", [])
    history = [d for d in load_history() if d.get("tarih") != today.isoformat()]
    votes = vote_state()
    all_ideas = [i for d in history for i in d.get("fikirler", [])] + day_ideas
    cutoff = (today - timedelta(days=cfg.get("tekrar_kontrol_gun", 60))).isoformat()
    recent_titles = [i["baslik"] for d in history if d.get("tarih", "") >= cutoff for i in d.get("fikirler", [])]
    recent_titles += [i["baslik"] for i in day_ideas]
    liked, disliked = [], []
    for i in all_ideas:
        v = votes.get(i.get("id"), {})
        if v.get("oy") == "dislike":
            disliked.append(i)
        elif v.get("oy") == "like" or v.get("cekildi"):
            liked.append(i)
    used_refs = {i["referans"] for i in all_ideas if i.get("referans")}
    last_feat = {}
    for d in history:
        for i in d.get("fikirler", []):
            if i["tur"] == "urun":
                for k in urun_anahtarlari(i["urun"]) or [i["urun"].lower()]:
                    last_feat[k] = d["tarih"]

    def feat_key(p):
        ks = urun_anahtarlari(p["ad"]) or [p["ad"].lower()]
        return min(last_feat.get(k, "0000") for k in ks)

    bank_examples = [i for i in bank if i.get("kaynak") in ("ornek", "referans")]
    examples = [{k: v for k, v in i.items() if k not in ("id", "urun_anahtar", "kaynak", "referans_url", "ozel_gun")}
                for i in random.sample(bank_examples, min(5, len(bank_examples)))]
    return dict(cfg=cfg, today=today, products=products, product_keys=product_keys, examples=examples,
                bank=bank, refs=refs, special=upcoming_special(today, cfg), liked=liked, disliked=disliked,
                recent_titles=recent_titles, ref_targets=[], used_refs=used_refs, n_short=0, n_urun=0,
                urun_products=[], products_by_feature=sorted(products, key=feat_key),
                ilk_etap=cfg.get("ilk_etap_referans", True), gundem=None, istek=None,
                used_bank={i.get("bank_id") for i in all_ideas if i.get("bank_id")},
                disliked_bank={i.get("bank_id") for i in disliked if i.get("bank_id")})


def generate(ctx, uyarilar):
    """Returns (kisa, urun, model, from_bank) for ctx['n_short'] / ctx['n_urun']."""
    cfg, n_short, n_urun = ctx["cfg"], ctx["n_short"], ctx["n_urun"]
    kisa, urun, model = [], [], None
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        uyarilar.append("Gemini anahtarı yok: fikirler yedek bankadan")
    else:
        items, model = ask_gemini(ctx, key, cfg.get("gemini_modelleri", ["gemini-3.8-flash"]), uyarilar)
        avoid = ctx["recent_titles"] + [i["baslik"] for i in ctx["disliked"]]
        for raw in items or []:
            tur = raw.get("tur") if isinstance(raw, dict) and raw.get("tur") in ("kisa", "urun") else "kisa"
            if tur == "kisa" and not n_short and n_urun:
                tur = "urun"
            idea = validate(raw, tur)
            if not idea:
                log(f"rejected (schema): {str(raw)[:80]}")
                continue
            g = idea.get("gundem_no")
            idea["gundem_no"] = g if isinstance(g, int) and 1 <= g <= len(ctx.get("gundem") or []) else None
            if idea["gundem_no"] is None:
                idea.pop("gundem_no")
            if any(similar(idea["baslik"], t) for t in avoid) or any(
                    similar(idea["ekran_yazisi"], d["ekran_yazisi"]) for d in ctx["disliked"]):
                log(f"rejected (repeat): {idea['baslik']}")
                continue
            target = kisa if tur == "kisa" else urun
            if len(target) < (n_short if tur == "kisa" else n_urun):
                target.append(idea)
                avoid.append(idea["baslik"])
    from_bank = 0
    if len(kisa) < n_short:
        extra = pick_from_bank(ctx["bank"], n_short - len(kisa), "kisa", ctx, kisa)
        kisa += extra
        from_bank += len(extra)
    if len(urun) < n_urun:
        extra = pick_from_bank(ctx["bank"], n_urun - len(urun), "urun", ctx, urun)
        urun += extra
        from_bank += len(extra)
    if model and from_bank:
        uyarilar.append(f"Gemini'nin {from_bank} fikri elendi, yerine yedek bankadan geldi")
    return kisa, urun, model, from_bank


def finish_ideas(ideas, day, ctx):
    """Gives ideas fresh ids (never reused, so old votes never land on new ideas) and reference links."""
    ref_by_no = {r["no"]: r for r in ctx["refs"]}
    used = [int(i["id"].rsplit("-", 1)[1]) for i in day["fikirler"] if re.match(r".*-\d+$", i.get("id", ""))]
    nxt = max(used + [day.get("son_no", 0)]) + 1
    for idea in ideas:
        idea["id"] = f"{day['tarih']}-{nxt}"
        nxt += 1
        if idea.get("referans") in ref_by_no:
            idea["referans_url"] = ref_by_no[idea["referans"]]["url"]
        else:
            idea["referans"] = None
            idea.pop("referans_url", None)
    day["son_no"] = nxt - 1
    return ideas


def save_day(day):
    write_json(DAY_DIR / f"{day['tarih']}.json", day)
    index = read_json(DOCS_DATA / "index.json", {"gunler": []})
    index["gunler"] = sorted(set(index["gunler"]) | {day["tarih"]}, reverse=True)
    write_json(DOCS_DATA / "index.json", index)


# ---------- daily run ----------

def run_daily(cfg, today, now, day, force):
    daily_done = any(not i.get("istek") for i in day["fikirler"])
    hh, mm = (int(x) for x in cfg.get("bildirim_saati", "08:30").split(":"))
    if not force:
        if daily_done:
            log("today's ideas already exist")
            return
        if not os.environ.get("TARIH") and (now.hour, now.minute) < (hh, mm):
            log(f"not due yet ({now:%H:%M} < {hh:02d}:{mm:02d})")
            return
    keep = [i for i in day["fikirler"] if i.get("istek")]  # on force, request ideas stay
    ctx = build_ctx(cfg, today, keep)
    ctx["n_short"] = int(cfg.get("gunluk_kisa_fikir", 5))
    if GUNLER[today.weekday()] == cfg.get("urun_videosu_gunu", "pazartesi").lower():
        ctx["n_urun"] = int(cfg.get("urun_videosu_sayisi", 1))
    ctx["urun_products"] = ctx["products_by_feature"][:ctx["n_urun"]]
    if cfg.get("ilk_etap_referans", True):
        ctx["ref_targets"] = [r for r in ctx["refs"] if r["no"] not in ctx["used_refs"]][
            : cfg.get("ilk_etap_gunluk_referans", 3)]

    uyarilar = []
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_key:
        ctx["gundem"] = get_trends(groq_key, today, cfg.get("groq_modelleri", ["openai/gpt-oss-120b"]), uyarilar)
    else:
        log("no GROQ_API_KEY: skipping trends")
    google = google_trends(int(cfg.get("google_trend_sayisi", 8)), uyarilar) if cfg.get("google_trendler", True) else []
    ctx["gundem"] = ((ctx["gundem"] or []) + google) or None
    # Busy trend day: more ideas, most of them on different strong trends, plus a few from the bank.
    base = ctx["n_short"]
    strong = count_strong(ctx["gundem"])
    yogun = strong >= int(cfg.get("yogun_gun_esik", 5))
    bankadan = 0
    if yogun:
        toplam = int(cfg.get("yogun_gun_fikir_sayisi", 10))
        bankadan = min(int(cfg.get("yogun_gun_bankadan", 2)), toplam - 1)
        ctx["n_short"] = toplam - bankadan
        ctx["ref_targets"] = ctx["ref_targets"][: int(cfg.get("yogun_gun_referans", 1))]
        ctx["gundem_min"] = max(2, min(strong, ctx["n_short"] - len(ctx["ref_targets"])))
        log(f"busy trend day: {strong} strong trends -> {toplam} ideas")
    kisa, urun, model, from_bank = generate(ctx, uyarilar)
    if yogun and not model:
        kisa = kisa[:base]  # no AI today: a normal-size day from the bank
        yogun = False
    elif yogun and bankadan:
        extra = pick_from_bank(ctx["bank"], bankadan, "kisa", ctx, kisa)
        for i in extra:
            i["bankadan"] = True
        kisa += extra
    kaynak = "gemini" if model and from_bank == 0 else ("karisik" if model else "yedek")
    day.update({"uretildi": now.isoformat(timespec="minutes"), "kaynak": kaynak, "model": model,
                "gundem": ctx["gundem"], "uyarilar": uyarilar, "yogun": yogun})
    day["fikirler"] = finish_ideas(kisa + urun, day, ctx) + keep
    save_day(day)
    log(f"daily: {len(kisa)} short + {len(urun)} product, source={kaynak}")
    notify_daily(cfg, day, kisa, urun, uyarilar)


# ---------- requests from the page ----------

def run_requests(cfg, today, now, day):
    path = DOCS_DATA / "istekler.json"
    state = read_json(path, {"bekleyen": [], "biten": []})
    if not state.get("bekleyen"):
        return
    limit = int(cfg.get("gunluk_istek_limiti", 6))
    done_today = [r for r in state.get("biten", []) if r.get("tarih") == today.isoformat() and r.get("durum") == "tamam"]
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    groq_models = cfg.get("groq_modelleri", ["openai/gpt-oss-120b"])
    for req in list(state["bekleyen"])[:3]:
        state["bekleyen"].remove(req)
        req["tarih"] = today.isoformat()
        if len(done_today) >= limit:
            req["durum"] = "limit"
            state["biten"].append(req)
            push(cfg, "⚠️ Günlük istek sınırı doldu",
                 [f"Bugün {limit} istek hakkı kullanıldı. Yarın yeniden isteyebilirsin "
                  "(sınır ayarlar.json'daki gunluk_istek_limiti)."], today.isoformat(), warn=True)
            continue
        ctx = build_ctx(cfg, today, day["fikirler"])
        n = max(1, min(5, int(req.get("n") or 3)))
        if req.get("tur") == "urun":
            ctx["n_urun"] = n
        else:
            ctx["n_short"] = n
        ctx["gundem"] = day.get("gundem")
        ctx["bugun_basliklar"] = [i["baslik"] for i in day["fikirler"]]
        if req.get("link") and groq_key:
            req["link_ozet"] = link_summary(groq_key, req["link"], groq_models)
            log(f"link summary: {'found' if req['link_ozet'] else 'not found'}")
        ctx["istek"] = req
        uyarilar = []
        kisa, urun, model, _ = generate(ctx, uyarilar)
        new = finish_ideas(kisa + urun, day, ctx)
        for idea in new:
            idea["istek"] = req["rid"]
            idea["istek_metni"] = req.get("metin") or "Yeni fikir isteği"
            if req.get("gundem_no"):
                idea["gundem_no"] = req["gundem_no"]
            if req.get("link"):
                idea["kaynak_url"] = req["link"]
        day["fikirler"] += new
        req.update({"durum": "tamam", "ids": [i["id"] for i in new], "uyarilar": uyarilar,
                    "bitti": now.isoformat(timespec="minutes")})
        state["biten"].append(req)
        done_today.append(req)
        save_day(day)
        log(f"request {req['rid']}: {len(new)} ideas, model={model}")
        lines = [f"“{req['metin'][:80]}”"] if req.get("metin") else []
        lines += [f"{n}. {i['baslik']} ({i['urun']}, {i['sure']})" for n, i in enumerate(new, 1)]
        if req.get("link"):
            lines.append("🔗 Video içeriği web'de bulundu" if req.get("link_ozet") else
                         "🔗 Videonun içi görülemedi, açıklamana göre uyarlandı")
        lines += [f"⚠️ {u}" for u in uyarilar]
        title = f"✨ İsteğin hazır: {len(new)} yeni fikir"
        push(cfg, ("⚠️ " + title) if uyarilar else title, lines, today.isoformat(), warn=bool(uyarilar))
    state["biten"] = state["biten"][-200:]
    write_json(path, state)


# ---------- main ----------

def main():
    cfg = read_json(ROOT / "ayarlar.json", {})
    if "--gundem-testi" in sys.argv:  # manual check of the trend search only: no files, no push
        uy = []
        res = get_trends(os.environ.get("GROQ_API_KEY", ""), datetime.now(TR).date(),
                         cfg.get("groq_modelleri", ["openai/gpt-oss-120b"]), uy) if os.environ.get("GROQ_API_KEY") else []
        res = (res or []) + google_trends(int(cfg.get("google_trend_sayisi", 8)), uy)
        print("\n".join(res), "\nUYARILAR:", uy)
        return
    site = read_json(DOCS_DATA / "site.json", {})
    hedef = {"kisa": int(cfg.get("aylik_hedef_kisa", 20)), "urun": int(cfg.get("aylik_hedef_urun", 5))}
    if site and site.get("hedef") != hedef:
        site["hedef"] = hedef
        write_json(DOCS_DATA / "site.json", site)
    now = datetime.now(TR)
    today = date.fromisoformat(os.environ["TARIH"]) if os.environ.get("TARIH") else now.date()
    force = os.environ.get("ZORLA") in ("1", "true", "True")
    day = read_json(DAY_DIR / f"{today.isoformat()}.json", None) or {
        "tarih": today.isoformat(), "kaynak": None, "model": None, "gundem": None, "uyarilar": [], "fikirler": []}
    run_daily(cfg, today, now, day, force)
    run_requests(cfg, today, now, day)


if __name__ == "__main__":
    main()
