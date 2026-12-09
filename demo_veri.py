"""Sunum için örnek (demo) veri. Tüm örnek kayıtlar sitede 'ÖRNEK' rozetiyle görünür
ve Veri Yönetimi sayfasından tek tıkla silinebilir. Fon kodları ve içerikler hayalîdir."""
import random
from datetime import datetime, timedelta

import db

DEMO_FUNDS = [
    ("DPP", "Örnek Para Piyasası Fonu", "Para Piyasası", 0, 1, 10.00, 0.0013, 0.0004),
    ("DHS", "Örnek Hisse Senedi Fonu", "Hisse Senedi", 1, 2, 4.20, 0.0006, 0.017),
    ("DAL", "Örnek Altın Fonu", "Altın", 1, 2, 2.75, 0.0009, 0.010),
    ("DBR", "Örnek Borçlanma Araçları Fonu", "Borçlanma Araçları", 1, 1, 6.10, 0.0010, 0.004),
]


def _bdays_back(n):
    d = db.today()
    out = []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return list(reversed(out))


def _ago(days, hour=10):
    d = datetime.now() - timedelta(days=days)
    return d.replace(hour=hour, minute=15).strftime("%Y-%m-%d %H:%M")


DEMO_ITEMS = [
    # (fon, tür, kaynak, başlık, içerik, gün önce, bağlantı düzeyi)
    ("DHS", "resmi", "KAP (örnek)", "Portföy dağılım raporu yayımlandı",
     "Fonun aylık portföy dağılım raporu yayımlandı. Hisse senedi ağırlığı %91, ters repo %9. "
     "En büyük üç pozisyon bankacılık, enerji ve perakende sektörlerinden.", 1, "dogrudan"),
    ("DHS", "haber", "Örnek Ekonomi Haberleri", "Bankacılık endeksi günü %2,4 yükselişle kapattı",
     "Borsa İstanbul'da bankacılık endeksi, beklentilerin üzerinde gelen kredi büyümesi verisinin "
     "ardından günü yükselişle tamamladı.", 1, "portfoy"),
    ("DHS", "kullanici", "X kullanıcısı", None,
     "DHS fonu yarın kesin %10 düşecek, içeriden duydum, hemen çıkın!!!", 0, "dogrudan"),
    ("DHS", "kullanici", "X kullanıcısı", None,
     "DHS'nin son portföy raporunda banka ağırlığı artmış, bu yüzden son haftada endeksle beraber gitmiş gibi.",
     2, "dogrudan"),
    ("DPP", "resmi", "KAP (örnek)", "İzahname değişikliği: yönetim ücreti güncellendi",
     "Fonun yıllık yönetim ücreti oranı %1,50'den %1,35'e indirilmiştir. Değişiklik 15 gün sonra yürürlüğe girer.",
     3, "dogrudan"),
    ("DPP", "haber", "Örnek Ekonomi Haberleri", "Merkez bankası politika faizini sabit tuttu",
     "Para Politikası Kurulu politika faizini değiştirmedi. Para piyasası fonlarının getirisi kısa vadeli "
     "faizlerle yakından ilişkilidir.", 4, "dolayli"),
    ("DPP", "kullanici", "X kullanıcısı", None,
     "Para piyasası fonu mevduattan daha mı iyi? DPP'yi 3 aydır tutuyorum, günlük düzenli artıyor.",
     1, "dogrudan"),
    ("DAL", "haber", "Örnek Ekonomi Haberleri", "Ons altın haftayı yükselişle tamamladı",
     "Küresel piyasalarda ons altın fiyatı, doların zayıflamasıyla haftalık bazda yükseldi.", 2, "dolayli"),
    ("DAL", "resmi", "KAP (örnek)", "Fon fiyat açıklaması hakkında bilgilendirme",
     "Resmî tatil nedeniyle fon fiyatı ilgili gün açıklanmayacak, işlemler bir sonraki iş gününe aktarılacaktır.",
     6, "dogrudan"),
    ("DAL", "kullanici", "X kullanıcısı", None,
     "Altın fonları bu sene herkesi zengin etti, DAL'a tüm birikimimi koydum 🚀", 3, "dogrudan"),
    ("DHS", "kullanici", "X kullanıcısı", None, "Hisse fonları bu ara çok oynak, DHS'de zarar ettim, pişmanım.", 4, "dogrudan"),
    ("DHS", "kullanici", "X kullanıcısı", None, "DHS son bir ayda güzel yükseldi ama ben biraz endişeliyim, risk fazla.", 5, "dogrudan"),
    ("DHS", "kullanici", "X kullanıcısı", None, "DHS getirisi berbat, paramı eritiyor 📉", 6, "dogrudan"),
    ("DHS", "kullanici", "X kullanıcısı", None, "DHS'nin portföyünde hangi hisseler var bilen var mı?", 7, "dogrudan"),
    ("DHS", "kullanici", "X kullanıcısı", None, "DHS'den çıktım, düşüş devam edecek gibi geliyor.", 8, "dogrudan"),
    ("DHS", "kullanici", "X kullanıcısı", None, "Uzun vade için DHS mantıklı bence, sabırlı olan kazanır.", 9, "dogrudan"),
    ("DPP", "kullanici", "X kullanıcısı", None, "DPP istikrarlı, her gün düzenli getiri veriyor, memnunum.", 5, "dogrudan"),
    ("DPP", "kullanici", "X kullanıcısı", None, "Faizler sabit kalınca DPP getirisi de güzel devam eder herhalde 👍", 6, "dogrudan"),
    ("DPP", "kullanici", "X kullanıcısı", None, "DPP'nin yönetim ücreti düştü mü, nereden bakabilirim?", 2, "dogrudan"),
    ("DAL", "kullanici", "X kullanıcısı", None, "Altın çok yükseldi, DAL'a şimdi girmek riskli, düşüş gelebilir.", 4, "dogrudan"),
    ("DAL", "kullanici", "X kullanıcısı", None, "DAL güven veriyor, kriz zamanında sağlam duruyor 💪", 7, "dogrudan"),
    ("DAL", "kullanici", "X kullanıcısı", None, "DAL'ın getirisi harika ama ons altına göre biraz geride.", 8, "dogrudan"),
    ("DBR", "resmi", "KAP (örnek)", "Fon unvan değişikliği",
     "Fonun unvanı, kurul onayı ile değiştirilmiştir. Yatırım stratejisinde değişiklik yoktur.", 9, "dogrudan"),
    ("DBR", "haber", "Örnek Ekonomi Haberleri", "Hazine iki tahvil ihalesi düzenledi",
     "Hazine ve Maliye Bakanlığı'nın düzenlediği ihalelerde toplam borçlanma beklentiye yakın gerçekleşti.",
     5, "portfoy"),
]

