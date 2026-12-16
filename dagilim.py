"""Fonun varlık dağılımı: parası hangi araçlarda? (TEFAS portföy dağılımı, yüzde)

Her aracın kısa ve sade açıklaması da burada: yeni başlayan biri "Ters-Repo nedir?" diye sorduğunda cevap hazır olsun.
Veri günde en fazla bir kez TEFAS'tan yenilenir ve saklanır; çekilemezse son kayıt gösterilir.
"""
import json
from datetime import date

import db
from analiz import _tr, iyelik

# TEFAS anahtarı -> (Türkçe ad, grup, kısa açıklama)
ARACLAR = {
    "vm": ("Mevduat", "kisa", "Bankada vadeli hesap. Faizi önceden bellidir; fiyat dalgalanması yok denecek kadar azdır."),
    "vmtl": ("Mevduat (TL)", "kisa", "Bankada TL vadeli hesap. Faizi önceden bellidir; fiyat dalgalanması yok denecek kadar azdır."),
    "vmd": ("Mevduat (Döviz)", "doviz", "Bankada döviz cinsinden vadeli hesap; değeri kurla birlikte değişir."),
    "vmau": ("Mevduat (Altın)", "altin", "Bankada altın cinsinden hesap; değeri altın fiyatıyla değişir."),
    "kh": ("Katılma Hesabı", "kisa", "Katılım bankalarındaki kâr payı hesabı; mevduatın faizsiz karşılığıdır."),
    "khtl": ("Katılma Hesabı (TL)", "kisa", "Katılım bankasında TL kâr payı hesabı; mevduatın faizsiz karşılığıdır."),
    "khd": ("Katılma Hesabı (Döviz)", "doviz", "Katılım bankasında döviz cinsinden kâr payı hesabı."),
    "khau": ("Katılma Hesabı (Altın)", "altin", "Katılım bankasında altın cinsinden hesap."),
    "tr": ("Ters-Repo", "kisa", "Fonun, devlet tahvilini teminat alarak çok kısa süreli (çoğu zaman 1 gün) borç vermesi. Çok düşük risklidir; getirisi günlük faizle belirlenir."),
    "r": ("Repo", "kisa", "Fonun elindeki tahvili teminat göstererek kısa süreli borç alması."),
    "tpp": ("Takasbank Para Piyasası", "kisa", "Kurumlar arasında, Takasbank güvencesinde çok kısa vadeli borç verme. Para piyasası fonlarının temel aracıdır."),
    "bpp": ("Borsa Para Piyasası", "kisa", "Borsa İstanbul'da çok kısa vadeli borç verme işlemleri."),
    "dt": ("Devlet Tahvili", "tahvil", "Hazine'nin borçlanmak için çıkardığı tahvil. Kredi riski en düşük borçlanma aracıdır ama faizler değişince fiyatı oynar."),
    "hb": ("Hazine Bonosu", "tahvil", "Hazine'nin 1 yıldan kısa vadeli borçlanma aracı."),
    "kba": ("Kamu Dış Borçlanma Araçları", "doviz", "Devletin döviz cinsinden borçlanma kâğıtları (eurobond); değeri kur ve faizle değişir."),
    "eut": ("Eurobond", "doviz", "Döviz cinsinden tahvil; getirisi hem faize hem kura bağlıdır."),
    "db": ("Döviz Ödemeli Bono", "doviz", "Anaparası ve faizi döviz cinsinden hesaplanan bono."),
    "ost": ("Özel Sektör Tahvili", "tahvil", "Şirketlerin borçlanmak için çıkardığı tahvil. Devlet tahvilinden biraz daha yüksek getiri, ama şirketin ödeyememe riski vardır."),
    "fb": ("Finansman Bonosu", "tahvil", "Şirketlerin kısa vadeli borçlanma kâğıdı. Şirket ödeyemezse fon zarar eder (2026'daki Dünya Varlık olayında olduğu gibi)."),
    "bb": ("Banka Bonosu", "tahvil", "Bankaların çıkardığı kısa vadeli borçlanma kâğıdı."),
    "kks": ("Kamu Kira Sertifikası", "tahvil", "Devletin faizsiz finansman ilkesine uygun borçlanma aracı (sukuk)."),
    "kkstl": ("Kamu Kira Sertifikası (TL)", "tahvil", "Devletin TL cinsinden faizsiz borçlanma aracı (sukuk)."),
    "kksd": ("Kamu Kira Sertifikası (Döviz)", "doviz", "Devletin döviz cinsinden faizsiz borçlanma aracı."),
    "kksyd": ("Kamu Yurt Dışı Kira Sertifikası", "doviz", "Devletin yurt dışında çıkardığı döviz cinsinden kira sertifikası."),
    "osks": ("Özel Sektör Kira Sertifikası", "tahvil", "Şirketlerin faizsiz borçlanma aracı; şirketin ödeyememe riski taşır."),
    "vdm": ("Varlığa Dayalı Menkul Kıymet", "tahvil", "Bir alacak havuzuna (ör. kredi kartı alacakları) dayanan borçlanma kâğıdı."),
    "hs": ("Hisse Senedi", "hisse", "Borsa İstanbul'daki şirketlerin payları. Uzun vadede getirisi yüksek olabilir ama kısa vadede sert inip çıkar."),
    "yhs": ("Yabancı Hisse Senedi", "hisse", "Yurt dışı borsalardaki şirket payları; değeri hem o borsaya hem kura bağlıdır."),
    "km": ("Kıymetli Madenler", "altin", "Altın, gümüş gibi madenler. Değeri ons fiyatı ve dolar/TL kuruyla değişir."),
    "kmbyf": ("Kıymetli Maden BYF", "altin", "Altın gibi madenleri izleyen borsa yatırım fonları."),
    "kmkba": ("Altına Dayalı Kamu Borçlanma Aracı", "altin", "Devletin altın cinsinden çıkardığı borçlanma aracı."),
    "kmkks": ("Altına Dayalı Kira Sertifikası", "altin", "Devletin altın cinsinden kira sertifikası."),
    "fkb": ("Fon Katılma Payı", "fon", "Başka yatırım fonlarının payları; fon sepeti fonlarında olur."),
    "byf": ("Borsa Yatırım Fonu", "fon", "Borsada işlem gören, genelde bir endeksi izleyen fon payları."),
    "yyf": ("Yabancı Yatırım Fonu", "fon", "Yurt dışı yatırım fonlarının payları."),
    "ybyf": ("Yabancı Borsa Yatırım Fonu", "fon", "Yurt dışı borsalarda işlem gören endeks fonları (ETF)."),
    "gykb": ("Gayrimenkul Yatırım Fonu", "fon", "Gayrimenkul yatırım fonlarının payları."),
    "gsykb": ("Girişim Sermayesi Yatırım Fonu", "fon", "Halka açık olmayan şirketlere yatırım yapan fonların payları."),
    "gas": ("Gayrimenkul Sertifikası", "diger", "Belirli bir gayrimenkul projesine dayanan sertifika."),
    "yba": ("Yabancı Borçlanma Araçları", "doviz", "Yurt dışı ihraççıların tahvil ve bonoları."),
    "ybkb": ("Yabancı Kamu Borçlanma Araçları", "doviz", "Yabancı devletlerin tahvil ve bonoları."),
    "ybosb": ("Yabancı Özel Sektör Borçlanma Araçları", "doviz", "Yabancı şirketlerin tahvil ve bonoları."),
    "ymk": ("Yabancı Menkul Kıymet", "doviz", "Yurt dışı menkul kıymetler."),
    "t": ("Türev Araçlar", "diger", "Vadeli işlem ve opsiyon gibi sözleşmeler; riskten korunmak ya da getiri artırmak için kullanılır."),
    "d": ("Diğer", "diger", "Yukarıdaki gruplara girmeyen varlıklar."),
}
GRUPLAR = {
    "kisa": ("Kısa vadeli / nakit benzeri", "#2f8f6b"),
    "tahvil": ("Tahvil ve bono", "#5f8fd6"),
    "hisse": ("Hisse senedi", "#e1713c"),
    "altin": ("Altın / kıymetli maden", "#d4a72c"),
    "doviz": ("Döviz / eurobond", "#8a6fd1"),
    "fon": ("Başka fonlar", "#3fa7a3"),
    "diger": ("Diğer", "#9aa5b1"),
}
RENKLER = ["#195a44", "#5f8fd6", "#e1713c", "#d4a72c", "#8a6fd1", "#3fa7a3", "#c0392b", "#9aa5b1"]

