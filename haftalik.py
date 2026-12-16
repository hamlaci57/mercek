"""Haftalık özet: son 7 günde portföyünde ne oldu, hangi resmî açıklamalar geldi, hangi söylentiler boşa çıktı,
hangi kararlarını gözden geçirme zamanı geldi. Her hafta bir finans okuryazarlığı ipucu da verir.

Hesaplar sistemdeki gerçek fiyat ve kayıtlardan yapılır; yatırım tavsiyesi içermez.
"""
import re
from datetime import date, timedelta

import db
import kararlar
from analiz import _tr

GUN = 7

# Söylenti kontrolü: doğrulanmamış yorumlardaki yön iddiaları
DUSUS = r"düşecek|düşüş devam|çakılacak|batacak|eriyecek|dibe vur|çökecek|hemen çıkın|kaçın"
YUKSELIS = r"yükselecek|uçacak|patlayacak|katlayacak|roket|kaçırmayın|toplayın"

IPUCLARI = [
    ("Reel getiri", "Fonun %30 kazandırdıysa ama aynı dönemde fiyatlar %25 arttıysa satın alma gücün yaklaşık %4 artmıştır. "
                    "Getiriyi hep aynı dönemin enflasyonuyla birlikte düşün."),
    ("Valör (T+n)", "Fon emirleri borsadaki gibi anında gerçekleşmez. T+2 bir fonda satış parası iki iş günü sonra hesabına geçer; "
                    "acil ihtiyacın olacak parayı uzun valörlü fonda tutma."),
    ("Çeşitlendirme", "Farklı kodlu ama aynı türdeki fonlar genelde birlikte hareket eder. Gerçek çeşitlendirme, farklı etkenlere "
                      "bağlı türleri (para piyasası, altın, hisse gibi) birlikte tutmaktır."),
    ("Risk değeri", "1–7 arası risk değeri fonun geçmişte ne kadar dalgalandığını gösterir. 7 'kötü fon' demek değildir; "
                    "kısa vadede sert inip çıkabileceği anlamına gelir."),
    ("Söylenti ile resmî bilgi", "Bir iddiayı görünce önce kaynağına bak: KAP'ta fonun ya da şirketin resmî açıklaması var mı? "
                                 "'İçeriden duydum' cümlesinin arkasında genelde bir kaynak yoktur."),
    ("Geçmiş getiri", "Bir fonun geçen yıl çok kazandırmış olması bu yıl da kazandıracağı anlamına gelmez. Geçmiş getiri, "
                      "fonun nasıl davrandığını anlamak içindir; geleceğin garantisi değildir."),
    ("Yönetim ücreti", "Fonun yönetim ücreti fiyattan her gün kesilir; görünmez ama getiriyi azaltır. Aynı türde iki fonu "
                       "karşılaştırırken izahnamedeki ücret oranlarına da bak."),
    ("Panik satışı", "Sert bir düşüş gününde satmak zararı kesinleştirir. Satmadan önce düşüşün nedenine (resmî açıklama mı, "
                     "piyasanın geneli mi?) ve paranın vadesine bak."),
]


def _fiyat(code, d):
    r = db.q("SELECT date, price FROM prices WHERE fund_code=? AND price>0 AND date<=? ORDER BY date DESC LIMIT 1",
             (code, d), one=True)
    return (r["date"], r["price"]) if r else (None, None)


def _hareket(pozisyonlar, d0, d1):
    """pozisyonlar: [{'code','units','src'}]. Her fonun d0→d1 fiyat değişimi ve TL etkisi."""
    satir = []
    for p in pozisyonlar:
        _, a = _fiyat(p["code"], d0)
        db_, b = _fiyat(p["code"], d1)
        if not a or not b:
            continue
        satir.append({"code": p["code"], "src": p["src"], "pct": (b / a - 1) * 100, "tl": p["units"] * (b - a),
                      "deger": p["units"] * b, "tarih": db_})
    return satir


def soylenti_kontrol(codes, d0, d1, limit=4):
    """Doğrulanmamış yorumlardaki yön iddialarını, iddiadan sonra fon fiyatının ne yaptığıyla karşılaştırır."""
    if not codes:
        return []
    ph = ",".join("?" * len(codes))
    rows = [dict(r) for r in db.q(
        f"SELECT * FROM items WHERE source_type='kullanici' AND fund_code IN ({ph}) AND substr(published_at,1,10)>=? "
        f"AND substr(published_at,1,10)<=? ORDER BY published_at DESC", (*codes, d0, d1))]
    out = []
    for r in rows:
        t = (r["content"] or r["title"] or "").translate(str.maketrans("İIŞĞÜÖÇ", "iışğüöç")).lower()
        yon = "dusus" if re.search(DUSUS, t) else "yukselis" if re.search(YUKSELIS, t) else None
        if not yon:
            continue
        g = r["published_at"][:10]
        _, a = _fiyat(r["fund_code"], g)
        dn, b = _fiyat(r["fund_code"], d1)
        if not a or not b or dn <= g:
            continue
        ch = (b / a - 1) * 100
        tuttu = (ch < -0.5) if yon == "dusus" else (ch > 0.5)
        out.append({**r, "yon": yon, "ch": ch, "tuttu": tuttu, "son": dn})
        if len(out) >= limit:
            break
    return out


