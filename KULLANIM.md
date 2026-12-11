# Reels Fikir Uygulaması: Kullanım

Her sabah (varsayılan **08:30** civarı, Türkiye saati) telefonuna bildirim gelir: o günün **5 kısa Reels fikri**, pazartesi günleri ek olarak **1 ürün özellik videosu** fikri.
Bildirime dokununca fikir sayfası açılır. Bilgisayarının açık olması gerekmez.

## Fikir sayfası
- **👍 Çekelim**: fikri beğendin. Bu tarzdaki fikirler daha sık gelir, fikir "Çekilecekler" sekmesine eklenir.
- **💬 Bu fikir hakkında sor / detaylandır**: o fikre özel bir sohbet sayfası açar. Anlamadığın yeri, nasıl çekeceğinizi ya da fikri nasıl daha iyi yapabileceğinizi sor; yapay zekâ fikri ve ürünleri bilerek birkaç saniyede cevap verir. Sohbet o cihazda saklanır (telefondaki sohbet iPad'de görünmez). Günlük ücretsiz kota dolarsa ertesi gün yine çalışır.
- **👎 Ele**: fikri beğenmedin. Benzer fikirler bir daha gelmez. Fikir listeden kalkar ve **Elenen** sekmesine gider; orada sadece başlıklar görünür, başlığa dokununca ayrıntısı açılır. Yanlışlıkla elediysen o sayfada "↩ Geri al"a bas.
- **🎬 Çekildi**: videoyu çektin. Üstteki aylık sayaç bir artar (hedef: ayda 20 kısa + 5 ürün videosu).
- **kopyala**: ekran yazısını ya da Instagram açıklamasını kopyalar.
- **▶ Referans video**: fikrin uyarlandığı Rose and Roses videosunu Instagram'da açar.
- Oyların uygulamaya ulaşması 5–15 dakika sürebilir. Ertesi sabahın fikirleri oylarına göre üretilir.

## Yeni ürün eklemek
1. github.com'a gir, sağ üstten kendi hesabına gir, **reels-fikir** deposunu aç.
2. Dosya listesinde **urunler.txt**'ye tıkla.
3. Sağ üstteki **kalem simgesine** (✏️, "Edit this file") tıkla.
4. En alta yeni satır ekle. Biçim: `Ürün adı | özellik 1, özellik 2, özellik 3`
   Örnek: `Mini projektör | duvara 100 inç görüntü, pilli, telefondan yansıtma`
5. Sağ üstteki yeşil **Commit changes…** düğmesine, açılan pencerede yine **Commit changes**'a bas.
Satışı biten ürünün satırının başına `#` koy; o ürün için fikir gelmez.
İpucu: Özellikleri kutudan/siteden doğru yaz. Ürün videosu fikirleri bu özellikleri kullanır.

## Bildirim saatini değiştirmek
1. Depoda **ayarlar.json** dosyasını aç, kalem simgesine bas.
2. `"bildirim_saati": "08:30"` satırındaki saati değiştir (ör. `"07:45"`). Tırnaklara dokunma.
3. **Commit changes** ile kaydet.
GitHub'ın zamanlayıcısı bazen gecikir, bildirim belirlenen saatten 10–30 dk sonra gelebilir.

Aynı dosyadan şunlar da değişir:
- `gunluk_kisa_fikir`: günde kaç kısa fikir (5)
- `urun_videosu_gunu`: ürün videosu fikrinin geldiği gün (pazartesi, salı, …)
- `aylik_hedef_kisa` / `aylik_hedef_urun`: sayfadaki aylık hedefler
- `ilk_etap_referans`: `true` iken en çok izlenen 40 referans video sırayla uyarlanır; bitince kendiliğinden normale döner. Hemen kapatmak için `false` yap.
- `ozel_gunler`: kendi özel günlerini ekle (bayram tarihlerini her yıl kontrol et).

## Fikirleri beğenmedim, yeni fikir istiyorum / bir videoyu uyarlatmak istiyorum
Fikir sayfasında en üstteki **✨ Yeni fikir iste** kutusuna dokun:
- **Ne istiyorsun?** kutusuna isteğini yaz (ör. "mikrofonla komik fikirler", "yağmurlu havada çekilecek bir şey"). Boş bırakırsan bugünkülerden farklı taze fikirler gelir.
- Gördüğün bir videoyu uyarlatmak için **Video bağlantısı** kutusuna linkini yapıştır. Instagram videoların içini çoğu zaman göstermez; bu yüzden **videoda ne olduğunu bir cümleyle yaz**, fikir çok daha isabetli olur.
- Kaç fikir ve türünü (Kısa Reels / Ürün videosu) seç, **Gönder**'e bas.
- **5–15 dakika** içinde "✨ İsteğin hazır" bildirimi gelir; yeni fikirler sayfada "İsteğinle gelenler" başlığı altında görünür.
- Android'de Instagram/TikTok'ta bir videonun **Paylaş** menüsünden "Reels Fikir" uygulamasını seçersen bağlantı kutuya kendiliğinden yazılır (sayfayı ana ekrana eklediysen).
- Günde en fazla 6 istek (ayarlar.json'daki `gunluk_istek_limiti`).

## Bugünün fikirlerini baştan üretmek
Depoda üstteki **Actions** sekmesi → soldan **Gunluk fikir** → sağdaki **Run workflow** → "Bugünün fikirlerini şimdi (yeniden) üret" kutusunu işaretle → yeşil **Run workflow**. 1–2 dakika içinde bildirim gelir.

## Uygulamayı durdurmak / yeniden başlatmak
- Durdurmak: **Actions** → **Gunluk fikir** → sağ üstte **…** (üç nokta) → **Disable workflow**.
- Yeniden başlatmak: aynı yerde **Enable workflow**.
- Telefondan bildirimi susturmak için ntfy uygulamasında konuya uzun basıp sessize alabilirsin.

## Uyarı bildirimleri
- Bir şey ters giderse sabahki bildirimin başlığında **⚠️ … (uyarı var)** yazar, mesajın altında da sebebi yazar. Örneğin "Gemini günlük ücretsiz kotası doldu", "Groq anahtarı geçersiz". Fikirler yine gelir; yapay zekâ çalışmazsa yedek bankadan gelir. Uyarılar fikir sayfasında da sarı kutuda görünür.
- Uygulamanın kendisi bozulursa ayrıca **"⚠️ Reels fikir uygulaması hata verdi"** bildirimi gelir. Bildirime dokununca GitHub'daki hata sayfası açılır; o bağlantıyı Claude'a gösterebilirsin.
- Kota uyarıları genelde ertesi gün kendiliğinden düzelir. "Anahtar geçersiz" uyarısında yeni anahtar alıp GitHub'a eklemek gerekir (aşağıda).

## Gündem araması (Groq)
Her sabah Groq adlı ücretsiz bir yapay zekâ internette Türkiye'deki Reels/TikTok akımlarını ve gündemi arar. Bulduklarını fikir sayfasında **📈 Bu haftanın gündemi** başlığı altında görürsün:
- **🔥** işaretli maddelerin kaynağı bulunmuştur (yanındaki "kaynak ↗" ile açabilirsin). **doğrulanmamış** yazanlar yapay zekânın tahminidir; ilham olarak kullan.
- Bir maddeden fikir üretildiyse altında **→ Fikir: …** bağlantısı olur, dokununca o fikre gider. Fikre dönüşmemiş maddede **✨ Fikre çevir**'e basarsan 5–15 dk içinde o maddeden 1 çekime hazır fikir gelir.
- Gündemden gelen fikirlerde **📈 gündemden** etiketi vardır.
- **Gündem yoğun günler:** Kaynağı bulunan güçlü akım sayısı 5 ve üstündeyse o gün 10 fikir gelir (8'i gündem ağırlıklı yapay zekâdan, 2'si hazır fikir bankasından); bildirimde "🔥 Gündem yoğun" yazar. Sayılar ayarlar.json'daki `yogun_gun_…` satırlarından değişir.
- Bu adım çalışmazsa fikirler yine gelir, sadece gündemsiz olur.

## Diğer cihazlar (iPad, MacBook, Sude'nin iPhone'u)
Bildirim ve oylar ortaktır: kim hangi cihazdan 👍 / 👎 / 🎬 basarsa herkesin sayfasında görünür (5–15 dk içinde).
- **iPhone / iPad:** App Store'dan **ntfy** kur → aç, bildirim iznine **İzin Ver** → sağ üst **+** → bildirim konusunu yaz (bilgisayardaki `GIZLI_BILDIRIM_KONUSU.txt` dosyasında) → **Subscribe**. Sayfayı ana ekrana eklemek için Safari'de sayfayı aç → **paylaş** (yukarı oklu kare) → **Ana Ekrana Ekle** → **Ekle**.
- **MacBook:** ntfy'nin Mac uygulaması yok; tarayıcıdan kullanılır. Safari ya da Chrome'da **ntfy.sh/app** aç → **Subscribe to topic** → konuyu yaz → **Subscribe** → bildirim izni sorunca **İzin Ver**. Fikir sayfasını Dock'a eklemek için Safari'de sayfayı aç → üst menüde **Dosya → Dock'a Ekle**.
- Konu adını Sude'ye yüz yüze ya da AirDrop ile ver; herkese açık bir yere yazma.

## Bilmen gerekenler
- **Gizlilik**: Depo ve fikir sayfası herkese açıktır (ücretsiz kalması için). Bağlantıyı bilmeyen bulamaz, arama motorlarına kapalıdır, ama bağlantıyı kime verirsen o da görür. İçinde yalnızca fikirler ve "Taha/Sude" isimleri var; gizli bilgi koyma.
- **Bildirim konusu**: ntfy'deki konu adını bilen herkes bildirimleri görebilir. Konu adı uzun ve rastgele; kimseyle paylaşma.
- **Gemini (yapay zekâ)**: Ücretsiz sürüm kullanılıyor. Google ücretsiz sürümde gönderilen metni ürünlerini geliştirmek için kullanabilir; gönderilen şey yalnızca ürün listesi ve fikir başlıkları.
- **Yapay zekâ çalışmazsa** (kota biterse, anahtar silinirse) fikirler 269 fikirlik yedek bankadan gelir; sayfada "yedek fikir bankasından" yazar. Hiçbir gün boş geçmez.
- Gemini ya da Groq anahtarını değiştirmek: depoda **Settings** → **Secrets and variables** → **Actions** → **GEMINI_API_KEY** (ya da **GROQ_API_KEY**) → kalem simgesi → yeni anahtarı yapıştır → **Update secret**. Gemini anahtarı aistudio.google.com/apikey, Groq anahtarı console.groq.com/keys adresinden alınır.
