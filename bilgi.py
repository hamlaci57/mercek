"""Mercek AI - genel fon bilgisi (ansiklopedi) katmanı.

"En riskli fon türü nedir?", "Fon nasıl alınır?" gibi belirli bir fona bağlı olmayan soruları
yanıtlar. Yanıtlar elle yazılmış, kaynağı belli genel bilgilerdir (SPK risk ölçeği, TEFAS işleyişi).
Al/sat önerisi ve getiri tahmini içermez. Mümkün olduğunda kullanıcının kendi fonlarından
gerçek verilerle (risk değeri, getiri) örnek gösterilir.
"""
import db
import fon_profili

TR_MAP = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")


def norm(s):
    return (s or "").translate(TR_MAP).lower()


# Fon türlerinin tipik risk aralıkları (SPK 1–7 ölçeği). Kesin değer her fonun izahnamesinde ve KAP'ta yazar.
RISK_TABLE = [
    ("Para piyasası fonları", 1, 2, "Kısa vadeli, faize dayalı araçlar. Dalgalanması en düşük grup."),
    ("Kısa vadeli borçlanma araçları fonları", 1, 3, "Vadesi kısa tahvil ve bonolar."),
    ("Borçlanma araçları (tahvil-bono) fonları", 2, 4, "Faiz değişince fiyatı oynar; vade uzadıkça risk artar."),
    ("Katılım fonları (kira sertifikası, sukuk)", 2, 4, "Faizsiz araçlar; içeriğe göre risk değişir."),
    ("Eurobond / döviz fonları", 3, 5, "Döviz kurundaki değişimden doğrudan etkilenir."),
    ("Karma ve değişken fonlar", 3, 6, "Hisse, tahvil, altın karışımı; yöneticinin tercihine göre değişir."),
    ("Fon sepeti fonları", 3, 6, "Başka fonlara yatırım yapar; risk içindeki fonlara bağlıdır."),
    ("Altın ve kıymetli maden fonları", 4, 6, "Ons altın ve dolar/TL kuruyla birlikte dalgalanır."),
    ("Serbest fonlar", 3, 7, "Daha esnek kurallar; çoğu yalnızca nitelikli yatırımcıya açıktır."),
    ("Yabancı hisse senedi fonları", 5, 7, "Hem yabancı borsa hem kur riski taşır."),
    ("Hisse senedi (yoğun) fonları", 6, 7, "Borsa İstanbul hisseleri. Dalgalanması en yüksek grup."),
]

