"""Gündem için derlenmiş gerçek haber ve duyuru özetleri (Eylül-Aralık 2026, fon tasfiyeleri).

Metinler kaynakların kısa özetidir (birebir alıntı değildir); her kaydın kaynağı ve linki vardır.
Yeni haberleri Veri yönetimi > "KAP / haber kaydı ekle" bölümünden ekleyebilirsin.
Derleme tarihi: 8 Aralık 2026 (Dünya Varlık / AAL kayıtları 16 Aralık 2026'da eklendi).
"""
import db

ITEMS = [
    # (tarih, fon_kodu, tür, kaynak, başlık, özet, link, bağlantı düzeyi)
    ("2026-12-04 08:20", None, "haber", "Nefes",
     "SPK, Yapı Kredi Portföy'ün bir fonunun tasfiyesini onayladı",
     "SPK'nın haftalık bülteninde Yapı Kredi Portföy Temmuz 2026 Serbest (Döviz-Pound) Fon'un tasfiye başvurusu "
     "olumlu karşılandı. Aynı bültende sekiz yeni yatırım fonunun ihracına da izin verildi. Bu, şirketin kendi "
     "talebiyle yapılan olağan bir tasfiyedir; Eylül'deki olağanüstü tasfiyelerden farklıdır.",
     "https://www.nefes.com.tr/spk-yapi-kredinin-bir-fonunu-tasfiye-edecek-168709", "dolayli"),
    ("2026-12-01 22:44", None, "haber", "NTV (SPK duyurusu)",
     "Kapatılan 26 fon yeniden alım-satıma açıldı",
     "SPK'ya göre A1 Capital, Bulls ve Pardus portföy şirketlerinin kurduğu 26 fon 30 Kasım itibarıyla TEFAS'ta "
     "yeniden işleme açıldı ve iade işlemlerinde aksaklık yaşanmadı. Kapalı diğer fonlar kademeli açılacak. SPK, "
     "tasfiyedeki fonların yatırımcılarının kendi durumunu görebileceği bir Yatırımcı Bilgi Merkezi hazırlıyor.",
     "https://www.ntv.com.tr/ntvpara/spk-26-fonu-yeniden-alim-ve-satim-islemlerine-acti-1753506", "dolayli"),
    ("2026-11-13 16:37", None, "haber", "NTV",
     "Tasfiyedeki fonlarda ikinci ara ödeme yapıldı",
     "Fon Koordinasyon Kurulu'nun açıklamasına göre 30 Ekim'de başlayan ve 13 Kasım'da devam eden ara ödemelerle "
     "119 fondaki yaklaşık 445 bin yatırımcıya toplam 161 milyar TL civarında ödeme yapıldı; bunların yaklaşık "
     "333 bini net yatırım tutarının tamamını geri aldı.",
     "https://www.ntv.com.tr/ntvpara/galeri-fonlarda-ikinci-ara-odemeler-yapiliyor-1750746", "dolayli"),
    ("2026-11-04 12:00", "TP2", "haber", "Milli Gazete",
     "Takasbank: TP2 fonuna borç verilmedi",
     "Takasbank, tasfiyedeki TP2 fonuna borç verildiği ve hisse teminatı karşılığında zarar oluştuğu yönündeki "
     "iddiaları reddetti; fonun Takasbank Para Piyasası'ndan borçlanmadığını açıkladı.",
     "https://www.milligazete.com.tr/tera-portfoy-tp2-fonunda-son-durum-ne-tasfiye-basladi-mi-odemeler-ne-zaman-takasbank-ne-acikladi",
     "dogrudan"),
    ("2026-10-30 09:00", None, "haber", "NTV",
     "Fon tasfiyesinde ilk ara ödemeler başladı",
     "Olağanüstü tasfiyedeki fonlarda 1 milyon TL'ye kadar ilk ara ödemeler İş Bankası ve Ziraat Bankası "
     "aracılığıyla başladı. Fon varlıkları satıldıkça yeni ödemeler yapılacak; tam ödeme alamayan küçük "
     "yatırımcılara öncelik veriliyor.",
     "https://www.ntv.com.tr/ntvpara/fon-tasfiyesinde-ara-odemeler-bugun-basliyor-1748569", "dolayli"),
    ("2026-10-27 18:00", None, "resmi", "SPK basın duyurusu",
     "Tasfiye ve ara ödemelerin kuralları belirlendi (7596 sayılı Kanun)",
     "7596 sayılı Kanun ve SPK'nın 76/1903 sayılı kararıyla tasfiyedeki fonların ödeme kuralları açıklandı: Tera "
     "fonlarını İş Bankası, Pusula ve Atlas fonlarını Ziraat Bankası tasfiye ediyor. Ara ödeme, yatırımcının net "
     "yatırım tutarı ile 1 milyon TL'den düşük olanı kadar; unvanında 'para piyasası' geçen fonlara öncelik "
     "veriliyor. Ara ödemede paylar iade edilmiyor, nihai ödemede ediliyor.",
     "https://spk.gov.tr/duyurular/basin-duyurulari/2026/basin-duyurusu_27102026", "dolayli"),
    ("2026-10-27 18:05", "TP2", "resmi", "SPK basın duyurusu",
     "TP2: ara ödemelerde para piyasası fonu olarak öncelikli",
     "SPK'nın 27 Ekim kararına göre TP2'nin tasfiyesini Türkiye İş Bankası yürütüyor. Unvanında 'para piyasası' "
     "geçtiği için TP2 ara ödemelerde öncelikli fonlar arasında; ödeme, net yatırım tutarı ve 1 milyon TL sınırına "
     "tabi.",
     "https://spk.gov.tr/duyurular/basin-duyurulari/2026/basin-duyurusu_27102026", "dogrudan"),
    ("2026-09-22 12:00", "TP2", "haber", "Haber Kenti",
     "Tasfiye süresi 3 aydan 6 aya uzatıldı",
     "TP2 dahil altı Tera fonu tasfiye kapsamında ve süreci İş Bankası yürütüyor. SPK tasfiye için öngörülen süreyi "
     "3 aydan 6 aya çıkardı.",
     "https://www.haberkenti.com/tera-portfoyde-son-durum-tp2-dahil-6-fonda-yeni-karar-yatirimci-parasini-ne-zaman-alacak",
     "dogrudan"),
    ("2026-09-20 12:00", "TP2", "haber", "Haber Kenti",
     "TP2'de ödemeler tasfiye yoluyla yapılacak",
     "Tasfiyede fonun varlıkları nakde çevrilip borç ve alacakları belirlenecek, ödemeler pay oranına göre "
     "yapılacak. Bu nedenle hesapta görülen son TP2 değeri kesin ödenecek tutar olarak düşünülmemeli.",
     "https://www.haberkenti.com/tera-tp2-fonunda-paralar-nasil-odenecek-spk-sureci-acikladi-is-bankasi-devreye-girdi",
     "dogrudan"),
    ("2026-09-17 10:00", "TP2", "haber", "Yatırımcı.AI",
     "TP2 tasfiye listesinde; alım ve iade yapılamıyor",
     "SPK'nın 17 Eylül 2026 tarihli bülteniyle TP2'nin tasfiyesine karar verildi. Fonda alım ve iade talimatı "
     "gerçekleşmiyor; son resmî fiyat 2,243343 TL (16 Eylül 2026).",
     "https://yatirimci.ai/fon/yatirim-fonlari/tp2", "dogrudan"),
    ("2026-09-16 18:00", "TP2", "haber", "Fonoloji",
     "Tera Portföy, TP2 ve THF iadelerinde temerrüt bildirdi",
     "Tera Portföy, 16 Eylül 2026'da TP2 ve THF fonlarının katılma payı iade ödemelerinde temerrüt oluştuğunu "
     "KAP'ta açıkladı. Ertesi gün SPK tasfiye kararı aldı.",
     "https://fonoloji.com/spk-tasfiye", "dogrudan"),
    # --- Aralık 2026 eki: Dünya Varlık Yönetim temerrüdü (fon fiyatlarına yansıyan karşılıklar) ---
    ("2026-11-11 18:00", None, "haber", "KAP bildirimleri (Fintables derlemesi)",
     "Dünya Varlık Yönetim kupon ödemelerini yapamadı; birçok fon karşılık ayırdı",
     "Dünya Varlık Yönetim A.Ş., 11 Kasım 2026'da vadesi gelen tahvil ve finansman bonosu kupon ödemelerini "
     "gerçekleştiremediğini KAP'ta duyurdu. TSPB'nin karşılık yönergesi gereği bu şirketin borçlanma araçlarını "
     "taşıyan para piyasası ve serbest fonlar, bu varlıklar için %100'e varan karşılık ayırdı; değer kaybı fon "
     "fiyatlarına yansıdı.",
     "https://fintables.com/borsa-haber-akisi/ff53936a-1e00-4b65-b987-ed19645a4364/rop-genel-aciklama", "dolayli"),
    ("2026-11-12 09:18", "AAL", "resmi", "KAP · Ata Portföy",
     "AAL: Dünya Varlık borçlanma araçları için %100 karşılık ayrıldı",
     "Dünya Varlık Yönetim A.Ş.'nin 11 Kasım 2026 tarihli kupon ödemesini yapamaması üzerine Ata Portföy, AAL "
     "fonunun portföyündeki bu şirkete ait iki borçlanma aracı (TRFDVYS22713 ve TRFDVYS32712, toplam 20 milyon TL "
     "nominal) için %100 karşılık ayırdı. Karşılık, fonun 12 Kasım 2026 tarihli birim pay fiyatına yansıtıldı.",
     "https://www.kap.org.tr/tr/Bildirim/1697442", "dogrudan"),
]


def load():
    """Arşivi bir kez yükler (aynı kayıt iki kez eklenmez)."""
    if db.get_setting("haber_arsivi") == "v2":
        return 0
    n = 0
    for i, (date, code, st, src, title, content, url, lvl) in enumerate(ITEMS):
        if db.q("SELECT 1 FROM items WHERE external_id=?", (f"arsiv:{i}",), one=True):
            continue
        db.run("""INSERT INTO items(fund_code,source_type,source_name,title,content,url,published_at,link_level,
                  external_id,is_demo) VALUES(?,?,?,?,?,?,?,?,?,0)""",
               (code, st, src, title, content, url, date, lvl, f"arsiv:{i}"))
        n += 1
    db.set_setting("haber_arsivi", "v2")
    db.log("GÜNDEM", f"Haber arşivinden {n} kayıt eklendi")
    return n
