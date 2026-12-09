"""Fon türüne göre genel bilgi ve gerçek fiyatlardan performans özeti.

Bilgiler fonun ADINDAN çıkarılan türe dayanır (TEFAS'taki unvan). Fonun kendi izahnamesi her zaman
önceliklidir: yönetim ücreti, risk değeri ve yatırım stratejisi fondan fona değişir.
Bu modül kişisel yatırım tavsiyesi üretmez; "kimler için mantıklı olabilir" kısımları genel eğitim içeriğidir.
"""
import math

import db

TR_LOWER = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")


def _low(s):
    return (s or "").translate(TR_LOWER).lower()


PROFILES = {
    "para": {
        "ad": "Para piyasası fonu",
        "ne": "Ters repo, mevduat, kısa vadeli borçlanma araçları gibi vadesi kısa ve görece güvenli araçlara yatırım yapar. "
              "Getirisi kısa vadeli faizlerle birlikte hareket eder.",
        "risk": "Genellikle düşük (risk değeri çoğunlukla 1–2)",
        "vade": "Kısa vade: birkaç gün ile birkaç ay",
        "uygun": ["Kısa süreli birikimini (ör. 1–2 hafta, birkaç ay) değerlendirmek isteyenler",
                  "Dalgalanmadan hoşlanmayan, düzenli ve öngörülebilir getiri arayanlar",
                  "Acil durum parası ya da bir sonraki yatırım kararına kadar bekleyen para için"],
        "dikkat": ["Faizler düştüğünde getirisi de düşer; enflasyonun altında kalabilir",
                   "Düşük risk 'risksiz' demek değildir: 2026'da bazı para piyasası fonları tasfiye edildi; "
                   "fonun portföy yönetim şirketini ve portföy dağılımını kontrol et",
                   "Hisse ya da altın yükselişlerinden pay almaz"],
    },
    "hisse": {
        "ad": "Hisse senedi (yoğun) fonu",
        "ne": "Portföyünün büyük kısmını (genellikle en az %80) Borsa İstanbul hisselerine yatırır.",
        "risk": "Yüksek (risk değeri çoğunlukla 5–7)",
        "vade": "Uzun vade: en az 1 yıl, tercihen daha fazla",
        "uygun": ["Borsadaki dalgalanmaları göze alabilen, uzun vadeli düşünenler",
                  "Tek tek hisse seçmek yerine profesyonel yönetim ve çeşitlendirme isteyenler"],
        "dikkat": ["Kısa vadede sert düşüşler görebilir; anapara koruması yoktur",
                   "Getirisi borsanın genel gidişatına çok bağlıdır",
                   "Yönetim ücreti para piyasası fonlarından genellikle daha yüksektir"],
    },
    "yabanci_hisse": {
        "ad": "Yabancı hisse senedi fonu",
        "ne": "Yurt dışı borsalardaki hisselere (ör. ABD teknoloji şirketleri) yatırım yapar. Hem hisse fiyatlarından "
              "hem de döviz kurundaki değişimden etkilenir.",
        "risk": "Yüksek (risk değeri çoğunlukla 5–7)",
        "vade": "Uzun vade: en az 1 yıl",
        "uygun": ["Birikiminin bir kısmını yurt dışı piyasalara ve dövize yaymak isteyenler",
                  "Belirli bir temaya (teknoloji, ABD piyasası vb.) uzun vadeli yatırım düşünenler"],
        "dikkat": ["Kur ve yabancı borsa olmak üzere iki ayrı riske açıktır",
                   "Alım-satım valörü yurt içi fonlardan uzun olabilir (çoğu zaman T+2 veya daha fazla)",
                   "Vergi (stopaj) kuralları yurt içi hisse fonlarından farklı olabilir"],
    },
    "altin": {
        "ad": "Altın / kıymetli maden fonu",
        "ne": "Altın (bazen gümüş gibi diğer kıymetli madenler) ve bunlara dayalı araçlara yatırım yapar. "
              "Fiyatı ons altın ve dolar/TL kuruyla birlikte hareket eder.",
        "risk": "Orta–yüksek (risk değeri çoğunlukla 4–6)",
        "vade": "Orta–uzun vade",
        "uygun": ["Fiziki altın saklamadan altına yatırım yapmak isteyenler",
                  "Birikimini enflasyon ve kur riskine karşı çeşitlendirmek isteyenler"],
        "dikkat": ["Altın fiyatları kısa vadede sert dalgalanabilir",
                   "Düzenli faiz ya da temettü getirisi yoktur; kazanç tamamen fiyat değişiminden gelir",
                   "Kur sabit kalıp ons düşerse değer kaybedebilir"],
    },
    "borc": {
        "ad": "Borçlanma araçları (tahvil-bono) fonu",
        "ne": "Devlet ve şirket tahvilleri, bonolar gibi borçlanma araçlarına yatırım yapar.",
        "risk": "Düşük–orta (risk değeri çoğunlukla 2–4)",
        "vade": "Orta vade: birkaç ay ile birkaç yıl",
        "uygun": ["Para piyasasından biraz daha yüksek getiri arayıp hisse riskini istemeyenler",
                  "Faizlerin düşmesini bekleyen yatırımcılar (tahvil fiyatları faiz düşünce yükselir)"],
        "dikkat": ["Faizler yükselirse fon değeri kısa vadede düşebilir",
                   "Şirket tahvillerinde ihraççının ödeme gücü (kredi riski) önemlidir"],
    },
    "doviz": {
        "ad": "Döviz / eurobond fonu",
        "ne": "Döviz cinsinden borçlanma araçlarına (eurobond vb.) yatırım yapar; değeri döviz kuruna bağlıdır.",
        "risk": "Orta (risk değeri çoğunlukla 3–5)",
        "vade": "Orta–uzun vade",
        "uygun": ["Birikimini dövize endekslemek ve üzerine faiz geliri almak isteyenler"],
        "dikkat": ["TL değer kazanırsa TL bazında kayıp yazabilir", "Valörü uzun olabilir"],
    },
    "degisken": {
        "ad": "Değişken / çoklu varlık fonu",
        "ne": "Tek bir araca bağlı kalmaz: hisse, tahvil, altın, döviz gibi farklı varlıklar arasında dağılımı fon "
              "yöneticisi piyasa koşullarına göre değiştirir.",
        "risk": "Orta (risk değeri çoğunlukla 3–5; fonun stratejisine göre değişir)",
        "vade": "Orta–uzun vade: en az 3–6 ay ve üzeri",
        "uygun": ["Piyasayı sürekli takip etmek istemeyen, varlık dağılımı kararlarını profesyonele bırakmak isteyenler",
                  "Riskini tek bir piyasaya değil sepete yaymak isteyenler",
                  "Dalgalanmayı orta düzeyde tolere edebilenler"],
        "dikkat": ["Anapara koruması yoktur; kısa vadede eksi yazabilir",
                   "Borsa ralli yaptığında saf hisse fonlarının gerisinde kalabilir",
                   "Aktif yönetildiği için yönetim ücreti para piyasası fonlarından genellikle yüksektir",
                   "Fon yöneticisinin kararlarına bağlıdır; portföy dağılımını izahname ve aylık raporlardan takip et"],
    },
    "karma": {
        "ad": "Karma fon",
        "ne": "Hisse ve borçlanma araçları gibi farklı varlık türlerini, izahnamede belirlenen sınırlar içinde bir arada tutar.",
        "risk": "Orta (risk değeri çoğunlukla 3–5)",
        "vade": "Orta–uzun vade",
        "uygun": ["Hisse ile tahvil arasında dengeli bir dağılım isteyenler"],
        "dikkat": ["Anapara koruması yoktur", "Getiri, içindeki varlıkların ağırlığına göre değişir"],
    },
    "fon_sepeti": {
        "ad": "Fon sepeti fonu",
        "ne": "Doğrudan hisse ya da tahvil almak yerine başka yatırım fonlarına yatırım yapar; birden fazla fonu tek "
              "üründe toplar.",
        "risk": "İçindeki fonlara göre değişir (çoğunlukla 3–5)",
        "vade": "Orta–uzun vade",
        "uygun": ["Tek fonla geniş çeşitlendirme isteyenler"],
        "dikkat": ["Hem sepet fonun hem içindeki fonların ücretleri dolaylı olarak maliyete yansıyabilir",
                   "İçerdiği fonların dağılımını aylık raporlardan takip et"],
    },
    "endeks": {
        "ad": "Endeks fonu",
        "ne": "Belirli bir borsa endeksini (ör. BIST 30, teknoloji endeksi) takip etmeye çalışır; aktif hisse seçimi yapmaz.",
        "risk": "Yüksek (risk değeri çoğunlukla 5–7)",
        "vade": "Uzun vade",
        "uygun": ["Bir endeksin genel performansını düşük maliyetle izlemek isteyenler"],
        "dikkat": ["Endeks düştüğünde fon da düşer", "Endeksin içindeki şirket ve sektör yoğunluğuna dikkat et"],
    },
    "serbest": {
        "ad": "Serbest fon",
        "ne": "Yatırım stratejisi diğer fonlara göre çok daha esnektir; türev araçlar, kaldıraç gibi yöntemler kullanabilir. "
              "Mevzuata göre yalnızca nitelikli yatırımcılara satılır.",
        "risk": "Fondan fona çok değişir; yüksek olabilir",
        "vade": "Fonun stratejisine göre",
        "uygun": ["Nitelikli yatırımcı tanımına giren ve stratejiyi detaylı inceleyebilenler"],
        "dikkat": ["Bireysel küçük yatırımcılar için genellikle uygun değildir",
                   "Stratejisini mutlaka izahnameden oku; performans ücreti olabilir"],
    },
    "emeklilik": {
        "ad": "Emeklilik (BES) fonu",
        "ne": "Bireysel emeklilik sistemi içinde kullanılan fondur; TEFAS'tan doğrudan alınıp satılmaz, emeklilik "
              "sözleşmen üzerinden seçilir.",
        "risk": "İçeriğine göre değişir",
        "vade": "Çok uzun vade (BES)",
        "uygun": ["BES sözleşmesindeki fon dağılımını değiştirmek isteyenler"],
        "dikkat": ["Sadece BES hesabın üzerinden işlem yapılabilir"],
    },
    "genel": {
        "ad": "Yatırım fonu",
        "ne": "Fonun adından türü net anlaşılamadı. Ne tür araçlara yatırım yaptığını izahnamesinden ve aylık portföy "
              "dağılım raporundan kontrol etmelisin.",
        "risk": "Fonun izahnamesindeki risk değerine (1–7) bak",
        "vade": "Fonun stratejisine göre",
        "uygun": [],
        "dikkat": ["Yatırım yapmadan önce izahname, risk değeri ve yönetim ücretini incele"],
    },
}

