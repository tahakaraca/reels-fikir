# Reels Fikir Uygulaması: Kullanım

Her sabah (varsayılan **08:30** civarı, Türkiye saati) telefonuna bildirim gelir: o günün **5 kısa Reels fikri**, pazartesi günleri ek olarak **1 ürün özellik videosu** fikri.
Bildirime dokununca fikir sayfası açılır. Bilgisayarının açık olması gerekmez.

## Fikir sayfası
- **👍 Çekelim**: fikri beğendin. Bu tarzdaki fikirler daha sık gelir, fikir "Çekilecekler" sekmesine eklenir.
- **👎 Ele**: fikri beğenmedin. Benzer fikirler bir daha gelmez. Yanlışlıkla bastıysan "↩ Geri al".
- **🎬 Çekildi**: videoyu çektin. Üstteki aylık sayaç bir artar (hedef: ayda 20 kısa + 5 ürün videosu).
- **kopyala**: ekran yazısını ya da Instagram açıklamasını kopyalar.
- **▶ Referans video**: fikrin uyarlandığı Rose and Roses videosunu Instagram'da açar.
- Oyların uygulamaya ulaşması 20 dakika kadar sürebilir. Ertesi sabahın fikirleri oylarına göre üretilir.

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

## Hemen yeni fikir almak
Depoda üstteki **Actions** sekmesi → soldan **Gunluk fikir** → sağdaki **Run workflow** → "Bugünün fikirlerini şimdi (yeniden) üret" kutusunu işaretle → yeşil **Run workflow**. 1–2 dakika içinde bildirim gelir.

## Uygulamayı durdurmak / yeniden başlatmak
- Durdurmak: **Actions** → **Gunluk fikir** → sağ üstte **…** (üç nokta) → **Disable workflow**.
- Yeniden başlatmak: aynı yerde **Enable workflow**.
- Telefondan bildirimi susturmak için ntfy uygulamasında konuya uzun basıp sessize alabilirsin.

## Bilmen gerekenler
- **Gizlilik**: Depo ve fikir sayfası herkese açıktır (ücretsiz kalması için). Bağlantıyı bilmeyen bulamaz, arama motorlarına kapalıdır, ama bağlantıyı kime verirsen o da görür. İçinde yalnızca fikirler ve "Taha/Sude" isimleri var; gizli bilgi koyma.
- **Bildirim konusu**: ntfy'deki konu adını bilen herkes bildirimleri görebilir. Konu adı uzun ve rastgele; kimseyle paylaşma.
- **Gemini (yapay zekâ)**: Ücretsiz sürüm kullanılıyor. Google ücretsiz sürümde gönderilen metni ürünlerini geliştirmek için kullanabilir; gönderilen şey yalnızca ürün listesi ve fikir başlıkları.
- **Yapay zekâ çalışmazsa** (kota biterse, anahtar silinirse) fikirler 269 fikirlik yedek bankadan gelir; sayfada "yedek fikir bankasından" yazar. Hiçbir gün boş geçmez.
- Gemini anahtarını değiştirmek: depoda **Settings** → **Secrets and variables** → **Actions** → **GEMINI_API_KEY** → kalem simgesi → yeni anahtarı yapıştır → **Update secret**.
