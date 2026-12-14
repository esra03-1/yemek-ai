# Yemek AI · Tepsi fotoğrafından yemek tanıma ve fiyatlandırma

[![Canlı demoyu aç](https://img.shields.io/badge/Canl%C4%B1_demoyu_a%C3%A7-006B57?style=for-the-badge)](https://esra03-1.github.io/yemek-ai/)

[**Yemek AI’ı tarayıcıda dene →**](https://esra03-1.github.io/yemek-ai/) Kurulum gerekmiyor. **Örnek tepsiyle dene** düğmesine bas veya kendi fotoğrafını seç. İlk analizde yaklaşık 24 MB model ve çalışma dosyası indirilir. Fotoğraf cihazında işlenir. Ödeme adımı provadır ve para çekilmez.

Yemek AI, yemekhane ve self servis restoranlarda kasadaki görevlinin tepsiyi tek tek fiyatlandırmasını kolaylaştıran bir web uygulamasıdır. **YOLOv8n** fotoğraftaki yemekleri bulur. Uygulama her yemeği menü fiyatıyla eşleştirir ve görevlinin kontrol edebileceği bir hesap özeti oluşturur.

Aşağıdaki örnekte model tek fotoğrafta beş yemek buldu. Bulgur pilavı, et sote, mercimek çorbası, salata ve sütlaç için örnek menüdeki fiyatlar toplam **455 TL** tuttu.

![Analiz ekranında beş yemek renkli kutularla işaretlenmiş. Sağda güven puanları, fiyatlar ve 455 TL toplam yer alıyor.](docs/screenshots/analiz.png)

[Kurulum](#kurulum) · [Veri seti](#veri-seti) · [Model ve sonuçlar](#model-ve-sonuçlar) · [Ödeme provası](#ödeme-provası)

## Demo nasıl çalışır?

1. **Tepsiyi seç.** JPG veya PNG fotoğrafı yükle ya da **Örnek tepsiyle dene** düğmesine bas. Hazır örnek, veri setindeki yemek fotoğraflarından oluşturulmuş bir kolajdır.
2. **Tahminleri kontrol et.** Canlı demoda model tarayıcıda, yerel sürümde Flask sunucusunda çalışır. Model her yemek için konum, sınıf ve güven puanı üretir. **Orijinali göster** düğmesiyle kutuları gizleyip tahminleri fotoğrafla karşılaştırabilirsin.
3. **Hesabı incele.** Uygulama her tespiti bir porsiyon sayar ve örnek menüdeki birim fiyatları toplar. Tüm fotoğraflar fiyatlandırılabildiğinde ödeme adımı açılır.

| Fotoğraf seçimi | Sipariş kontrolü |
| --- | --- |
| ![Fotoğraf yükleme alanı ve hazır örnek tepsi](docs/screenshots/tepsi.png) | ![Kalem kalem fiyatlar ve kart bilgisi istemeyen prova ekranı](docs/screenshots/odeme.png) |

## Kurulum

Tarayıcıdaki [canlı demo](https://esra03-1.github.io/yemek-ai/) YOLOv8n modelinin ONNX sürümünü ve sabit örnek fiyatları kullanır. Flask, SQLite ve PayTR test akışını kendi bilgisayarında çalıştırmak için aşağıdaki adımları izle.

Python 3.13 ile Windows üzerinde test edildi. [Eğitilmiş model](model/best.pt) ve [örnek tepsi](test_images/generated_tabldot_test.jpg) projeye dahildir. Demoyu çalıştırmak için eğitim verilerini indirmen gerekmez.

Proje klasöründe PowerShell aç ve ilk kurulumda şu komutları çalıştır.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe database.py
.\.venv\Scripts\python.exe -m flask --app webapp run --host 127.0.0.1 --port 5056
```

PowerShell penceresini açık tut. Terminalde `Running on http://127.0.0.1:5056` yazdığında aynı bilgisayarda tarayıcının adres çubuğuna `http://127.0.0.1:5056/` yaz ve **Örnek tepsiyle dene** seçeneğine tıkla. Bu adres yalnızca uygulama kendi bilgisayarında çalışırken açılır.

Sonraki açılışlarda yalnızca son komutu çalıştırman yeterlidir. [database.py](database.py) her çalıştığında menü fiyatlarını örnek değerlere sıfırlar.

## Veri seti

Kaynak, Roboflow Universe üzerindeki [Yemek_Tanima v1](https://universe.roboflow.com/esras-workspace-7ck4u/yemek_tanima-echrl/dataset/1) veri setidir. 12 Mayıs 2026 tarihli YOLOv8 dışa aktarımında **5.588 görsel ve 43 sınıf** bulunur. Kaynak veri setinin lisansı [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) olarak belirtilmiştir.

Yemekhane menüsüne uygun 10 sınıf seçilerek `turkish_food_10` alt kümesi oluşturuldu. Hazırlık sırasında sınıf adlarındaki yazım farklılıkları giderildi, seçilen etiketler yeniden numaralandırıldı ve hedef yemekleri içermeyen görseller elendi.

| Bölüm | Görsel | Etiketli yemek kutusu |
| --- | ---: | ---: |
| Eğitim | 828 | 833 |
| Doğrulama | 299 | 300 |
| Test | 218 | 218 |
| **Toplam** | **1.345** | **1.351** |

| Grup | Modelin tanıdığı yemekler |
| --- | --- |
| Çorbalar | Mercimek çorbası, tarhana çorbası, şehriye çorbası |
| Ana yemekler | Et sote, patlıcan kebabı, biber dolması |
| Yan yemekler | Bulgur pilavı, makarna, salata |
| Tatlı | Sütlaç |

## Model ve sonuçlar

Eğitimde başlangıç ağırlığı olarak Ultralytics YOLOv8n (`yolov8n.pt`) kullanıldı. Model, CPU üzerinde 320 × 320 piksel görüntülerle, her adımda iki görsel işleyerek 20 eğitim turu tamamladı. [Web uygulaması](webapp.py) bu eğitimde seçilen `best.pt` dosyasını yükler. Analiz sırasında görüntü boyutu 640, güven eşiği 0,18 ve üst üste binen kutuları elemek için IoU eşiği 0,45 olarak ayarlanmıştır.

| Değerlendirme | Kesinlik | Duyarlılık | mAP50 | mAP50–95 |
| --- | ---: | ---: | ---: | ---: |
| [Son eğitim turunda doğrulama](docs/training.csv) · 299 görsel | 0,658 | 0,731 | 0,765 | 0,569 |
| [Seçilen modelle bağımsız test](docs/test_metrics.json) · 218 görsel | 0,619 | 0,701 | 0,743 | 0,540 |

Her iki değerlendirmede de görüntü boyutu 320 olarak ayarlandı. mAP50, tahmin kutusu ile etiketli kutu arasındaki IoU en az 0,50 olduğunda sınıfların ortalama hassasiyetini özetler. mAP50–95 aynı ölçümü daha sıkı örtüşme eşiklerinde de değerlendirir. Bu metrikler yemek tespitini ölçer. Tüm tepsinin doğru fiyatlandırılma oranı ayrıca ölçülmelidir.

**Kullanım sınırları.** Görsellerin çoğunda tek yemek bulunuyor. Gerçek tepsilerde birbirine değen tabaklar, farklı ışık koşulları ve benzer çorbalar tahminleri zorlaştırabilir. Örnek tepside mercimek çorbasının güven puanı %44,7 iken salatanınki %98,6. Bu yüzden kasada özellikle düşük güvenli tahminleri kontrol etmek gerekir. Prototip ağırlık veya porsiyon hacmi ölçmez.

## Ödeme provası

Varsayılan prova modunda kart bilgisi istenmez ve para çekilmez. [Ödeme modülü](checkout.py) ayrıca PayTR iFrame test akışını destekler. Yerel testlerde PayTR yanıtları taklit edildi. Gerçek mağaza bağlantısı henüz doğrulanmadı.

<details>
<summary>PayTR test ortamını yapılandırma</summary>

Uygulamayı başlatmadan önce aşağıdaki ortam değişkenlerini tanımla. Gizli anahtarları kaynak koduna veya Git deposuna ekleme.

| Değişken | Kullanımı |
| --- | --- |
| `PAYTR_MERCHANT_ID` | Mağaza numarası |
| `PAYTR_MERCHANT_KEY`, `PAYTR_MERCHANT_SALT` | PayTR imza bilgileri |
| `PAYTR_PUBLIC_URL` | Test sunucusunun dışarıdan erişilebilen HTTPS kök adresi |
| `PAYTR_TEST_IP` | Yerel testte müşterinin dış IP adresi |

PayTR panelindeki bildirim adresi için HTTPS kök adresine `/paytr/callback` ekle. Uygulama tek çekim ve `test_mode=1` kullanır. Ödeme sonucu, sunucuya gelen imzalı bildirim ve sipariş tutarı doğrulandıktan sonra kaydedilir.

[PayTR iFrame belgeleri](https://dev.paytr.com/iframe-api/iframe-api-1-adim) · [Bildirim doğrulaması](https://dev.paytr.com/iframe-api/iframe-api-2-adim)

</details>

## Testler

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_checkout
```

[Uygulama testleri](test_checkout.py) örnek tepsinin toplamını, prova akışını ve hatalı ya da tekrarlanan ödeme bildirimlerini kontrol eder. Yüklenen fotoğraflar `uploads/` klasöründe, siparişler `orders.db` dosyasında yerel olarak tutulur. Bu dosyalar Git kapsamı dışındadır.

**Geliştirici** · [Esra Gögebakan](https://github.com/esra03-1)