COMMON = {
    "maliyet": "Yönetim ücreti fondan fona değişir ve fon fiyatından her gün düşülür; oranı fonun izahnamesinde yazar. "
               "Kazanç üzerinden stopaj (vergi) kesilebilir; oran fon türüne ve alım tarihine göre değişir, güncel "
               "oranı resmî kaynaktan kontrol et.",
}


def infer_type(title, kind="YAT"):
    t = _low(title)
    if kind == "EMK" or "emeklilik" in t:
        return "emeklilik"
    if "para piyasası" in t:
        return "para"
    if "serbest" in t:
        return "serbest"
    if "fon sepeti" in t:
        return "fon_sepeti"
    if "altın" in t or "kıymetli maden" in t or "gümüş" in t:
        return "altin"
    if "eurobond" in t or "dış borçlanma" in t or "döviz" in t:
        return "doviz"
    if "endeks" in t:
        return "endeks"
    if "hisse" in t:
        return "yabanci_hisse" if "yabancı" in t else "hisse"
    if "değişken" in t or "çoklu varlık" in t:
        return "degisken"
    if "karma" in t:
        return "karma"
    if "borçlanma" in t or "tahvil" in t or "bono" in t:
        return "borc"
    return "genel"


def profile(code, title, kind="YAT"):
    key = infer_type(title, kind)
    p = dict(PROFILES[key])
    p["key"] = key
    p["katilim"] = "katılım" in _low(title)
    p["maliyet"] = COMMON["maliyet"]
    return p