TOPICS = [
    {
        "id": "risk_turleri",
        "keys": ["en riskli", "en risksiz", "en az riskli", "en düşük riskli", "en yüksek riskli", "en güvenli",
                 "en güvenilir", "riskli fon", "güvenli fon", "risksiz fon", "düşük riskli", "yüksek riskli",
                 "risk sıralama", "riskine göre", "daha riskli", "daha güvenli", "daha az riskli", "riskli mi", "güvenli mi", "hangi fon riskli", "hangi fon güvenli", "fon türü risk",
                 "fon türlerinin risk"],
        "title": "Fon türleri risk sırasına göre",
        "text": [
            "Türkiye'de her yatırım fonunun SPK ölçeğine göre 1 ile 7 arasında bir risk değeri vardır. Bu değer, fon "
            "fiyatının geçmişte ne kadar dalgalandığına göre hesaplanır: 1 en sakin, 7 en hareketli fonları gösterir.",
            "Genel olarak <b>en riskli fon türü hisse senedi yoğun fonlardır</b> (çoğunlukla 6–7), onları yabancı hisse "
            "fonları ve bazı serbest fonlar izler. <b>Riski en düşük tür ise para piyasası fonlarıdır</b> (çoğunlukla "
            "1–2). Aşağıdaki tablo tipik aralıkları gösteriyor.",
            "Düşük risk 'risksiz' demek değildir: 2026'da bazı para piyasası fonları da tasfiye edildi. Yüksek risk de "
            "'kötü fon' demek değildir; yalnızca fiyatın kısa vadede daha çok inip çıkabileceğini söyler.",
        ],
        "risk_table": True,
        "my_risk": True,
    },
    {
        "id": "risk_degeri",
        "keys": ["risk değeri", "risk seviye", "risk puan", "risk skoru", "risk nasıl hesap", "risk ne demek",
                 "riski nasıl", "1-7", "1 ile 7", "volatilite", "oynaklık", "dalgalanma ne"],
        "title": "Risk değeri (1–7) nasıl okunur?",
        "text": [
            "Risk değeri, fonun haftalık fiyat değişimlerinin son 5 yıldaki oynaklığına (volatilite) göre SPK "
            "kurallarıyla hesaplanır ve fonun izahnamesinde, KAP'ta ve TEFAS'ta yayımlanır.",
            "Yaklaşık aralıklar (yıllık oynaklık): 1 → %0,5'ten az · 2 → %0,5–2 · 3 → %2–5 · 4 → %5–10 · "
            "5 → %10–15 · 6 → %15–25 · 7 → %25 ve üzeri.",
            "MERCEK, fonun resmî değerini biliyorsa onu gösterir. Bilmiyorsa sistemdeki TEFAS fiyatlarından aynı "
            "aralıklarla <b>tahmini</b> bir değer hesaplar; tahmini değer daha kısa bir döneme dayandığı için resmî "
            "değerden farklı çıkabilir. Fon sayfasından resmî değeri elle girebilirsin.",
        ],
        "my_risk": True,
    },
    {
        "id": "baslangic",
        "keys": ["yeni başl", "nelere bak", "nelere dikkat", "neye dikkat", "tavsiye", "önerir misin", "ne önerirsin",
                 "önerin ne", "ilk defa", "ilk kez", "acemi", "nereden başla", "nasıl başla", "ilk fon",
                 "hangi fonu al", "hangi fon alın", "hangi fona yatır", "ne alayım", "hangi fon iyi", "en iyi fon",
                 "öğrenci", "az param", "küçük birikim"],
        "title": "Fon yatırımına başlarken nelere bakılır?",
        "text": [
            "MERCEK belirli bir fonu almanı ya da satmanı önermez; bu karar senin durumuna bağlıdır. Ama fonları "
            "karşılaştırırken çoğu kişinin kendine sorduğu sorular şunlardır:",
        ],
        "list": [
            "<b>Bu paraya ne zaman ihtiyacım olacak?</b> Birkaç hafta veya ay içinde lazımsa dalgalanması düşük "
            "türler (para piyasası gibi), yıllarca dokunmayacaksan daha dalgalı türler değerlendirilebilir.",
            "<b>Ne kadar düşüşe dayanabilirim?</b> Hisse fonları kısa sürede %10–20 düşebilir. Bunu görünce "
            "panikle satacaksan risk değeri düşük fonlar sana daha uygun olabilir.",
            "<b>Acil durum param ayrı mı?</b> Beklenmedik masraflar için kenarda kolay ulaşılabilir bir para bulunması, "
            "dalgalı fonları kötü bir anda satmak zorunda kalma riskini azaltır.",
            "<b>Tüm parayı tek fona mı koyuyorum?</b> Farklı türlere yaymak (çeşitlendirme) tek bir fonun kötü "
            "gitmesinin etkisini azaltır.",
            "<b>Fonun ücreti ve stratejisi ne?</b> İzahnamede yönetim ücreti, risk değeri ve yatırım yaptığı "
            "araçlar yazar. Geçmiş getiri tek başına seçim nedeni olmamalı.",
        ],
        "after": "Sanal portföy sayfasında 100.000 TL'lik sanal parayla gerçek TEFAS fiyatlarıyla deneme yapabilirsin; "
                 "gerçek para riske girmez.",
    },
    {
        "id": "fon_turleri",
        "keys": ["fon türleri", "fon türü nedir", "fon çeşit", "kaç tür fon", "kaç çeşit fon", "hangi tür fonlar",
                 "fon tipleri", "ne tür fonlar"],
        "title": "Başlıca fon türleri",
        "text": ["Fonlar, paranı hangi araçlara yatırdıklarına göre ayrılır. Türkiye'de en sık görülenler:"],
        "risk_table": True,
        "after": "Bir fonun hangi türde olduğunu genellikle adından anlarsın (ör. '… Para Piyasası Fonu', "
                 "'… Hisse Senedi Fonu'). Fon kodunu Mercek AI'ya yazarsan o fonun türünü ve özelliklerini gösteririm.",
    },
    {
        "id": "nasil_alinir",
        "keys": ["nasıl alınır", "nasıl alırım", "nereden alınır", "nereden alırım", "fon almak", "fon nasıl al",
                 "nasıl satılır", "nasıl satarım", "fon satmak", "fon nasıl sat", "nasıl yatırım yap"],
        "title": "Fon nasıl alınır ve satılır?",
        "list": [
            "Fonlar bankaların ve aracı kurumların mobil uygulamaları ya da internet şubesi üzerinden alınıp satılır. "
            "TEFAS sayesinde birçok kurum, başka şirketlerin fonlarını da satabilir.",
            "Fonu <b>kodu</b> ile bulursun (ör. TP2, GMA). Tutar ya da pay adedi girip emri verirsin.",
            "Emir hemen gerçekleşmez: fonun <b>valörüne</b> göre bir sonraki açıklanan fiyattan işlem görür. "
            "Para piyasası fonlarında genellikle aynı ya da ertesi gün, yabancı hisse fonlarında birkaç gün sürebilir.",
            "Kurumların bir <b>emir saati</b> vardır; bu saatten sonra verilen emirler bir sonraki iş gününe kalır.",
            "Satışta para, satış valörü kadar sonra hesabına geçer. Kazancın üzerinden stopaj kesilebilir.",
        ],
        "after": "Aldığın fonları Fonlarım (banka) sayfasına ekleyerek kâr/zararını burada takip edebilirsin.",
    },
    {
        "id": "getiri",
        "keys": ["getiri nasıl", "kâr nasıl hesap", "kar nasıl hesap", "kar zarar nasıl", "kâr zarar nasıl",
                 "kâr/zarar nasıl", "kazancım nasıl", "nasıl kazandır", "fon nasıl kazandır", "fon fiyatı nasıl",
                 "birim fiyat ne", "pay fiyatı"],
        "title": "Fon kazancı nasıl hesaplanır?",
        "text": [
            "Bir fonu aldığında belirli sayıda <b>pay</b> alırsın. Fonun içindeki varlıkların değeri her gün yeniden "
            "hesaplanır ve TEFAS'ta yeni bir <b>birim pay fiyatı</b> yayımlanır.",
            "<b>Güncel değer</b> = pay adedi × güncel birim fiyat<br><b>Kâr/zarar</b> = güncel değer − ödediğin tutar "
            "(maliyet)<br><b>Getiri %</b> = (güncel değer ÷ maliyet − 1) × 100",
            "Yönetim ücreti fiyattan her gün düşülerek açıklanır; yani gördüğün fiyat ücret kesildikten sonraki "
            "fiyattır. Faiz ya da temettü ayrıca hesabına yatmaz, fiyatın içinde birikir.",
        ],
    },
    {
        "id": "cesitlendirme",
        "keys": ["çeşitlendir", "kaç fon", "kaç tane fon", "farklı fonlara", "dağıtmak", "dağıtayım", "tek fona",
                 "sepet yap", "portföy oluştur", "portföy nasıl"],
        "title": "Çeşitlendirme nedir?",
        "text": [
            "Çeşitlendirme, birikimini birbirinden farklı hareket eden araçlara yaymaktır. Örneğin hisse fonları düşerken "
            "altın ya da para piyasası fonları aynı ölçüde düşmeyebilir; böylece toplam portföyün daha az dalgalanır.",
            "Aynı türden çok sayıda fon almak (ör. beş farklı hisse fonu) gerçek bir çeşitlendirme sağlamayabilir, çünkü "
            "hepsi benzer hisselere yatırım yapar. Önemli olan fon sayısı değil, türlerin farklı olmasıdır.",
        ],
        "my_mix": True,
    },
    {
        "id": "enflasyon",
        "keys": ["enflasyon", "reel getiri", "paramın değeri", "erime"],
        "title": "Enflasyon ve reel getiri",
        "text": [
            "Bir fonun yıllık getirisi enflasyondan düşükse, TL olarak artsa bile paranın <b>satın alma gücü</b> azalmış "
            "olur. Enflasyondan arındırılmış getiriye <b>reel getiri</b> denir.",
            "Yaklaşık hesap: reel getiri ≈ fon getirisi − enflasyon. Örneğin fon yılda %40, enflasyon %30 ise reel "
            "getiri yaklaşık %10'dur (tam formül: (1,40 ÷ 1,30) − 1 ≈ %7,7).",
            "Hangi fon türünün enflasyonu geçeceği önceden bilinemez; geçmiş dönemlerde farklı türler farklı yıllarda öne çıkmıştır.",
        ],
    },
    {
        "id": "mevduat",
        "keys": ["mevduat", "faiz mi fon", "fon mu faiz", "bankada mı", "vadeli mi", "hisse mi fon", "fon mu hisse",
                 "fon ile hisse", "fon ve hisse", "altın mı fon", "fon mu altın"],
        "title": "Fon, mevduat ve hisse arasındaki farklar",
        "list": [
            "<b>Vadeli mevduat:</b> Faiz oranı baştan bellidir; belirli bir tutara kadar mevduat sigortası (TMSF) "
            "kapsamındadır. Vade bozulursa faiz kaybedilebilir.",
            "<b>Fon:</b> Getiri baştan belli değildir, her gün açıklanan fiyata göre değişir. Çoğu fon istendiğinde "
            "satılabilir. Fon varlıkları saklayıcı kuruluşta ayrı tutulur ama mevduat sigortası kapsamında değildir.",
            "<b>Tek tek hisse:</b> Hangi şirketi alacağını sen seçersin; tek şirkete bağlı olduğu için risk daha "
            "yoğundur. Hisse fonu ise onlarca hisseye yayılmış, profesyonelce yönetilen bir sepettir.",
        ],
    },
    {
        "id": "vergi_ucret",
        "keys": ["vergi", "ücret", "masraf", "kesinti", "komisyon", "ne kadar kesil"],
        "title": "Fonlarda ücret ve vergi",
        "text": [
            "<b>Yönetim ücreti:</b> Fonun portföy yönetim şirketinin yıllık olarak aldığı ücrettir. Ayrıca kesilmez, "
            "fiyattan her gün küçük parçalar halinde düşülür. Oranı izahnamede yazar ve fondan fona epey değişir.",
            "<b>Stopaj (vergi):</b> Satış sırasında kazancın üzerinden kesilebilir. Oran fonun türüne ve alım tarihine "
            "göre değişir ve zaman zaman güncellenir; güncel oran için bankana ya da Gelir İdaresi'ne bakmak gerekir.",
            "Bazı kurumlar işlem ücreti de alabilir. TEFAS üzerinden yapılan alım-satımlarda kurumun kendi kuralları geçerlidir.",
        ],
    },
    {
        "id": "en_cok_kazandiran",
        "keys": ["en çok kazandır", "en çok getiri", "en yüksek getiri", "en iyi performans", "en çok artan",
                 "en çok yükselen", "en çok düşen", "en kötü fon", "en çok kaybettir"],
        "title": "Getiri sıralaması",
        "text": [
            "MERCEK al/sat önerisi vermez ve gelecekteki getiriyi tahmin etmez. Ama takip ettiğin fonların "
            "<b>geçmiş</b> getirilerini gerçek TEFAS fiyatlarıyla sıralayabilirim. Geçmişte en çok kazandıran fon "
            "genellikle daha dalgalı olandır; bir sonraki dönemde de aynı sırayla gitmeyebilir.",
        ],
        "my_perf": True,
    },
]