def hazirla(owner, sanal_hold, banka_hold, benim, ornek_banka=False):
    """sanal_hold: portfolio_state holdings; banka_hold: Fonlarım satırları (misafirde örnek); benim: fon kodları."""
    bugun = date.today()
    d1, d0 = bugun.isoformat(), (bugun - timedelta(days=GUN)).isoformat()
    poz = [{"code": h["code"], "units": h["units"], "src": "Sanal"} for h in sanal_hold] + \
          [{"code": h["code"], "units": h["units"], "src": "Banka (örnek)" if ornek_banka else "Banka"}
           for h in banka_hold if h.get("units") and not h.get("tasfiye")]
    har = _hareket(poz, d0, d1)
    gruplar = {}
    for h in har:
        g = gruplar.setdefault(h["src"], {"src": h["src"], "tl": 0.0, "deger": 0.0})
        g["tl"] += h["tl"]
        g["deger"] += h["deger"]
    for g in gruplar.values():
        bas = g["deger"] - g["tl"]
        g["pct"] = g["tl"] / bas * 100 if bas else 0
    toplam_tl = sum(h["tl"] for h in har)
    codes = sorted(set(benim) | {h["code"] for h in har})
    ph = ",".join("?" * len(codes)) if codes else "''"
    resmi = [dict(r) for r in db.q(
        f"SELECT * FROM items WHERE source_type='resmi' AND fund_code IN ({ph}) AND substr(published_at,1,10)>=? "
        f"ORDER BY published_at DESC LIMIT 6", (*codes, d0))] if codes else []
    haber = [dict(r) for r in db.q(
        f"SELECT * FROM items WHERE source_type='haber' AND (fund_code IN ({ph}) OR fund_code IS NULL) "
        f"AND substr(published_at,1,10)>=? ORDER BY fund_code IS NULL, published_at DESC LIMIT 4", (*codes, d0))] \
        if codes else [dict(r) for r in db.q("SELECT * FROM items WHERE source_type='haber' AND substr(published_at,1,10)>=? "
                                             "ORDER BY published_at DESC LIMIT 4", (d0,))]
    soy = soylenti_kontrol(codes, (bugun - timedelta(days=30)).isoformat(), d1)
    kar = kararlar.liste(owner)
    bekleyen = [k for k in kar if k["zamani"]]
    valor = [dict(o) for o in db.q("SELECT * FROM orders WHERE COALESCE(owner,'me')=? AND status='BEKLIYOR' "
                                   "ORDER BY exec_date", (owner,))]
    bildirim = [dict(n) for n in db.q("SELECT * FROM notifications WHERE owner=? AND substr(created_at,1,10)>=? "
                                      "AND kind NOT IN ('haftalik','karar') ORDER BY id DESC LIMIT 5", (owner, d0))]
    hafta = bugun.isocalendar()[1]
    ipucu = IPUCLARI[hafta % len(IPUCLARI)]
    return {"d0": d0, "d1": d1, "hareket": sorted(har, key=lambda h: h["tl"]), "gruplar": list(gruplar.values()),
            "toplam_tl": toplam_tl, "resmi": resmi, "haber": haber, "soylenti": soy, "bekleyen": bekleyen,
            "valor": valor, "bildirim": bildirim, "ipucu": ipucu, "hafta": hafta,
            "bos": not har and not resmi and not haber}


def bildirim_olustur(owner):
    """Haftada bir 'Haftalık özetin hazır' ve 30 günü dolan her karar için bir kez bildirim."""
    bugun = date.today()
    yil, hafta, _ = bugun.isocalendar()
    anahtar = yil * 100 + hafta          # hafta başına tek bildirim (alert_id alanında tutulur)
    if not db.q("SELECT 1 FROM notifications WHERE owner=? AND kind='haftalik' AND alert_id=?",
                (owner, anahtar), one=True):
        db.run("INSERT INTO notifications(owner, alert_id, fund_code, kind, text, created_at) VALUES(?,?,?,?,?,?)",
               (owner, anahtar, None, "haftalik", "Haftalık özetin hazır: son 7 günde fonlarında ne oldu?",
                bugun.isoformat()))
    for k in kararlar.liste(owner):
        if k["zamani"] and k["gecen"] <= kararlar.GUN_TAM + 7 and not db.q("SELECT 1 FROM notifications WHERE owner=? AND kind='karar' AND alert_id=?",
                                    (owner, k["id"]), one=True):
            db.run("INSERT INTO notifications(owner, alert_id, fund_code, kind, text, created_at) VALUES(?,?,?,?,?,?)",
                   (owner, k["id"], k["fund_code"], "karar",
                    f"{k['fund_code']} {'alım' if k['side'] == 'AL' else 'satış'} kararının üzerinden 30 gün geçti: "
                    "o gün ne düşünmüştün, sonra ne oldu?", bugun.isoformat()))
