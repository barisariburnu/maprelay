# MapRelay

[English](README.md) · **Türkçe**

MapRelay, bölgesel OpenStreetMap verilerini **mevcut bir GeoServer sunucusunda** yayımlanabilecek taşınabilir paketlere dönüştüren, MIT lisanslı ve yalnızca Docker ile çalışan bağımsız bir uygulamadır. PBF verisini içe aktarır, haritayı önizler, paletinizi düzenler, bölge seçer ve Shapefile verileriyle SLD stillerini indirirsiniz. Kurumsal GeoServer bu dosyaları kendi üzerinde yayımlar; kaynak uygulamaya veya PostGIS veritabanına bağlanmaz.

MapRelay'in sunucusu, osm2pgsql Flex veri modeli, stil üreticisi ve varsayılan paletleri bu proje için yazılmıştır. İlk fikre esin veren lisanssız uygulamanın sunucu kodu, SQL'leri veya temaları bu projede bulunmaz. Ayrıntılar: [kaynak ve lisans bildirimleri](THIRD_PARTY_NOTICES.md).

## İçindekiler

- [Özellikler](#özellikler)
- [Mimari](#mimari)
- [Gereksinimler](#gereksinimler)
- [Hızlı başlangıç](#hızlı-başlangıç)
- [GeoServer üzerinde yayınlama](#geoserver-üzerinde-yayınlama)
- [Yapılandırma](#yapılandırma)
- [Kalıcı veriler](#kalıcı-veriler)
- [Güncelleme ve yedekleme](#güncelleme-ve-yedekleme)
- [Geliştirme ve testler](#geliştirme-ve-testler)
- [API](#api)
- [Sınırlar ve sorun giderme](#sınırlar-ve-sorun-giderme)
- [Lisans ve katkı](#lisans-ve-katkı)

## Özellikler

- Projeye ait osm2pgsql Flex yapılandırmasıyla bölgesel OSM PBF içe aktarımı.
- EPSG:3857 geometrileri, PostGIS mekânsal indeksleri ve istek anında üretilen vektör tile'lar.
- MapLibre harita önizlemesi, Midnight/Paper paletleri ve kalıcı tema düzenleyicisi.
- Bölge ve katman seçimi, arka planda export oluşturma ve ZIP indirme.
- UTF-8 Shapefile dosyaları, SLD 1.0 stilleri, palet, manifest, SHA-256 doğrulamaları ve yayınlama kılavuzu.
- Mevcut GeoServer'da yeni bir workspace altında Docker aracılığıyla yayınlama.
- Hedef sunucunun yalnızca kendisine yüklenen dosyalardan bağımsız WMS sunması.
- Docker içinde birim/API, tarayıcı ve isteğe bağlı gerçek WMS testleri.

## Mimari

```text
Geofabrik / OSM PBF
        │
        ▼
 tools konteyneri → osm2pgsql Flex → bağımsız PostGIS
                                         │
                                  app konteyneri
                                  ├── harita önizlemesi
                                  ├── kalıcı tema düzenleyicisi
                                  └── bölgesel yayın ZIP'i
                                              │ dosya aktarımı
                                              ▼
                                     publish konteyneri
                                              │ GeoServer REST
                                              ▼
                                  mevcut kurumsal GeoServer
                                  Shapefile + SLD + katman grubu
                                              │
                                              ▼
                                          WMS istemcileri
```

Varsayılan kurulumda yalnızca uygulama ve kaynak PostGIS bulunur. Yerel GeoServer servisi test içindir ve isteğe bağlıdır. Export oluşturmak için yeni bir GeoServer kurmanız gerekmez.

## Gereksinimler

- Linux konteynerleri çalıştıran Docker Engine veya Docker Desktop.
- Profil, build target ve sağlık bağımlılıklarını destekleyen Docker Compose v2 (`docker compose`).
- İlk imaj oluşturma ve veri indirme sırasında internet erişimi. İmajlar, bölgesel veri ve fontlar hazır olduğunda temel harita/export akışı yerel çalışır.
- İlk şehir ölçeğindeki deneme için Docker'a yaklaşık 4 GB RAM ve 10 GB boş disk ayırabilirsiniz. Bunlar başlangıç tahminidir; büyük PBF dosyaları daha fazla kaynak gerektirir. İçe aktarmadan önce bölgesel kesit hazırlayın.
- Operatör arayüzü için tarayıcı. Yayınlama için kurumsal GeoServer'a ağ erişimi ve dosya yükleme yetkisi.

**Ana bilgisayara Python, Node.js, PostgreSQL, osm2pgsql veya GDAL kurmanız gerekmez.** Aşağıdaki çalıştırma ve test komutları Docker kullanır.

## Hızlı başlangıç

### 1. Yapılandırmayı hazırlayın

Depoyu indirin/klonlayın ve kök dizininde terminal açın. Editörünüz veya dosya yöneticinizle `.env.example` dosyasının `.env` adlı kopyasını oluşturun. Uzun ve rastgele bir `DB_PASSWORD` belirleyin; `DATA_BOUNDS` değerini kullanacağınız bölgeye göre düzenleyin.

Docker ile parola üretmek için:

```sh
docker run --rm python:3.12-slim-bookworm python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Varsayılan arayüz adresi `http://127.0.0.1:8099` olur. `APP_PORT` değişirse `PUBLIC_URL` değerini de tarayıcıdan erişilen aynı adrese göre değiştirin. Gerçek `.env` dosyasını Git'e eklemeyin.

### 2. Veritabanını başlatın ve veri aracını oluşturun

```sh
docker compose up -d database
docker compose build tools
```

Veritabanı, Compose'un özel ağında çalışır; ana bilgisayara bir veritabanı portu açılmaz. Konteynerler veritabanına `database` adıyla bağlanır. `DB_HOST` yerine localhost kullanmayın.

### 3. Bölgesel PBF verisini hazırlayın

Elinizdeki bir şehir/bölge PBF dosyasını `data/` dizinine koyun veya araç konteyneriyle indirin. Geofabrik Türkiye örneği:

```sh
docker compose run --rm tools python pipeline/download.py https://download.geofabrik.de/europe/turkey-latest.osm.pbf /data/turkey.osm.pbf
```

İndirme aracı mevcut dosyanın üzerine yazmaz ve SHA-256 özetini gösterir. Güvenilir bir kaynaktan aldığınız beklenen özet varsa `--sha256 OZET` ekleyebilirsiniz. Sadece özeti hesaplamak, güvenilir bir değerle karşılaştırmadıkça kaynağı doğrulamış olmaz.

Bursa için küçük bir kesit hazırlayın:

```sh
docker compose run --rm tools osmium extract -b 28.95,40.10,29.20,40.30 /data/turkey.osm.pbf -o /data/bursa.osm.pbf
```

Koordinat sırası WGS84 cinsinden **batı, güney, doğu, kuzey** şeklindedir. Tam yolların alınması nedeniyle bazı geometriler kesit sınırını aşabilir; export sırasında seçilen dikdörtgene tekrar kırpılır.

### 4. İçe aktarın ve uygulamayı açın

```sh
docker compose run --rm tools python pipeline/import_osm.py /data/bursa.osm.pbf
docker compose up --build -d app
```

[MapRelay'i açın](http://127.0.0.1:8099/). Örnekteki bölge, `.env.example` sınırlarıyla eşleşir. Başka bir bölge kullanıyorsanız uygulamayı başlatmadan önce `DATA_BOUNDS` değerini değiştirin.

İçe aktarım, `maprelay` şemasında sekiz tablo oluşturur: `landcover`, `water`, `waterways`, `buildings`, `roads`, `railways`, `places`, `poi`. Geometriler doğrudan EPSG:3857 olarak saklanır. Harici kıyı/Natural Earth tabloları, eski materialized view'ler veya ikinci bir SQL kurulum adımı gerekmez.

Veri içe aktarılmadan açılan uygulamada kullanılabilir katman sayısı sıfır olabilir. İçe aktarımı tamamlayıp sayfayı yenileyin.

### 5. Yayın paketi oluşturun

1. Bir palet seçin; özelleştirmek için **Theme studio** bölümünü açıp kaydedin.
2. Export sınırlarını girin veya **Use current map view** düğmesine basın.
3. Katmanları seçip **Create GeoServer package** düğmesine basın.
4. İşlem tamamlandığında ZIP dosyasını indirin.

Pakette katman ZIP'leri, SLD stilleri, `palette.json`, `manifest.json`, yazılım lisansı, yayınlama kılavuzu, yükleme aracı, Dockerfile ve bağımsız Compose dosyası bulunur. Kurum parolaları ve canlı kaynak veritabanı bağlantısı pakete girmez.

Aynı kalıcı paletlerle komut satırından export:

```sh
docker compose run --rm tools python tools/export_geoserver.py --theme midnight --bbox 28.95 40.10 29.20 40.30
```

Komut `/exports/EXPORT_ID.zip` yolunu gösterir. Dosyayı ana bilgisayara kopyalayın:

```sh
docker compose cp app:/exports/EXPORT_ID.zip ./publication.zip
```

## GeoServer üzerinde yayınlama

### Çıkarılmış paketten yayınlama

ZIP'i Docker kurulu ve kurumsal GeoServer'a erişebilen bir bilgisayara taşıyıp çıkarın. Çıkarılan klasörde terminal açın:

```sh
docker compose build publish
docker compose run --rm publish --url https://maps.example.org/geoserver --workspace bursa_20260905 --username publisher --dry-run
docker compose run --rm publish --url https://maps.example.org/geoserver --workspace bursa_20260905 --username publisher
```

İlk çalıştırma dosyaları, özetleri ve katman sırasını ağa bağlanmadan doğrular. İkinci çalıştırmada parola gizli olarak sorulur. İlk imaj oluşturma için internet veya önceden yüklenmiş uygun imaj gerekir. Hedef GeoServer, standart Shapefile ve SLD desteğini kullanır; bu akışta ek veri eklentisi veya PostGIS bağlantısı kurulmaz.

Araç **yeni bir workspace** açar, katmanları yükler, stilleri atar ve sıralı bir katman grubu oluşturur. WMS GetCapabilities ve GetMap adreslerini gösterir. Capabilities adresini QGIS'e veya kurumsal harita istemcinize ekleyip grubu seçin. İstemci haritasında OpenStreetMap atfını gösterin.

Var olan workspace üzerine yazılmaz. Güncellemede tarihli yeni bir workspace kullanın; doğruladıktan sonra istemcileri yeni yayına yönlendirin. Yarım kalan yükleme yeni workspace'te kısmi kaynaklar bırakabilir; yönetici temizliği öncesinde bunları inceleyin. Araç eski yayınları silmez.

Uzak bağlantılarda HTTPS kullanın. Kurumsal özel sertifika otoritesi varsa yayınlama imajına bu CA'yı güvenilir olarak ekleyin; TLS doğrulamasını kapatmayın. REST yüklemesine izin verilmiyorsa paketteki `PUBLISHING.md` dosyasının elle Shapefile/SLD yayınlama adımlarını uygulayın.

### Kaynak depodan yayınlama

`.env` içinde `BUNDLE_DIRECTORY` değerini çıkarılmış paket dizinine ayarlayın:

```sh
docker compose build publish
docker compose run --rm publish --url https://maps.example.org/geoserver --workspace bursa_20260905 --username publisher --dry-run
```

Bu servis kaynak uygulamadan/veritabanından bağımsızdır; yalnızca belirtilen paketi bağlar ve kaynak parolalarını devralmaz.

## Yapılandırma

| Değişken | Varsayılan | İşlev |
|---|---|---|
| `DB_PASSWORD` | Zorunlu | Kaynak PostGIS parolası |
| `BIND_ADDRESS` | `127.0.0.1` | Operatör arayüzünün ana bilgisayardaki dinleme adresi |
| `APP_PORT` | `8099` | Arayüz portu |
| `PUBLIC_URL` | `http://127.0.0.1:8099` | Tarayıcının eriştiği tile/font kök adresi |
| `DATA_BOUNDS` | `[28.95,40.10,29.20,40.30]` | Başlangıç harita/export sınırları |
| `OSM_SCHEMA` | `maprelay` | Küçük harfli, bağımsız kaynak şeması |
| `ADMIN_ENABLED` | `1` | Palet değişikliklerini açar/kapatır |
| `EXPORT_ENABLED` | `1` | Export ve indirme API'sini açar/kapatır |
| `EXPORT_MAX_FEATURES` | `500000` | Paket başına toplam kayıt sınırı |
| `QUERY_TIMEOUT_MS` | `20000` | MVT sorgu süresi; export sorgularının ayrı 300 saniye sınırı vardır |
| `GEOSERVER_PORT` | `8089` | İsteğe bağlı test GeoServer portu |
| `GEOSERVER_PASSWORD` | Örnek değer değiştirilmeli | Test GeoServer parolası; kurum hesabı değildir |
| `BUNDLE_DIRECTORY` | `./bundle` | Yayınlama servisine bağlanan çıkarılmış paket dizini |

Gizli değerleri yazdırmadan yapılandırmayı doğrulamak için `docker compose config --quiet` kullanın. `docker compose config` veya konteyner ortam değişkenlerinin tam çıktısını paylaşmayın.

## Kalıcı veriler

| Volume / dizin | İçerik |
|---|---|
| `database_data` | İçe aktarılan OSM ve kaynak veritabanı |
| `theme_data` | `themes.json` ve operatörün palet değişiklikleri |
| `tile_cache` | MVT önbelleği |
| `export_data` | Tamamlanan yayın ZIP'leri |
| `geoserver_data` | İsteğe bağlı test sunucusunun verileri/stilleri |
| `./data` | PBF girişleri ve araç çıktıları; Git dışında |
| `./test-results` | Test çıktıları; Git dışında |

Normal yeniden başlatma ve imaj güncelleme volume'ları korur. Varsayılan temalar yalnızca boş tema alanına ilk açılışta kopyalanır. Arayüzdeki değişiklikler Git dosyalarını değil kalıcı durumu günceller; çalışma imajındaki uygulama dosyaları salt okunurdur.

Aynı anda bir export çalışır. İş durumu uygulama belleğinde tutulur; yeniden başlatmada veya 20 yeni işten sonra sona erer. ZIP'ler volume'da kalır ve `docker compose cp` ile alınabilir. Eski ZIP ve önbellek dosyaları için saklama politikanızı uygulayın; önbellek süresi dolması disk kotası oluşturmaz. Bellek içi iş sistemi değiştirilmeden uygulamayı birden fazla worker'a ölçeklemeyin.

## Güncelleme ve yedekleme

Veri değiştirmeden önce uygulamayı durdurun, kaynak veritabanını yedekleyin ve yeni PBF'i içe aktarın:

```sh
docker compose stop app
docker compose exec database pg_dump -U maprelay -d maprelay -Fc -f /tmp/maprelay.dump
docker compose cp database:/tmp/maprelay.dump ./maprelay.dump
docker compose run --rm tools python pipeline/import_osm.py /data/new-region.osm.pbf --replace
docker compose up -d app
```

`--replace`, MapRelay kaynak tablolarının yeniden oluşturulmasını açıkça ister. İçe aktarım atomik bir veri sürümü geçişi değildir; başarısız aktarımda uygulama kapalıyken yeniden deneme veya geri yükleme gerekir. Başarılı aktarım yerel tile önbelleğini geçersiz kılar. İstemci/proxy önbellekleri kendi süreleri dolana kadar eski tile tutabilir. Mevcut export paketleri ve hedef WMS yayınları kendiliğinden güncellenmez.

Tema yedeği için `docker compose cp app:/state/themes.json ./themes-backup.json` kullanın. Gerekli ZIP'leri de benzer şekilde kopyalayın. Uygulama kapalıyken temel veritabanı geri yükleme örneği:

```sh
docker compose cp ./maprelay.dump database:/tmp/maprelay.dump
docker compose exec database pg_restore -U maprelay -d maprelay --clean --if-exists /tmp/maprelay.dump
```

Yedeği doğrulayıp yalnızca amaçlanan bağımsız veritabanına geri yükleyin. Yedek stratejisine güvenmeden önce ayrı bir Compose projesinde kurtarmayı deneyin. `docker compose down` konteynerleri/ağı kaldırır, named volume'ları korur. `--volumes` eklemek proje verilerini de siler; normal yeniden başlatmada kullanmayın.

Kod güncellemesi sonrasında:

```sh
docker compose up --build -d app
```

## Geliştirme ve testler

```sh
docker compose build test
docker compose run --rm test
docker compose run --rm test ruff check server geoserver pipeline tools tests
```

Birim/API testleri için çalışan veritabanı gerekmez. Testler sınır doğrulaması, UTF-8 alanlar, sayısal sınırlar, dosya özetleri, mevcut workspace'e yazmayı reddetme, tema kalıcılığı ve geçersiz paletleri kapsar.

Tarayıcı testi için veri içe aktarılmış ve uygulama sağlıklı olmalıdır:

```sh
docker compose run --rm --build browser-test
```

Test, Playwright konteynerindeki Chromium'u kullanır; gerçekten çizilmiş harita öğelerini, export/indirmeyi, tema düzenleyicisini ve mobil taşmayı kontrol eder. Uygulamanın ağ alanını paylaşır ve varsayılan `PUBLIC_URL=http://127.0.0.1:8099` ayarını hedefler. Özel alan adı kullanıyorsanız ad çözümlemesini veya test ortamını uyarlayın.

İsteğe bağlı bağımsız WMS testi:

```sh
docker compose --profile wms-test up -d geoserver
docker compose logs geoserver
docker compose run --rm test python tools/verify_publication.py --url http://geoserver:8080/geoserver
docker compose run --rm test python tools/verify-wms-axis.py
```

GeoServer'ın açılışı tamamlandıktan sonra testi çalıştırın. Test yeni bir `qa_*` workspace açar ve capabilities, harita görseli, paket kontrollerini üretir. Test workspace'leri kalıcıdır; gereksiz olanları test sunucusunun yönetim arayüzünden kaldırın. GitHub Actions için birim/lint iş akışı `.github/workflows/ci.yml` dosyasında hazırdır. Bu dosyanın varlığı, uzak CI'ın çalıştırıldığı anlamına gelmez.

## API

| Uç nokta | İşlev |
|---|---|
| `GET /health` | Kaynak veritabanına erişim |
| `GET /themes` | Kullanılabilir paletler |
| `GET /styles/{key}.json` | Üretilmiş MapLibre stili |
| `GET /tile/{z}/{x}/{y}.pbf` | 0–16 zoom aralığında MVT |
| `GET /admin/data` | Tema düzenleyicisinin durumu |
| `PUT /admin/theme/{key}` | Doğrulanmış paleti kaydetme |
| `POST /admin/default/{key}` | Varsayılan paleti değiştirme |
| `DELETE /admin/theme/{key}` | Varsayılan olmayan paleti silme |
| `GET /exports/options` | Kullanılabilir katmanlar ve sınırlar |
| `POST /exports` | `theme`, `bbox`, `layers` ile export başlatma |
| `GET /exports/{id}` | İş durumu ve manifest |
| `GET /exports/{id}/download` | Tamamlanmış paketi indirme |

Etkileşimli OpenAPI belgesi `/docs` adresindedir.

## Sınırlar ve sorun giderme

- **Bölgesel kullanım:** paket başına varsayılan 500.000 kayıt sınırı vardır; Shapefile parçaları 1,8 GB'a yaklaşınca işlem durur. Büyük alanları bölün. Dünya ölçeğinde performans iddiası, rotalama, arama servisi veya otomatik OSM replikasyonu sunulmaz.
- **Temel OSM içeriği:** sekiz katman `pipeline/osm.lua` ile sınıflandırılır. Kıyıdan üretilen okyanus/kara maskeleri ve küresel ülke bağlamı dahil değildir. Dünya genelinde ticari altlığın birebir karşılığı değildir.
- **Görünüm:** SLD ve MapLibre aynı paleti kullanır, çizim kuralları farklıdır. Font ölçüleri, etiket yerleşimi, yol kenarları ve ölçek eşikleri farklı görünebilir. Kurumsal istemcileri yönlendirmeden önce WMS'yi inceleyin.
- **Kodlama:** UTF-8 adlar korunur; 254 baytı aşan metinler veya alan sınırını aşan sayılar kesilmek yerine hata üretir. DBF uyumluluğu için sondaki boşluk/null dolgusu normalleştirilir.
- **Fontlar:** yerel Noto glyph'leri Latin/Türkçe ve noktalama karakterlerini kapsar. Başka alfabeler ek font aralıkları gerektirir. Hedef WMS, önizleme fontlarından bağımsız GeoServer SansSerif fontunu kullanır.
- **Boş harita:** içe aktarımı, `DATA_BOUNDS`, mevcut katmanları ve `PUBLIC_URL` değerini kontrol edin. Binalar/POI gibi katmanlar yakınlaştırınca görünür.
- **Sağlıksız uygulama:** `docker compose logs app database` çıktısına bakın. Veritabanı volume'u oluşturulmadan önce `.env` hazırlanmış olmalıdır. Sonradan `DB_PASSWORD` değiştirmek mevcut PostgreSQL parolasını değiştirmez; uygun parola değiştirme işlemi yapın.
- **Başarısız export:** daha küçük alan deneyin; bildirilen sınırı veya uygulama loglarındaki geometri/sorgu hatasını kontrol edin. Export tutarlı ve salt okunur snapshot kullanır; kaynak veri aktarılırken uygulamayı durdurun.
- **Boş WMS:** grup/katman adını, ölçeği ve `BGCOLOR` parametresini kontrol edin. WMS 1.1.1 EPSG:4326 boylam/enlem, 1.3.0 EPSG:4326 enlem/boylam sırası kullanır.
- **Güvenlik:** yerleşik giriş sistemi yoktur. Operatör arayüzünü localhost'ta tutun veya kimlik doğrulamalı TLS proxy arkasında rol kısıtlarıyla yayımlayın. PostGIS varsayılan olarak özel ağdadır. [SECURITY.md](SECURITY.md) dosyasını okuyun.

## Lisans ve katkı

MapRelay uygulama kodu MIT lisanslıdır: [LICENSE](LICENSE). OSM verisi ODbL kapsamındadır ve atıf gerektirir. MapLibre ve Noto fontlarının kendi lisansları geçerlidir: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Veri dosyaları ve parolalar açık kaynak depoya dahil edilmez.

Katkı süreci [CONTRIBUTING.md](CONTRIBUTING.md) dosyasındadır. Proje yayımlanmaya hazır bir kaynak deposu olarak düzenlenmiştir; kodu indirmek kendi başına uzak depo veya kurumsal yayın oluşturmaz.

Birincil kaynaklar: [osm2pgsql Flex kılavuzu](https://osm2pgsql.org/doc/manual-v1.html), [GeoServer REST veri kaynakları](https://docs.geoserver.org/stable/en/user/rest/stores/), [OpenStreetMap telif bilgisi](https://www.openstreetmap.org/copyright).
