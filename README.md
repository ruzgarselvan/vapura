# Vapura

**Vapura kaç dakika kaldı?** İstanbul'da vapur saatlerine bakmayı tek ekrana indiren küçük bir web uygulaması.

Canlı: **https://vapura.ruzgarselvan.workers.dev**

![Vapura: Karaköy'den Kadıköy'e bir sonraki vapura geri sayım](public/share.png)

## Ne yapar

- **Geri sayım:** Nereden ve nereye gideceğini seçersin. Bir sonraki vapura saniye saniye geri sayar; kalkış, varış, yolculuk süresi ve işletme yazar.
- **Yürüyerek yetişir misin:** Konum izni verirsen en yakın iskeleyi seçer, yürüme süreni hesaplar. Yetişeceksen en geç kaçta çıkman gerektiğini, yetişemeyeceksen yetişebileceğin ilk vapuru söyler.
- **Sıklık, ilk ve son vapur:** Vapurların kaç dakikada bir kalktığını, günün ilk ve son vapurunu gösterir. Gün bittiyse yarının ilk vapurunu verir.
- **Sıradaki seferler:** Hangi işletmenin, kaçta, ne kadar sürede gittiği. Birden fazla işletme varsa süzebilirsin.
- **Paylaşılabilir güzergâh:** Seçim adreste durur, örneğin [`#karakoy-kadikoy`](https://vapura.ruzgarselvan.workers.dev/#karakoy-kadikoy) ya da [`#uskudar-eminonu`](https://vapura.ruzgarselvan.workers.dev/#uskudar-eminonu).

Saatler her zaman İstanbul saatine göre hesaplanır. Hafta içi, cumartesi ve pazar/resmi tatil tarifeleri ayrı tutulur; gece yarısını geçen seferler doğru güne düşer.

## İskeleler ve işletmeler

Eminönü, Sirkeci, Karaköy, Kabataş, Beşiktaş, Ortaköy, Bebek, Üsküdar, Kadıköy, Moda, Bostancı, Kınalıada, Burgazada, Heybeliada, Büyükada.

| İşletme | Kapsam |
|---|---|
| [Şehir Hatları](https://sehirhatlari.istanbul/tr/seferler/ic-hatlar) | Bu iskelelere uğrayan tüm iç hatlar, durak durak |
| [Dentur Avrasya](https://www.denturavrasya.com/tr-TR/hatlarimiz) | Beşiktaş–Kadıköy, Üsküdar–Kabataş, Üsküdar–Beşiktaş, Adalar turizm seferi |
| [Turyol](https://www.turyol.com/Home/Tarifeler) | Karaköy, Eminönü, Üsküdar ve Kadıköy arası |
| [Mavi Marmara](https://mavimarmara.net/tarifeler) | Bostancı–Adalar |

Tarifeler 17.12.2026 tarihinde, 2026–2027 kış tarifesinden bir kez alındı. Anlık iptaller için işletmenin sitesine bak.

### "~" işaretli saatler tahmindir

- Turyol, Mavi Marmara ve Şehir Hatları'nın karşılıklı hatları (Kadıköy–Beşiktaş gibi) yalnızca kalkış saati veriyor; varış, tipik yolculuk süresinden hesaplandı.
- Dentur Üsküdar–Kabataş ve Üsküdar–Beşiktaş saat listesi değil sefer aralığı veriyor ("10 dk'da bir", "sürekli"). Kalkışlar o aralıkla üretildi; Üsküdar–Beşiktaş için aralık yazmadığından 15 dk varsayıldı.
- Resmi tatillerde pazar tarifesi uygulanır; dini bayram tarihleri yaklaşıktır.

## Yapı

```
public/              yayınlanan site (Cloudflare Workers statik varlıkları)
  index.html         geri sayım (uygulamanın kendisi)
  hatlar/            popüler hatlar tablosu        ┐
  hat/<a>-<b>/       hat başına saatler ve SSS     ├ build_seo.py üretir
  sss/               sık sorulan sorular           ┘
  app.js             geri sayım, yürüme süresi, liste (bağımlılık yok)
  style.css
  data/seferler.json iskeleler, seferler, sıklık bantları
  llms.txt, robots.txt, sitemap.xml, share.png
scripts/
  parse_sehirhatlari.py  Şehir Hatları hat sayfalarını ham JSON'a çevirir
  build_data.py          ham veriyi public/data/seferler.json'a çevirir
  build_seo.py           hat sayfaları, hatlar, SSS, JSON-LD, llms.txt, robots, sitemap
data/raw/            işletmelerden alınan ham tarifeler
```

Framework yok, derleme adımı yok: düz HTML, CSS ve JavaScript.

## Yerelde çalıştırma

```bash
python3 -m http.server 8765 --directory public
```

Sonra http://localhost:8765 adresini aç. (`fetch` kullandığı için dosyayı doğrudan açmak çalışmaz.)

## Tarifeyi yenilemek

1. Şehir Hatları hat sayfalarını bir klasöre indir ve ayrıştır:
   ```bash
   python3 scripts/parse_sehirhatlari.py <indirilen-sayfalar> data/raw/sehirhatlari.json
   ```
2. Turyol ve Mavi Marmara saatlerini `data/raw/turyol.json` ve `data/raw/mavimarmara.json` içinde güncelle. Dentur saatleri `scripts/build_data.py` içinde elle yazılı.
3. Veriyi ve SEO içeriğini üret:
   ```bash
   python3 scripts/build_data.py && python3 scripts/build_seo.py
   ```

Başka iskele eklemek için `scripts/build_data.py` içindeki `KEEP` kümesine iskelenin anahtarını yaz (ham veride Boğaz, Haliç, Pendik ve Tuzla hatları da var).

## Yayınlama

```bash
npx wrangler deploy
```

`wrangler.jsonc` yalnızca `public/` klasörünü yayınlar.

## SEO

- Başlık, açıklama, canonical, Open Graph ve Twitter etiketleri, paylaşım görseli.
- Ana sayfada `WebApplication` ve `WebSite` yapılandırılmış verisi.
- Tek sayfa değil: [`/hatlar/`](https://vapura.ruzgarselvan.workers.dev/hatlar/), 28 hat sayfası (örneğin [`/hat/karakoy-kadikoy/`](https://vapura.ruzgarselvan.workers.dev/hat/karakoy-kadikoy/)) ve [`/sss/`](https://vapura.ruzgarselvan.workers.dev/sss/). Hepsi JavaScript olmadan okunan statik HTML; hafta içi, cumartesi ve pazar saatleri, sıklık ve soru-cevaplar içerir.
- Her sayfada `BreadcrumbList`, hat ve SSS sayfalarında `FAQPage`, hatlar sayfasında `ItemList` yapılandırılmış verisi.
- Yapay zekâ arama ve asistanları için [`llms.txt`](https://vapura.ruzgarselvan.workers.dev/llms.txt); `robots.txt` bu botlara açıkça izin verir.

## Lisans

Kod MIT lisanslıdır. Tarifeler ilgili işletmelerindir ve yalnızca bilgi amaçlı gösterilir.