# SPK'nın 1–7 risk ölçeği: yıllık oynaklık (volatilite) aralıkları
RISK_BANDS = [(0.5, 1), (2, 2), (5, 3), (10, 4), (15, 5), (25, 6)]
RISK_LABELS = {1: "Çok düşük", 2: "Düşük", 3: "Düşük–orta", 4: "Orta", 5: "Orta–yüksek", 6: "Yüksek", 7: "Çok yüksek"}


def risk_class(vol):
    if vol is None:
        return None
    for limit, level in RISK_BANDS:
        if vol < limit:
            return level
    return 7


def risk_info(code, perf=None, try_fetch=False):
    """Önce izahnamedeki (elle girilen ya da TEFAS'tan gelen) resmî risk değeri; yoksa fiyat oynaklığından tahmin."""
    r = db.q("SELECT risk FROM funds WHERE code=?", (code,), one=True)
    if r and r["risk"]:
        return {"level": r["risk"], "source": "resmi", "label": RISK_LABELS[r["risk"]], "vol": None}
    r = db.q("SELECT risk FROM tefas_funds WHERE code=?", (code,), one=True)
    if r and r["risk"]:
        return {"level": r["risk"], "source": "tefas", "label": RISK_LABELS[r["risk"]], "vol": None}
    perf = perf if perf is not None else performance(code, try_fetch=try_fetch)
    if perf and perf.get("vol") is not None:
        lv = risk_class(perf["vol"])
        return {"level": lv, "source": "tahmini", "label": RISK_LABELS[lv], "vol": perf["vol"], "days": perf["n"]}
    return None


