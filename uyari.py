"""Fiyat ve haber uyarıları (Premium özelliği; prototipte herkese açık).

Uyarı türleri:
  dusus    - fon günlük olarak eşik yüzdesinden fazla düşerse
  yukselis - fon günlük olarak eşik yüzdesinden fazla yükselirse
  resmi    - fonla ilgili yeni bir resmî açıklama gelirse
  haber    - fonla ilgili yeni bir haber gelirse
Uyarılar sayfa açıldıkça kontrol edilir; e-posta veya SMS gönderilmez (pazarlama izni gerektirmez).
"""
import db

KINDS = {"dusus": "günlük düşüş", "yukselis": "günlük yükseliş", "resmi": "yeni resmî açıklama", "haber": "yeni haber",
         "fiyat_alti": "fiyat seviyenin altına inerse", "fiyat_ustu": "fiyat seviyenin üstüne çıkarsa"}
FIYAT = ("fiyat_alti", "fiyat_ustu")
GUEST_MAX = 10


def _now():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _max_item(code, kind):
    r = db.q("SELECT MAX(id) m FROM items WHERE fund_code=? AND source_type=?", (code, kind), one=True)
    return str(r["m"] or 0)


def ekle(owner, code, kind, threshold=None):
    if kind not in KINDS:
        return "Geçersiz uyarı türü."
    if kind in FIYAT:
        try:
            threshold = float(str(threshold).replace(",", "."))
        except (TypeError, ValueError):
            return "Fiyat seviyesi sayı olmalı."
        if threshold <= 0:
            return "Fiyat seviyesi sıfırdan büyük olmalı."
        last = ""
    elif kind in ("dusus", "yukselis"):
        try:
            threshold = abs(float(str(threshold).replace(",", ".")))
        except (TypeError, ValueError):
            return "Eşik yüzdesi sayı olmalı."
        if not 0.1 <= threshold <= 50:
            return "Eşik %0,1 ile %50 arasında olmalı."
        last = ""
    else:
        threshold = None
        last = _max_item(code, kind)
    if db.q("SELECT 1 FROM alerts WHERE owner=? AND fund_code=? AND kind=? AND active=1 AND IFNULL(threshold,0)=?",
            (owner, code, kind, threshold or 0), one=True):
        return "Bu uyarı zaten kurulu."
    db.run("INSERT INTO alerts(owner,fund_code,kind,threshold,created_at,last_key,active) VALUES(?,?,?,?,?,?,1)",
           (owner, code, kind, threshold, _now(), last))
    kontrol(owner)
    return None


def kontrol(owner):
    """Sahibin aktif uyarılarını değerlendirir; koşul sağlanırsa bildirim oluşturur. Aynı gün/kayıt için bir kez."""
    for a in db.q("SELECT * FROM alerts WHERE owner=? AND active=1", (owner,)):
        code, kind = a["fund_code"], a["kind"]
        if kind in FIYAT:
            lp = db.q("SELECT date, price FROM prices WHERE fund_code=? AND price>0 ORDER BY date DESC LIMIT 1", (code,), one=True)
            if not lp or a["last_key"] == lp["date"] or a["created_at"][:10] > lp["date"]:
                continue
            hit = lp["price"] <= a["threshold"] if kind == "fiyat_alti" else lp["price"] >= a["threshold"]
            if hit:
                d = lp["date"]
                fy = f"{lp['price']:.6f}".replace(".", ",")
                sev = f"{a['threshold']:.6f}".replace(".", ",")
                txt = (f"{code}, {d[8:10]}.{d[5:7]}.{d[:4]} fiyatı ₺{fy}: belirlediğin ₺{sev} seviyesinin "
                       f"{'altına indi' if kind == 'fiyat_alti' else 'üstüne çıktı'}.")
                _bildir(owner, a, txt)
                db.run("UPDATE alerts SET last_key=?, active=0 WHERE id=?", (d, a["id"]))   # tek seferlik
            continue
        if kind in ("dusus", "yukselis"):
            rows = db.q("SELECT date, price FROM prices WHERE fund_code=? AND price>0 ORDER BY date DESC LIMIT 2", (code,))
            if len(rows) < 2 or a["last_key"] == rows[0]["date"]:
                continue
            ch = (rows[0]["price"] / rows[1]["price"] - 1) * 100
            hit = ch <= -a["threshold"] if kind == "dusus" else ch >= a["threshold"]
            if hit:
                yon = "düştü" if ch < 0 else "yükseldi"
                d = rows[0]["date"]
                pct = f"{abs(ch):.2f}".replace(".", ",")
                esik = f"{a['threshold']:g}".replace(".", ",")
                txt = f"{code}, {d[8:10]}.{d[5:7]}.{d[:4]} fiyatında günlük %{pct} {yon} (uyarı eşiğin %{esik})."
                _bildir(owner, a, txt)
                db.run("UPDATE alerts SET last_key=? WHERE id=?", (rows[0]["date"], a["id"]))
        else:
            new = db.q("SELECT id, title, content FROM items WHERE fund_code=? AND source_type=? AND id>? ORDER BY id",
                       (code, kind, int(a["last_key"] or 0)))
            if new:
                t = (new[-1]["title"] or new[-1]["content"] or "")[:90]
                lbl = "resmî açıklama" if kind == "resmi" else "haber"
                txt = f"{code} için {len(new)} yeni {lbl}: “{t}”" if len(new) == 1 else \
                      f"{code} için {len(new)} yeni {lbl}. Sonuncusu: “{t}”"
                _bildir(owner, a, txt)
                db.run("UPDATE alerts SET last_key=? WHERE id=?", (str(new[-1]["id"]), a["id"]))


def _bildir(owner, a, text):
    db.run("INSERT INTO notifications(owner,alert_id,fund_code,kind,text,created_at,read) VALUES(?,?,?,?,?,?,0)",
           (owner, a["id"], a["fund_code"], a["kind"], text, _now()))


def ozet(owner, limit=6):
    unread = db.q("SELECT COUNT(*) c FROM notifications WHERE owner=? AND read=0", (owner,), one=True)["c"]
    last = [dict(r) for r in db.q("SELECT * FROM notifications WHERE owner=? ORDER BY id DESC LIMIT ?", (owner, limit))]
    return {"unread": unread, "last": last}