# Yerel örnek fonlar (is_demo) için kurgusal dağılımlar
DEMO = {
    "DPP": {"tpp": 41.2, "tr": 30.5, "vmtl": 18.1, "dt": 7.4, "fb": 2.1, "d": 0.7},
    "DHS": {"hs": 91.3, "tr": 6.2, "vmtl": 2.0, "d": 0.5},
    "DAL": {"km": 84.6, "kmkba": 9.8, "tr": 4.9, "d": 0.7},
    "DBR": {"dt": 62.4, "ost": 14.8, "tr": 12.1, "hb": 7.3, "vmtl": 3.4},
}


def _ad(k):
    return ARACLAR[k][0] if k in ARACLAR else f"Diğer ({k.upper()})"


def _grup(k):
    return ARACLAR[k][1] if k in ARACLAR else "diger"


def getir(code, yenile=True):
    """Kayıtlı dağılımı döndürür; gün içinde henüz denenmediyse TEFAS'tan yenilemeyi dener."""
    code = code.upper()
    f = db.q("SELECT is_demo FROM funds WHERE code=?", (code,), one=True)
    if f and f["is_demo"]:
        return _hazirla(code, DEMO.get(code), db.today().isoformat(), "örnek veri")
    r = db.q("SELECT * FROM fund_alloc WHERE code=?", (code,), one=True)
    bugun = date.today().isoformat()
    if yenile and (not r or (r["fetched_at"] or "") < bugun):
        try:
            from toplayicilar import tefas
            data, t = tefas.collect_allocation(code)
            if data:
                db.run("INSERT OR REPLACE INTO fund_alloc(code,date,data,fetched_at) VALUES(?,?,?,?)",
                       (code, t, json.dumps(data), bugun))
            else:
                db.run("INSERT OR REPLACE INTO fund_alloc(code,date,data,fetched_at) VALUES(?,?,?,?)",
                       (code, r["date"] if r else None, r["data"] if r else None, bugun))
            r = db.q("SELECT * FROM fund_alloc WHERE code=?", (code,), one=True)
        except Exception as e:  # noqa
            db.log("HATA", f"Varlık dağılımı {code}: {e}")
    if not r or not r["data"]:
        return None
    return _hazirla(code, json.loads(r["data"]), r["date"], "TEFAS")