def performance(code, try_fetch=True):
    """Sistemdeki gerçek fiyatlardan getiri ve dalgalanma. Fiyat yoksa TEFAS'tan bir kez çekmeyi dener."""
    rows = db.q("SELECT date, price FROM prices WHERE fund_code=? ORDER BY date", (code,))
    if len(rows) < 2 and try_fetch:
        try:
            from toplayicilar import tefas
            tefas.collect_prices(code)
        except Exception as e:  # noqa
            db.log("HATA", f"TEFAS {code}: {e}")
        rows = db.q("SELECT date, price FROM prices WHERE fund_code=? ORDER BY date", (code,))
    if len(rows) < 2:
        return None
    prices = [r["price"] for r in rows]

    def ret(n):
        if len(prices) <= n or not prices[-1 - n]:
            return None
        return (prices[-1] / prices[-1 - n] - 1) * 100

    daily = [prices[i] / prices[i - 1] - 1 for i in range(1, len(prices)) if prices[i - 1]]
    vol = None
    if len(daily) >= 10:
        m = sum(daily) / len(daily)
        vol = math.sqrt(sum((d - m) ** 2 for d in daily) / (len(daily) - 1)) * math.sqrt(252) * 100
    peak, mdd = prices[0], 0.0
    for p in prices:
        peak = max(peak, p)
        mdd = min(mdd, (p / peak - 1) * 100)
    if vol is None:
        vol_txt = "hesaplamak için yeterli veri yok"
    elif vol < 5:
        vol_txt = "düşük"
    elif vol < 15:
        vol_txt = "orta"
    elif vol < 25:
        vol_txt = "yüksek"
    else:
        vol_txt = "çok yüksek"
    return {"from": rows[0]["date"], "to": rows[-1]["date"], "n": len(prices), "last": prices[-1],
            "w1": ret(5), "m1": ret(21), "m3": ret(63), "all": (prices[-1] / prices[0] - 1) * 100,
            "vol": vol, "vol_txt": vol_txt, "mdd": mdd}
