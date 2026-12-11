"""Builds data/referanslar.json and data/bank.json (the fallback idea bank).

Run once at setup (or again after editing the templates):
    python scripts/build_bank.py
Sources: ANALIZ.md (top-40 reference reels) and ORNEK_FIKIRLER.md (40 example ideas),
plus hand-written reference adaptations and templates below.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# Reference reel number -> content pattern (kalıp), from ANALIZ.md.
REF_KALIP = {
    1: "Sahiplenme POV'u", 2: "Anı/duygu", 3: "Nostalji", 4: "Anı/duygu", 5: "Kutu içeriği",
    6: "Paylaşım tetikleyici", 7: "Hediye sorusu", 8: "Hediye sorusu", 9: "Anı/duygu",
    10: "Stok/aciliyet", 11: "Hediye sorusu", 12: "Trend etiketi", 13: "Trend etiketi",
    14: "Anı/duygu", 15: "Anı/duygu", 16: "Trend etiketi", 17: "Hediye sorusu",
    18: "Sahiplenme POV'u", 19: "Anı/duygu", 20: "Anı/duygu", 21: "İkilik", 22: "İkilik",
    23: "Ürün özellik", 24: "Ürün özellik", 25: "Ürün özellik", 26: "Takipçi akımı",
    27: "Nostalji", 28: "Nostalji", 29: "Relatable", 30: "Ürün özellik", 31: "Stok/aciliyet",
    32: "Hediye sorusu", 33: "Paylaşım tetikleyici", 34: "Relatable", 35: "Relatable",
    36: "Nostalji", 37: "ASMR", 38: "Nostalji", 39: "İkilik", 40: "Mizah",
}

# Product key detection, shared with the generator (keep in sync with fikir_uret.py).
URUN_ANAHTAR = [
    ("8k", r"8\s*k"), ("5k", r"5\s*k"), ("4k", r"4\s*k"), ("aksiyon", r"aksiyon"),
    ("magsafe", r"magsafe|arka ekran"), ("konsol", r"konsol"), ("mikrofon", r"mikrofon"),
    ("dijital", r"dijital"),
]


def urun_anahtarlari(text):
    t = text.lower()
    return [k for k, rx in URUN_ANAHTAR if re.search(rx, t)]


def parse_references():
    text = (ROOT / "ANALIZ.md").read_text(encoding="utf-8")
    refs = []
    for m in re.finditer(r"^(\d+)\. ([\d,]+ (?:Mn|B)), (.+), (https://www\.instagram\.com/reel/\S+)$", text, re.M):
        no = int(m.group(1))
        refs.append({
            "no": no, "izlenme": m.group(2), "aciklama": m.group(3).strip(),
            "url": m.group(4).rstrip("/") + "/", "kalip": REF_KALIP.get(no, ""),
        })
    assert len(refs) == 40, f"expected 40 references, got {len(refs)}"
    return refs


KEYMAP = {
    "kalıp": "kalip", "ürün": "urun", "kim": "kim", "ilk 2 sn": "ilk_2_saniye",
    "ekran yazısı": "ekran_yazisi", "çekim": "cekim", "süre": "sure", "ses": "ses",
    "zorluk": "zorluk", "açıklama": "aciklama",
}

CTA = {
    "Sahiplenme": "Hangisi senin tarzın? Yorumlara yaz 👇",
    "Anı": "Anılarını telefonda kaybetme 🤍 Biriktirmeyi seven birine gönder.",
    "Kutu": "Kutudan en çok hangisini sevdin? 👇",
    "Paylaşım": "Bunu görmesi gereken kişiyi etiketle 🤭",
    "Relatable": "Senin grubunda bu kim? Etiketle 👀",
    "Trend": "Sen de duydun mu? Yorumlara 'ben' yaz 👇",
    "Hediye": "Hediye arayan birine gönder 🎁",
    "Nostalji": "Çocukluğunu hatırlatan birini etiketle 🥹",
    "Stok": "Sipariş için profildeki bağlantıya tıkla 🚨",
    "Mizah": "Kendini gördüysen beğen 😂",
    "İkilik": "Sen hangisisin? Yorumlara yaz 👇",
    "ASMR": "Kulaklıkla izleyen var mı? 🎧",
    "Takipçi": "Çektiğini bizi etiketleyerek paylaş, en güzeline sürpriz 🎁",
}


def cta_for(kalip):
    for k, v in CTA.items():
        if kalip.lower().startswith(k.lower()):
            return v
    return "Kaydet, çekerken lazım olur 📌 Birine göndermeyi unutma."


def split_steps(s):
    parts = [p.strip(" ;.") for p in re.split(r"\d\)\s*", s) if p.strip(" ;.")]
    if len(parts) <= 1:
        parts = [p.strip() for p in re.split(r"\s*→\s*|;\s*", s) if p.strip()]
    return parts


# Missing fields in ORNEK_FIKIRLER.md, filled by hand so every idea is shoot-ready.
EXAMPLE_FILL = {
    7: {"ilk_2_saniye": "Kurdeleli hediye paketi elde, kurdele çekiliyor"},
    8: {"ilk_2_saniye": "Telefonda sepet ekranı, parmak 'satın al'a yaklaşıyor"},
    9: {"ilk_2_saniye": "Ojeli el çantadan pembe kamerayı çıkarıyor"},
    10: {"ilk_2_saniye": "Kahve, kitap, çiçekli masa; kamera ortada"},
    11: {"ilk_2_saniye": "Taha elinde mağaza poşetiyle kameraya bakıyor"},
    12: {"ilk_2_saniye": "Sude'nin gözleri Taha'nın elleriyle kapalı"},
    13: {"ilk_2_saniye": "Kameranın ekranında flaşlı, grainli Eminönü karesi"},
    14: {"ilk_2_saniye": "Kapalı konsol avuçta, düğmeye basılıyor"},
    15: {"ilk_2_saniye": "Konsolun ekranında oyun listesi hızla kayıyor", "referans": 38},
    16: {"ilk_2_saniye": "Taha konsolu hediye paketinde uzatıyor"},
    18: {"ilk_2_saniye": "Aynada bulanık, flaşlı bir selfie"},
    19: {"ilk_2_saniye": "Rüzgârda Taha konuşuyor, ses cızırtılı"},
    20: {"ilk_2_saniye": "Uzaktan çekilmiş, sahilde yürüyen çift"},
    21: {"ilk_2_saniye": "Kask/bisiklet üstüne takılmış kameranın açısı"},
    22: {"ilk_2_saniye": "Kamera su dolu kaba bırakılıyor"},
    23: {"ilk_2_saniye": "Aynı manzaranın iki karesi yan yana, üstte A / B"},
    24: {"ilk_2_saniye": "Balkondan geniş açı, kamera ekranı ortada"},
    25: {"ilk_2_saniye": "Rafta sıra sıra duran kameralar, üzgün ışık"},
    26: {"ilk_2_saniye": "Telefonda 'yeni sipariş' bildirimi, ikisi zıplıyor"},
    27: {"ilk_2_saniye": "Makas kutunun bandını kesiyor, yakın çekim"},
    28: {"ilk_2_saniye": "Masada farklı renkte kameralar yan yana"},
    29: {"ilk_2_saniye": "Laptop başında yorgun Sude, başını masaya koyuyor"},
    30: {"ilk_2_saniye": "Annenin elinde dijital kamera, torunu çekiyor",
         "cekim": ["Annenin eli kamerayı tutuyor", "Kameranın ekranında torunun karesi",
                   "Anne gülümseyerek ekrana bakıyor (yüz gösterilmek istenmezse sadece eller)"]},
    31: {"ilk_2_saniye": "Telefon ekranında 'depolama alanı dolu' uyarısı"},
    32: {"ilk_2_saniye": "Taha kamerayı Sude'nin önüne koyuyor"},
    33: {"ilk_2_saniye": "Yatakta boş çanta, yanına ürünler diziliyor"},
    34: {"ilk_2_saniye": "Masada 4K kamera, mikrofon ve MagSafe ekran yan yana",
         "cekim": ["Üç ürün masada yan yana", "Taha mikrofonu yakaya, ekranı telefona takıyor",
                   "Kameraya dönüp 'kayıttayım' deyip ilk vlog cümlesi"]},
    35: {"ilk_2_saniye": "Sude kamerayla Taha'yı çekiyor, Taha da onu"},
    36: {"ilk_2_saniye": "Yılbaşı ağacının ışıkları kameranın ekranında",
         "cekim": ["Ağacın ışıkları kameranın ekranında", "Gece boyunca flaşlı kareler hızlı geçiş",
                   "Gece yarısı geri sayımı kameranın ekranından"], "ozel_gun": "12-31"},
    37: {"ilk_2_saniye": "Masada çiçek buketi, yanında kamera kutusu",
         "cekim": ["Taha çiçeği uzatıyor gibi yapıyor", "Arkasından kamera kutusunu çıkarıyor",
                   "Sude'nin sevinçli tepkisi / sadece kutuyu açan eller"], "ozel_gun": "02-14"},
    38: {"ilk_2_saniye": "Aynı mekânda ikisi sırt sırta kameralarıyla"},
    39: {"ilk_2_saniye": "Takipçilerin gönderdiği bir videodan kare",
         "cekim": ["Sude kameraya 'sizin çektiklerinizi paylaşıyoruz' diyor",
                   "Takipçi videolarından 2-3 kısa kesit (izinli)", "Kupon yazısı ekranda"],
         "sure": "10 sn"},
    40: {"ilk_2_saniye": "'Link nerede?' yorumlarının ekran görüntüsü"},
}


def parse_examples(refs_by_no):
    text = (ROOT / "ORNEK_FIKIRLER.md").read_text(encoding="utf-8")
    blocks = re.split(r"^### ", text, flags=re.M)[1:]
    ideas = []
    for block in blocks:
        lines = block.strip().splitlines()
        m = re.match(r"(\d+)\. (.+)", lines[0])
        no, title = int(m.group(1)), re.sub(r"\s*\(aynısı\)", "", m.group(2)).strip()
        f = {}
        for line in lines[1:]:
            line = line.strip()
            if not line.startswith("- "):
                continue
            for part in line[2:].split(" · "):
                if ":" not in part:
                    continue
                k, v = part.split(":", 1)
                key = KEYMAP.get(k.strip().replace("İ", "i").lower())
                if key:
                    f[key] = v.strip()
        kalip_raw = f.get("kalip", "")
        ref = None
        rm = re.search(r"#(\d+)", kalip_raw)
        if rm and int(rm.group(1)) in refs_by_no:
            ref = int(rm.group(1))
        kalip = re.sub(r"\s*\(.*?\)", "", kalip_raw).strip()
        ekran = f.get("ekran_yazisi", "").strip().strip('"')
        cekim = split_steps(f["cekim"]) if f.get("cekim") else []
        zorluk = int(re.match(r"\d", f.get("zorluk", "1")).group(0))
        idea = {
            "tur": "kisa", "baslik": title, "kalip": kalip, "referans": ref,
            "urun": f.get("urun", ""), "kim": f.get("kim", ""),
            "ilk_2_saniye": f.get("ilk_2_saniye", ""), "ekran_yazisi": ekran,
            "cekim": cekim, "sure": f.get("sure", ""), "ses": f.get("ses", "trend ses"),
            "aciklama": f.get("aciklama", "").strip().strip('"'), "zorluk": zorluk,
            "kaynak": "ornek",
        }
        idea.update(EXAMPLE_FILL.get(no, {}))
        if not idea["cekim"]:
            idea["cekim"] = [idea["ilk_2_saniye"], "Ürün yakın çekim", "Kapanış: ürün elde, ekran yazısıyla"]
        if not idea["sure"]:
            idea["sure"] = "8 sn"
        if not idea["aciklama"]:
            idea["aciklama"] = f"{ekran[:1].upper() + ekran[1:]} {cta_for(kalip)}"
        idea["ses"] = idea["ses"] or "trend ses"
        ideas.append(idea)
    assert len(ideas) == 40, len(ideas)
    return ideas


def K(ref, baslik, urun, kim, ilk, ekran, cekim, sure, ses, aciklama, zorluk, ozel_gun=None, tur="kisa", kapanis=None):
    d = {"tur": tur, "baslik": baslik, "kalip": REF_KALIP[ref], "referans": ref, "urun": urun, "kim": kim,
         "ilk_2_saniye": ilk, "ekran_yazisi": ekran, "cekim": cekim, "sure": sure, "ses": ses,
         "aciklama": aciklama, "zorluk": zorluk, "kaynak": "referans"}
    if ozel_gun:
        d["ozel_gun"] = ozel_gun
    if tur == "urun":
        d["ozellikler"] = []
        d["kapanis"] = kapanis or "Ürünü kameraya uzatıp 'bağlantı profilde' de."
    return d


# Hand-written adaptations of top-40 references not covered by ORNEK_FIKIRLER.md.
REF_IDEAS = [
    K(3, "En nostaljik hediye", "Retro el konsolu", "eller",
      "Eski bir oyun kartuşu/ fotoğraf yanında kapalı konsol",
      "en nostaljik hediye bu olabilir mi? 🥹",
      ["Masada eski bir aile fotoğrafı ve konsol", "Konsol açılıyor, çocukluk oyununun açılış ekranı", "Fotoğraf ve konsol yan yana son kare"],
      "13 sn", "nostaljik, yavaş trend ses", "Çocukluğunu hatırlatan en güzel hediye 🎮🥹 Çocukluk arkadaşını etiketle.", 1),
    K(7, "Renkli tezgâhtan minik hediye", "Dijital kamera (renkli)", "Sude'nin elleri",
      "Renkli kameralar tezgâhta yan yana, el birini seçiyor",
      "14 Şubat için minik ama çok tatlı bir öneri 💌",
      ["Renkli kameralar sıralı", "El pembe olanı alıp kalp kutuya koyuyor", "Kutu kurdeleyle kapanıyor"],
      "10 sn", "tatlı trend ses", "Sevgililer Günü'ne minik bir anı makinesi 💌 Sevgiline gönder, anlasın.", 1, "02-14"),
    K(8, "Tüm modumu toplayan hediye", "Dijital kamera", "Sude",
      "Sude kötü bir gün geçirmiş, koltukta mutsuz",
      "tüm modumu toplayacak o hediye 🎀",
      ["Sude mutsuz koltukta", "Taha arkadan hediye kutusunu uzatıyor", "Sude kamerayla Taha'yı çekip gülüyor"],
      "9 sn", "modu değiştiren trend ses (geçişte değişen)", "Moral bozukken gelen en güzel hediye 🎀 Modunu toplayacak kişiyi etiketle.", 1),
    K(9, "Yaz anıları telefonda kaybolmasın", "Aksiyon kamerası", "ikisi",
      "Telefon galerisinde binlerce karışık foto hızla kayıyor",
      "bu yaz anılarımız galeride kaybolmayacak",
      ["Telefon galerisi hızla kayıyor", "Aksiyon kamerasıyla denize atlama / sahil yürüyüşü", "Kameranın ekranında en güzel 3 kare"],
      "14 sn", "yaz trend sesi", "Bu yazın anıları galeride kaybolmasın ☀️ Yaz planı yaptığın kişiyi etiketle.", 2, "06-15"),
    K(10, "Kılıfıyla aksesuar gibi", "Dijital kamera", "Sude'nin elleri",
      "Çantadan sevimli kılıfıyla kamera sarkıyor",
      "aksesuar gibi taşıdığım kameram 🎀",
      ["Kamera kılıfıyla çantaya asılı", "Sokakta yürürken kılıftan çıkarma", "Tek bir flaşlı kare"],
      "8 sn", "tatlı trend ses", "Hem aksesuar hem kamera 🎀 Kılıflı halini seven birini etiketle.", 1),
    K(14, "Hissettiren fotoğraflar", "Dijital kamera", "ikisi",
      "Kameranın ekranında el ele bir kare",
      "bazı fotoğraflar sadece güzel değil, bir şey hissettirir",
      ["Kameranın ekranında el ele kare", "O anın gerçek hali, bulanık arka plan", "Ekranda kareler tek tek geçiyor"],
      "12 sn", "duygusal, yavaş trend ses", "Bazı fotoğraflar bir şey hissettirir 🤍 Kiminle bir kare çekmek istersin?", 1),
    K(15, "Kendine anı hediye et", "Dijital kamera", "Sude",
      "Sude kendine kurdeleli bir kutu uzatıyor",
      "kendime aldığım en güzel hediye: anılar",
      ["Sude kendine kutu uzatıyor", "Kutudan kamera çıkıyor", "Günü kamerayla çekiyor, kareler"],
      "10 sn", "trend ses", "Kendine değerli anılar hediye et 🤍 Kendini şımartmayı hak eden birine gönder.", 1),
    K(16, "Dijital kamera devri geri döndü", "Dijital kamera", "eller",
      "Avuçta parmak kadar küçük kamera",
      "dijital kamera devri geri döndü ama cebe sığıyor",
      ["Avuçta kamera, yanında telefon (boy farkı)", "Kamera kot cebine giriyor", "Cepten çıkarıp flaşlı kare"],
      "8 sn", "2000'ler pop ritmi", "Dijital kamera devri geri döndü 📸 Senin de eskiden dijital kameran var mıydı?", 1),
    K(17, "Pikap yerine konsolla gelsem", "Retro el konsolu", "Taha",
      "Taha kapı eşiğinde, elinde konsol",
      "çocukluğumuzun oyunlarıyla gelsem sana?",
      ["Taha kapıda konsolla bekliyor", "Sude açıyor, gülümsüyor", "İkisi yan yana koltukta aynı ekranda oynuyor"],
      "10 sn", "romantik trend ses", "Birlikte oynayacağımız oyunlarla gelsem sana 🎮 Oyun partnerini etiketle.", 1),
    K(18, "Kim hayır diyebilir?", "8K kamera", "eller",
      "Kamera yavaşça dönüyor, ışık parlıyor",
      "kim böyle bir kameraya hayır diyebilir?",
      ["Kamera 360° dönüyor", "Ekranı açılıyor", "Tek bir 8K karenin yakınlaştırılmış detayı"],
      "7 sn", "trend ses", "Kim hayır diyebilir? 😍 Hayır diyemeyecek kişiyi etiketle.", 1),
    K(19, "Küçük kamera, büyük anılar", "Dijital kamera", "ikisi",
      "Avuçta minik kamera, arkada bulanık sokak",
      "küçücük ama biriktirdiği anılar kocaman",
      ["Minik kamera avuçta", "Gün boyu 4 farklı yerde kısa kareler", "Akşam ekranda karelere bakan ikisi"],
      "12 sn", "duygusal trend ses", "Küçücük bir kamera, kocaman anılar 🤍 Anı biriktirdiğin kişiyi etiketle.", 2),
    K(20, "Bu yaz anıları biz biriktiriyoruz", "Aksiyon kamerası", "ikisi",
      "Sahilde koşan çiftin aksiyon kamerası açısı",
      "bu yaz en güzel anıları biz biriktireceğiz ☀️",
      ["Kamera kafaya/bilekte, sahil koşusu", "Suya atlama", "Kum üstünde kameraya bakan ikisi"],
      "12 sn", "yaz trend sesi", "Bu yazın anı makinesi hazır ☀️ Yaz arkadaşını etiketle.", 2, "06-01"),
    K(21, "Kamera mı, aksesuar mı?", "MagSafe arka ekran", "Sude",
      "Telefonun arkasında parlayan küçük ekran, aksesuar gibi",
      "telefon kılıfı mı, kamera ekranı mı? ikisi de",
      ["Telefon arkasında ekran, aksesuar gibi görünüyor", "Ekran açılıyor: Sude'nin yüzü", "Arka kamerayla net selfie"],
      "8 sn", "trend ses", "Karar vermek zorunda değilsin 😌 Selfie kraliçesini etiketle.", 1),
    K(22, "Mikrofon sezonu başladı", "Kablosuz mikrofon", "Taha",
      "Taha ciddi yüzle mikrofonu yakaya takıyor",
      "mikrofonlu konuşma sezonumuz başlamıştır efenim",
      ["Mikrofon kutudan çıkıyor", "Yakaya takılıyor", "Taha abartılı spiker ses tonuyla tek cümle"],
      "7 sn", "konuşma (mikrofonla)", "Sezon açıldı 🎙️ Sesli mesajları hep rüzgârda atan arkadaşını etiketle.", 1),
    K(23, "Neden bayıldık?", "5K kamera", "Taha (konuşmalı)",
      "Taha kamerayı kameraya uzatıp 'neden bu kadar sevildi?' diyor",
      "bugünün konuğu: neden bayıldık?",
      ["Giriş sorusu", "Her özellik için 1 kısa gösterim", "Çekilmiş örnek karelerle kapanış"],
      "40 sn", "konuşma + hafif arka müzik", "Bugünün konuğu bu kamera 🎥 Sorusu olan yorumlara yazsın 👇", 2, tur="urun"),
    K(24, "Bazı anlar telefonda kalmamalı", "8K kamera", "Sude (konuşmalı)",
      "Telefon galerisi doluyor, Sude kamerayı alıyor",
      "bazı anlar telefonda kalmamalı",
      ["Galeri doluyor", "Her özellik için kısa gösterim", "Kapanış: çekilen en iyi kare"],
      "35 sn", "konuşma + hafif arka müzik", "Anılar en iyi kaliteyi hak eder ✨ Detaylar profilde.", 2, tur="urun"),
    K(25, "En güzel anılar en iyi kaliteyi hak eder", "8K kamera", "Taha (konuşmalı)",
      "Aynı karenin telefon ve 8K hali yan yana, 8K net",
      "en güzel anılar en iyi kaliteyi hak eder",
      ["Telefon vs 8K kare", "Özellikleri tek tek göster", "Kapanış: Taha kamerayı uzatır"],
      "45 sn", "konuşma", "Kalite farkını yorumlara yaz 👇", 2, tur="urun"),
    K(28, "Çocukluğuna götüren minik şey", "Retro el konsolu", "eller",
      "Konsolun minik ekranında bilinen bir oyunun ilk saniyesi",
      "minicik ama seni çocukluğuna götürebilir",
      ["Konsolun açılış sesi", "İlk oyun ekranı", "El oyunu oynuyor, arkada eski bir TV/halı"],
      "8 sn", "8-bit müzik", "Çocukluğa bilet 🎮 İlk oynadığın oyunu yorumlara yaz.", 1),
    K(30, "Telefon kamerasına mola", "Dijital kamera", "Sude (konuşmalı)",
      "Sude telefonu masaya ters çeviriyor",
      "telefon kamerasına biraz mola verme zamanı",
      ["Telefonu ters çevirme", "Kameranın özellikleri tek tek", "Kapanış: kameradan çekilmiş kareler"],
      "35 sn", "konuşma + hafif müzik", "Telefona mola, anılara yer 📸 Sorularını yorumlara yaz.", 2, tur="urun"),
    K(32, "Mutfak gereci değil, anı hediye et", "Dijital kamera", "Taha",
      "Taha elinde tencere, kafasını sallıyor 'hayır'",
      "tencere köşede durur, anılar kalbe dokunur",
      ["Taha elinde tencere: hayır", "Elinde kamera: evet", "Sude kamerayla mutlu"],
      "8 sn", "trend 'hayır/evet' sesi", "Hediyeni buldun 🎁 Ev hediyesi düşünen birine gönder.", 1),
    K(34, "Ailenin fotoğrafçısı kim?", "Dijital kamera", "ikisi",
      "Aile sofrasında herkes yerken biri fotoğraf çekiyor",
      "sizin ailenin her şeyi fotoğraflayan kişisi kim?",
      ["Sofrada biri sürekli çekiyor", "Herkes ona bakıyor", "O kişi kameranın ekranını gösteriyor"],
      "9 sn", "trend ses", "Ailendeki fotoğrafçıyı etiketle 📸", 1),
]


PRODUCTS = {
    "dijital": dict(ad="dijital kamera", sihir="flaşlı, grainli, 2000'ler tadında kareler", sahne="kafe masası", kim="Sude",
                    relatable="her ortamda herkesi çeken ama kimsenin onu çekmediği kişi", karsit="telefon kamerası",
                    yakin="kameranın ekranında flaşlı bir kare"),
    "8k": dict(ad="8K kamera", sihir="en küçük detayı bile net yakalaması", sahne="gün batımında sahil", kim="Taha",
               relatable="her anı en net haliyle saklamak isteyen kişi", karsit="telefon kamerası",
               yakin="karede uzaktaki bir detayın yakınlaştırılmış hali"),
    "5k": dict(ad="5K kamera", sihir="uzağı yakına getiren görüntü", sahne="balkon ya da sahil", kim="ikisi",
               relatable="konserde en uzaktan en net videoyu çeken arkadaş", karsit="telefon kamerası",
               yakin="kameranın ekranında net bir manzara"),
    "4k": dict(ad="4K kamera", sihir="vloga başlamak için gereken her şeyi tek cihazda toplaması", sahne="oda masası", kim="Taha",
               relatable="'vloga yarın başlıyorum' deyip hiç başlamayan kişi", karsit="telefonla vlog",
               yakin="kameranın ekranında kayıt düğmesi"),
    "aksiyon": dict(ad="aksiyon kamerası", sihir="her yere takılıp beklenmedik açılar yakalaması", sahne="bisiklet ya da araba", kim="Taha",
                    relatable="her tatilde bir maceraya atlayan kişi", karsit="elde tutulan telefon",
                    yakin="kaskın üstünden çekilmiş yol görüntüsü"),
    "magsafe": dict(ad="MagSafe arka ekran", sihir="arka kamerayla çekerken kendini görmek", sahne="ayna önü", kim="Sude",
                    relatable="tek bir selfie için 30 kare çeken kişi", karsit="ön kamera selfie",
                    yakin="telefonun arkasındaki küçük ekranda kendi yüzü"),
    "konsol": dict(ad="retro el konsolu", sihir="çocukluğun oyunlarının cebe sığması", sahne="koltuk", kim="Taha",
                   relatable="çocukluk oyunlarını hâlâ özleyen kişi", karsit="telefondaki oyun",
                   yakin="konsolun ekranında eski bir oyunun açılışı"),
    "mikrofon": dict(ad="kablosuz mikrofon", sihir="uzaktan bile tertemiz ses", sahne="rüzgârlı sahil", kim="Taha",
                     relatable="sesli mesajı hep rüzgârda atan arkadaş", karsit="telefonun kendi mikrofonu",
                     yakin="yakaya takılı minik mikrofon"),
}
URUN_ADI = {
    "dijital": "Dijital kamera", "8k": "8K kamera", "5k": "5K kamera", "4k": "4K kamera",
    "aksiyon": "Aksiyon kamerası", "magsafe": "MagSafe arka ekran", "konsol": "Retro el konsolu",
    "mikrofon": "Kablosuz mikrofon",
}
ALL = list(PRODUCTS)
CAMS = ["dijital", "8k", "5k", "4k", "aksiyon"]


def T(kalip, urunler, baslik, kim, ilk, ekran, cekim, sure, ses, aciklama, zorluk):
    return dict(kalip=kalip, urunler=urunler, baslik=baslik, kim=kim, ilk=ilk, ekran=ekran,
                cekim=cekim, sure=sure, ses=ses, aciklama=aciklama, zorluk=zorluk)


# {ad} {sihir} {sahne} {kim} {relatable} {karsit} {yakin} are filled per product.
TEMPLATES = [
    T("Sahiplenme POV'u", ALL, "Yeni gözdemiz: {ad}", "eller",
      "Avuçta {ad}, arkada bulanık oda ışıkları", "evin yeni bebeği geldi 🤍",
      ["{ad} avuçta yavaşça dönüyor", "{yakin}", "El ürünü göğsüne bastırıyor"],
      "6 sn", "tatlı trend ses", "Evin yeni bebeği 🤍 Senin de olsun ister miydin? 👇", 1),
    T("Sahiplenme POV'u", ALL, "Masamın en tatlı köşesi", "eller",
      "Üstten çekim: kahve, defter ve ortada {ad}", "masamın en sevdiğim köşesi",
      ["Üstten masa düzeni", "El {ad} ile oynuyor", "{yakin}"],
      "7 sn", "lo-fi trend ses", "Masa düzenimin yıldızı ✨ Senin masanda ne var? 👇", 1),
    T("Anı/duygu", ["dijital", "8k", "5k", "4k", "aksiyon", "magsafe"], "Bugünü {ad} hatırlasın", "{kim}",
      "Telefon ters çevrilip masaya bırakılıyor", "bugünü telefon değil, bu hatırlasın",
      ["Telefon ters çevrilir", "{sahne}: {ad} ile çekim", "{yakin}"],
      "12 sn", "duygusal trend ses", "Bazı anlar galeride kaybolmamalı 🤍 Anı biriktirdiğin kişiyi etiketle.", 2),
    T("Anı/duygu", ALL, "Bir günümüz {ad} ile", "ikisi",
      "Sabah kahvesi, {ad} masada", "bir günümüz, bir {ad} ile",
      ["Sabah: masada {ad}", "Öğlen: {sahne}", "Akşam: {yakin}", "Gece: ikisi ekrana bakıp gülüyor"],
      "15 sn", "hızlı kesmeli trend ses", "Bir günümüz 🤍 Seninle bir gün geçirmek istediğim kişiyi etiketle.", 2),
    T("Kutu içeriği", ALL, "Kutudan neler çıkıyor: {ad}", "eller",
      "Kapalı kutu, kapak yavaşça kalkıyor", "kutudan neler çıkıyor 👀",
      ["Kapak açılır", "Her parça tek tek 1 sn, üstünde tek kelime", "Son: {ad} tam hazır halde avuçta"],
      "12 sn", "ASMR açma sesleri", "Kutuda yok yok 📦 En çok hangisini sevdin? 👇", 1),
    T("Paylaşım tetikleyici", ALL, "Bunu ona gönder ({ad})", "eller",
      "{ad} hediye paketinde, kurdele çekiliyor", "bunu sana bunu alması gereken kişiye gönder 🤭",
      ["Kurdele çekilir", "{ad} çıkar", "{yakin}"],
      "7 sn", "tatlı trend ses", "Gönder, anlasın 🤭", 1),
    T("Paylaşım tetikleyici", ALL, "Sen beğen, o anlasın ({ad})", "eller",
      "Telefonda sepet ekranı, {ad} sepette", "sen sadece beğen, o anlayacak 😌",
      ["Sepet ekranı", "Parmak 'satın al'a gidiyor ama duruyor", "{ad} kutusu masada, kalp efekti"],
      "6 sn", "trend ses", "Sen beğen, o anlasın 😌", 1),
    T("Relatable", ALL, "Her grupta bir tane vardır ({ad})", "ikisi",
      "Arkadaş grubu gibi: biri hep farklı bir şey yapıyor", "her grupta bir tane vardır: {relatable}",
      ["Grup/çift sahnesi, biri öne çıkıyor", "O kişi {ad} ile yapacağını yapıyor", "Diğeri kameraya 'tam o' bakışı"],
      "9 sn", "trend ses", "Senin grubunda bu kim? Etiketle 👀", 1),
    T("Relatable", ALL, "Sevgilim {ad} aldıktan sonra", "ikisi",
      "Taha/Sude {ad} ile her şeyi çekiyor, diğeri bıkkın", "sevgilim {ad} aldıktan sonra:",
      ["Yemekte: çekiyor", "Yolda: çekiyor", "Sonunda diğeri de eline alıp çekmeye başlıyor"],
      "10 sn", "komik trend ses", "Sizin evde de böyle mi? 😂 Sevgilini etiketle.", 1),
    T("Trend etiketi", ALL, "Herkesin sorduğu o {ad}", "eller",
      "{ad} yakın çekim, üstte 'bu ne?' yorumları", "herkesin sorduğu o {ad} 👀",
      ["Yorum ekran görüntüsü", "{ad} elde", "{sihir}: tek çekimde göster"],
      "8 sn", "trend ses", "Sorduğunuz o ürün 👀 Merak eden birini etiketle.", 1),
    T("Trend etiketi", ALL, "2027'nin konuşulacak aleti", "eller",
      "Takvim yaprağı 2027'ye dönüyor, yanında {ad}", "2027'nin en çok konuşulacak aleti bu olabilir",
      ["Takvim/yılbaşı süsü", "{ad} kadraja giriyor", "{yakin}"],
      "7 sn", "trend ses", "Bu yıl bunu çok göreceksiniz 👀 Trendleri ilk yakalayan arkadaşını etiketle.", 1),
    T("Hediye sorusu", ALL, "'Ona ne alsam?' cevabı: {ad}", "Taha",
      "Taha telefonda 'ona ne alsam' yazıyor", "'ona ne alsam?' diyenlere cevap:",
      ["Arama ekranı", "Taha elindeki {ad} ile cevap veriyor", "Hediye anı / Sude'nin tepkisi"],
      "9 sn", "trend ses", "Hediye derdi bitti 🎁 Hediye arayan birine gönder.", 1),
    T("Hediye sorusu", ALL, "Bu sana hediye gelse?", "ikisi",
      "Göz kapatma, eller arasında kutu", "sana bu hediye gelse ne yapardın?",
      ["Gözler kapalı", "Kutu açılır: {ad}", "Tepkinin yavaş çekimi"],
      "10 sn", "sürpriz trend ses", "Sen ne yapardın? 👇 Hediyeyi alması gereken kişiyi etiketle.", 2),
    T("Nostalji", ["dijital", "konsol"], "2005'e ışınlandık", "ikisi",
      "Flaşlı, grainli bir kare kameranın/konsolun ekranında", "bundan bakınca 2005 yılındayız",
      ["Eski tarz kıyafet/mekân", "{ad} ile 2000'ler tadında anlar", "{yakin}"],
      "12 sn", "2000'ler pop şarkısı tarzı trend ses", "2005'e bilet 🥹 2000'lerin çocuklarını etiketle.", 2),
    T("Nostalji", ["dijital", "konsol", "aksiyon"], "Çocukluğum cebimde", "eller",
      "Eski bir çocukluk fotoğrafı, yanına {ad} konuyor", "çocukluğum cebime sığdı",
      ["Çocukluk fotoğrafı", "{ad} yanında", "{yakin}"],
      "8 sn", "nostaljik trend ses", "Çocukluğunu hatırlatan birini etiketle 🥹", 1),
    T("Ürünün çektikleri", CAMS + ["magsafe"], "Bugün çektiklerimiz", "eller",
      "{ad} ekranında ilk kare", "bugün bu {ad} ile çektiklerimiz",
      ["Ekranda kareler tek tek", "Her kare 1 sn", "Son kare: ikisinin birlikte karesi"],
      "10 sn", "yumuşak trend ses", "Hangi kare favorin? 1-5 yaz 👇", 1),
    T("Stok/aciliyet", ALL, "Link nerede diyenler ({ad})", "eller",
      "'link nerede?' yorumlarının ekran görüntüsü", "'link nerede?' diyenler, buyrun 🚨",
      ["Yorum ekran görüntüleri", "{ad} elde", "'stok bilgisi profilde' yazısı (stok bilgisini firmayla teyit et)"],
      "6 sn", "acil/alarm efektli trend ses", "Sorulara cevap 🚨 Sipariş için profildeki bağlantı.", 1),
    T("Mizah", ALL, "{ad} kutudan çıkınca", "eller + seslendirme",
      "Kutu aralanıyor, içeriden ışık", "{ad} kutudan çıkıp dünyayı ilk görünce:",
      ["Kutu aralanır", "Ürün POV'u: etrafa 'bakıyor' (yavaş pan)", "Komik iç ses: 'burası neresi?'"],
      "8 sn", "komik seslendirme", "Kutudan ilk çıkış 😂 Sence ilk ne dedi? 👇", 1),
    T("Mizah", ALL, "Ben vs o: {ad} kullanırken", "ikisi",
      "Ekran ikiye bölünmüş: Taha ve Sude", "{ad} kullanırken ben vs o:",
      ["Sol: biri profesyonel gibi kullanıyor", "Sağ: diğeri kendi bildiği gibi", "İkisi de sonucu gösterip gülüyor"],
      "10 sn", "komik trend ses", "Sen hangisisin? 😂 Partnerini etiketle.", 1),
    T("İkilik", ALL, "{karsit} vs {ad}", "{kim}",
      "Ekran ikiye bölünmüş: {karsit} | {ad}", "{karsit} vs bu:",
      ["Önce {karsit} ile aynı sahne", "Sonra {ad} ile", "Farkın en net olduğu an yan yana"],
      "8 sn", "geçişli trend ses", "Farkı gördünüz mü? 👇", 1),
    T("İkilik", ["dijital", "8k", "5k", "4k", "aksiyon", "magsafe", "mikrofon"], "Onun konsolu, benim {ad}", "ikisi",
      "Koltukta Taha konsolda, Sude yanında {ad} ile", "onun konsolu varsa benim de {ad} var",
      ["Taha oyunda", "Sude {ad} ile onu çekiyor", "Aletleri değiştiriyorlar"],
      "8 sn", "trend ses", "Adil paylaşım 🎮📸 Sevgiline gönder.", 1),
    T("ASMR", ALL, "ASMR: {ad}", "eller",
      "Sessiz, çok yakın çekim: kutu bandı kesiliyor", "sesi aç 🎧",
      ["Bant kesme", "Kapak, poşet hışırtısı", "{ad} düğme/kapak sesleri", "Son tık sesiyle açılış"],
      "12 sn", "yalnızca gerçek sesler", "Kulaklıkla izle 🎧", 1),
    T("Takipçi akımı", ALL, "Sizin çektikleriniz ({ad})", "Sude",
      "Sude kameraya {ad} gösteriyor", "senin çektiğini paylaşıyoruz 📲",
      ["Sude akımı anlatıyor (tek cümle)", "Örnek bir çekim: {yakin}", "Ekranda kupon yazısı"],
      "10 sn", "konuşma + trend ses", "Bizim ürünle çektiğini etiketle, en güzeline sürpriz kupon 🎁 (kuponu firmayla teyit et)", 1),
    T("Önce/sonra", ALL, "{ad} öncesi / sonrası", "{kim}",
      "Önce: {karsit} ile sıkıntılı sahne", "{ad} öncesi vs sonrası",
      ["Önce: sorunlu çekim", "El çırpma geçişi", "Sonra: {ad} ile aynı sahne"],
      "8 sn", "geçişli trend ses", "Fark ortada 😌 Buna ihtiyacı olan birini etiketle.", 1),
    T("Yarış", ALL, "Taha vs Sude: {ad} düellosu", "ikisi",
      "İkisi sırt sırta, ellerinde {ad}", "aynı yer, aynı {ad}: kim kazandı?",
      ["İkisi de 3 kare çekiyor", "Sonuçlar yan yana", "Ekranda 'yorumlarda oyla'"],
      "15 sn", "yarışma trend ses", "Kim kazandı? Taha mı Sude mi? 👇", 2),
    T("Tahmin oyunu", ALL, "Sence bu kaç TL? ({ad})", "ikisi",
      "Taha ürünü Sude'nin önüne koyuyor: {ad}", "sence bu {ad} kaç TL?",
      ["Sude tahmin ediyor", "Taha 'daha az/daha çok' işareti", "Cevap: 'profilde'"],
      "10 sn", "trend ses", "Tahminini yorumlara yaz 👇 Doğru bilen var mı?", 1),
]

URUN_TEMPLATES = [
    dict(baslik="Neden bayıldık: {ad}", kim="Taha (konuşmalı)",
         ilk="Taha elindeki {ad} ile kameraya yaklaşıp: 'Bu küçük şey neden bu kadar konuşuluyor?'",
         ekran="neden herkes bunu konuşuyor?",
         cekim=["İlk 3 sn: soruyla giriş", "Her özellik için 5-8 sn gösterim", "Örnek çekimler", "Kapanış cümlesi"],
         sure="45 sn", ses="konuşma + hafif arka müzik",
         aciklama="{ad} hakkında merak ettiklerinizi yorumlara yazın 👇 Detaylar profilde.", zorluk=2,
         kapanis="'Sen olsan ilk neyi çekerdin? Yorumlara yaz.'"),
    dict(baslik="{ad} hakkında 3 şey", kim="Sude (konuşmalı)",
         ilk="Sude üç parmağını gösteriyor: '{ad} hakkında bilmen gereken 3 şey'",
         ekran="bilmen gereken 3 şey 👇",
         cekim=["İlk 3 sn: üç parmak + ürün", "1., 2., 3. özellik ayrı ayrı gösterim", "Kapanış: ürün elde"],
         sure="35 sn", ses="konuşma + hafif arka müzik",
         aciklama="Kaydet, almadan önce lazım olur 📌 Sorularını yorumlara yaz.", zorluk=2,
         kapanis="'Kaydet, sonra lazım olur' deyip ürünü kameraya uzat."),
]


def fill(s, p):
    return s.format(**p)


def build():
    refs = parse_references()
    refs_by_no = {r["no"]: r for r in refs}
    ideas = parse_examples(refs_by_no) + REF_IDEAS
    for t in TEMPLATES:
        for key in t["urunler"]:
            p = PRODUCTS[key]
            ideas.append({
                "tur": "kisa", "baslik": fill(t["baslik"], p), "kalip": t["kalip"], "referans": None,
                "urun": URUN_ADI[key], "kim": fill(t["kim"], p), "ilk_2_saniye": fill(t["ilk"], p),
                "ekran_yazisi": fill(t["ekran"], p), "cekim": [fill(c, p) for c in t["cekim"]],
                "sure": t["sure"], "ses": t["ses"], "aciklama": fill(t["aciklama"], p),
                "zorluk": t["zorluk"], "kaynak": "sablon",
            })
    for t in URUN_TEMPLATES:
        for key, p in PRODUCTS.items():
            ideas.append({
                "tur": "urun", "baslik": fill(t["baslik"], p), "kalip": "Ürün özellik", "referans": None,
                "urun": URUN_ADI[key], "kim": t["kim"], "ilk_2_saniye": fill(t["ilk"], p),
                "ekran_yazisi": t["ekran"], "cekim": t["cekim"], "sure": t["sure"], "ses": t["ses"],
                "aciklama": fill(t["aciklama"], p), "zorluk": t["zorluk"], "ozellikler": [],
                "kapanis": t["kapanis"], "kaynak": "sablon",
            })
    for i, idea in enumerate(ideas, 1):
        idea["id"] = f"b{i:03d}"
        idea["urun_anahtar"] = urun_anahtarlari(idea["urun"])
        if idea["referans"]:
            idea["referans_url"] = refs_by_no[idea["referans"]]["url"]
    DATA.mkdir(exist_ok=True)
    (DATA / "referanslar.json").write_text(json.dumps(refs, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "bank.json").write_text(json.dumps(ideas, ensure_ascii=False, indent=1), encoding="utf-8")
    kisa = sum(1 for i in ideas if i["tur"] == "kisa")
    covered = sorted({i["referans"] for i in ideas if i["referans"]})
    print(f"bank: {len(ideas)} ideas ({kisa} short, {len(ideas) - kisa} product), references covered: {len(covered)}/40")


if __name__ == "__main__":
    build()