_INCLUDE_BANK = {"on": True}


def _my_codes():
    """Takip listesindeki ve (misafir değilse) bankadaki fonlar."""
    codes = [r["code"] for r in db.q("SELECT code FROM funds WHERE watched=1")]
    for r in (db.q("SELECT DISTINCT fund_code FROM bank_tx") if _INCLUDE_BANK["on"] else []):
        if r["fund_code"] not in codes:
            codes.append(r["fund_code"])
    return codes


def _title(code):
    r = db.q("SELECT title FROM funds WHERE code=?", (code,), one=True) or \
        db.q("SELECT title FROM tefas_funds WHERE code=?", (code,), one=True)
    return r["title"] if r and r["title"] else code


def my_risk():
    out = []
    for c in _my_codes():
        try:
            r = fon_profili.risk_info(c, try_fetch=False)
        except Exception:  # noqa
            r = None
        if r:
            out.append({"code": c, "title": _title(c), "risk": r})
    return sorted(out, key=lambda x: -x["risk"]["level"])


def my_perf():
    out = []
    for c in _my_codes():
        try:
            p = fon_profili.performance(c, try_fetch=False)
        except Exception:  # noqa
            p = None
        if p and (p.get("m1") is not None or p.get("m3") is not None):
            out.append({"code": c, "title": _title(c), "m1": p.get("m1"), "m3": p.get("m3"),
                        "vol": p.get("vol"), "vol_txt": p.get("vol_txt")})
    return sorted(out, key=lambda x: -(x["m3"] if x["m3"] is not None else (x["m1"] or -1e9)))