DEMO_ORDERS = [
    # (fon, yön, tutar, kaç iş günü önce, not, kaynaklar)
    ("DPP", "AL", 30000, 40, "Acil durum birikimi gibi düşündüm, düşük riskli olduğu için.", "resmi,haber"),
    ("DHS", "AL", 25000, 25, "X'te çok övülüyordu, ben de denemek istedim.", "kullanici"),
    ("DAL", "AL", 20000, 15, "Altın yükseliyor diye herkes alıyor.", "kullanici,haber"),
]


def seed(force=False):
    if not force and db.get_setting("demo_seeded") == "1":
        return False
    db.set_setting("demo_seeded", "1")
    rnd = random.Random(42)
    days = _bdays_back(90)
    for code, title, cat, bv, sv, p0, drift, vol in DEMO_FUNDS:
        db.run("""INSERT OR REPLACE INTO funds(code,title,category,buy_valor,sell_valor,twitter_query,watched,is_demo)
                  VALUES(?,?,?,?,?,?,1,1)""", (code, title, cat, bv, sv, f'"{code}" fon lang:tr'))
        p = p0
        for d in days:
            p *= 1 + drift + rnd.gauss(0, vol)
            db.run("INSERT OR REPLACE INTO prices(fund_code,date,price,source) VALUES(?,?,?,'demo')",
                   (code, d.isoformat(), round(p, 6)))
    for i, (code, st, src, title, content, ago, lvl) in enumerate(DEMO_ITEMS):
        db.run("""INSERT OR IGNORE INTO items(fund_code,source_type,source_name,title,content,url,published_at,
                  link_level,external_id,likes,retweets,is_demo) VALUES(?,?,?,?,?,?,?,?,?,?,?,1)""",
               (code, st, src, title, content, None, _ago(ago, 9 + i % 8), lvl, f"demo:{i}",
                rnd.randint(2, 300) if st == "kullanici" else None,
                rnd.randint(0, 60) if st == "kullanici" else None))
    db.fill_sentiments()
    db.process_pending_orders()
    db.log("DEMO", "Örnek veri yüklendi")
    return True


def clear():
    codes = [r["code"] for r in db.q("SELECT code FROM funds WHERE is_demo=1")]
    for c in codes:
        db.run("DELETE FROM prices WHERE fund_code=?", (c,))
        db.run("DELETE FROM orders WHERE fund_code=?", (c,))
    db.run("DELETE FROM funds WHERE is_demo=1")
    db.run("DELETE FROM items WHERE is_demo=1")
    db.log("DEMO", "Örnek veriler silindi")


def advance_day():
    """Yalnızca ÖRNEK fonlar için bir sonraki iş gününün fiyatını üretir (canlı demoda valörü göstermek için)."""
    rnd = random.Random()
    for code, title, cat, bv, sv, p0, drift, vol in DEMO_FUNDS:
        last = db.latest_price(code)
        if not last:
            continue
        nd = db.add_business_days(db.parse_date(last["date"]), 1)
        np_ = last["price"] * (1 + drift + rnd.gauss(0, vol))
        db.run("INSERT OR REPLACE INTO prices(fund_code,date,price,source) VALUES(?,?,?,'demo')",
               (code, nd.isoformat(), round(np_, 6)))
    db.process_pending_orders()