def _hazirla(code, data, tarih, kaynak, ust=5):
    if not data:
        return None
    top = sum(data.values()) or 1
    rows = sorted(({"k": k, "ad": _ad(k), "pct": v / top * 100, "grup": _grup(k),
                    "aciklama": ARACLAR.get(k, ("", "", ""))[2]} for k, v in data.items()), key=lambda r: -r["pct"])
    goster = rows[:ust]
    kalan = sum(r["pct"] for r in rows[ust:])
    if kalan > 0.005:
        goster.append({"k": "_kalan", "ad": "Kalanlar", "pct": kalan, "grup": "diger",
                       "aciklama": ", ".join(r["ad"] for r in rows[ust:])})
    for i, r in enumerate(goster):
        r["renk"] = RENKLER[i % len(RENKLER)] if r["k"] != "_kalan" else "#c7cfc9"
    gruplar = {}
    for r in rows:
        gruplar[r["grup"]] = gruplar.get(r["grup"], 0) + r["pct"]
    gruplar = sorted(({"g": g, "ad": GRUPLAR[g][0], "renk": GRUPLAR[g][1], "pct": p} for g, p in gruplar.items()),
                     key=lambda x: -x["pct"])
    return {"code": code, "tarih": tarih, "kaynak": kaynak, "satirlar": goster, "tum": rows, "gruplar": gruplar,
            "yorum": yorum(gruplar, rows)}


def yorum(gruplar, rows):
    """Dağılımdan sade bir 'bu ne demek?' cümlesi."""
    g = {x["g"]: x["pct"] for x in gruplar}
    s = []
    if g.get("kisa", 0) >= 60:
        s.append(f"Paranın %{iyelik(_tr(g['kisa'], 0))} mevduat, ters-repo gibi kısa vadeli ve nakit benzeri araçlarda. Bu yüzden fiyat genelde "
                 "her gün küçük adımlarla, düzenli artar; hızını faizler belirler.")
    elif g.get("hisse", 0) >= 60:
        s.append(f"Paranın %{iyelik(_tr(g['hisse'], 0))} hisse senedinde: fon büyük ölçüde borsayla birlikte hareket eder, kısa vadede sert inip çıkabilir.")
    elif g.get("altin", 0) >= 60:
        s.append(f"Paranın %{iyelik(_tr(g['altin'], 0))} altın ve kıymetli madenlerde: fon altın fiyatı ve dolar/TL kuruyla birlikte hareket eder.")
    elif g.get("tahvil", 0) >= 50:
        s.append(f"Paranın %{iyelik(_tr(g['tahvil'], 0))} tahvil ve bonolarda: faizler yükselirken fiyat düşebilir, faizler düşerken yükselir.")
    elif g.get("doviz", 0) >= 50:
        s.append(f"Paranın %{iyelik(_tr(g['doviz'], 0))} döviz cinsinden araçlarda: değeri kurla birlikte değişir.")
    else:
        s.append("Para birkaç farklı araç türüne dağılmış; fonun hareketi bu türlerin ortak etkisidir.")
    ozel = sum(r["pct"] for r in rows if r["k"] in ("ost", "fb", "osks", "bb", "vdm"))
    if ozel >= 1:
        s.append(f"Fonun %{iyelik(_tr(ozel, 1))} şirketlerin borçlanma kâğıtlarında (özel sektör tahvili, finansman bonosu vb.): bu kısım, şirketin ödeyememe "
                 "riskini taşır. 2026'da Dünya Varlık Yönetim'in ödeme yapamaması bazı fonların fiyatına bu yüzden yansıdı.")
    return s