def my_mix():
    groups = {}
    for c in _my_codes():
        t = db.q("SELECT kind FROM tefas_funds WHERE code=?", (c,), one=True)
        key = fon_profili.infer_type(_title(c), t["kind"] if t else "YAT")
        ad = fon_profili.PROFILES[key]["ad"]
        groups.setdefault(ad, []).append(c)
    return sorted(groups.items(), key=lambda x: -len(x[1]))


def match(question):
    qn = norm(question)
    found = []
    for t in TOPICS:
        if any(norm(k) in qn for k in t["keys"]):
            found.append(t)
    ids = [t["id"] for t in found]
    if "risk_turleri" in ids:              # aynı tabloyu iki kez göstermemek için
        found = [t for t in found if t["id"] != "fon_turleri"]
    return found[:2]


def build(question, include_bank=True):
    """Eşleşen konuları, kullanıcının kendi verileriyle zenginleştirilmiş şekilde döndürür."""
    _INCLUDE_BANK["on"] = include_bank
    out = []
    for t in match(question):
        card = dict(t)
        if t.get("risk_table"):
            card["table"] = RISK_TABLE
        if t.get("my_risk"):
            card["mine_risk"] = my_risk()
        if t.get("my_perf"):
            card["mine_perf"] = my_perf()
        if t.get("my_mix"):
            card["mine_mix"] = my_mix()
        out.append(card)
    return out
