"""TEFAS fiyat toplayıcı - açık kaynaklı tefas-crawler kütüphanesi ile çalışır.

Not: TEFAS'ın uç noktaları resmî olarak belgelenmiş ticari bir API değildir; TEFAS'ın
herkese açık web sitesinin kendi kullandığı adreslerdir. Prototip için yeterlidir;
ticari kullanım için Takasbank ile anlaşma gerekir. Az ve seyrek istek yapılır.
"""
from datetime import date, timedelta

import db


def _crawler():
    from tefas import Crawler
    return Crawler()


def _title_of(row):
    for k in ("fonUnvan", "fonAdi", "fonUnvani", "unvan"):
        if row.get(k):
            return row[k]
    for k, v in row.items():
        if "unvan" in k.lower() and v:
            return v
    return ""


def refresh_fund_list():
    """TEFAS'taki yatırım (YAT) ve emeklilik (EMK) fonlarının kod + ad listesini çekip saklar."""
    c = _crawler()
    total = 0
    for kind in ("YAT", "EMK"):
        payload = {
            "dil": "TR", "fonTipi": kind, "kurucuKodu": None, "sfonTurKod": None, "fonTurAciklama": None,
            "islem": 1, "fonTurKod": None, "fonGrubu": None, "donemGetiri1a": "1", "donemGetiri3a": "1",
            "donemGetiri6a": "1", "donemGetiri1y": "1", "donemGetiriyb": "1", "donemGetiri3y": "1",
            "donemGetiri5y": "1", "basTarih": None, "bitTarih": None, "calismaTipi": 2, "getiriOrani": "1",
        }
        rows = c._do_post(c.list_endpoint, payload)
        for r in rows:
            code = (r.get("fonKodu") or "").strip().upper()
            if not code:
                continue
            risk = None
            for k, v in r.items():          # TEFAS cevabında risk değeri varsa (1–7) sakla
                if "risk" in k.lower():
                    try:
                        risk = int(float(v)) if v not in (None, "") and 1 <= int(float(v)) <= 7 else None
                    except (TypeError, ValueError):
                        risk = None
            db.run("INSERT OR REPLACE INTO tefas_funds(code,title,kind,type_desc,risk) VALUES(?,?,?,?,?)",
                   (code, _title_of(r), kind, r.get("fonTurAciklama") or "", risk))
            total += 1
    db.set_setting("tefas_list_updated", date.today().isoformat())
    db.log("TEFAS", f"Fon listesi güncellendi: {total} fon")
    return total


_TR_LOWER = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")
_ASCII = str.maketrans("ıişğüöçâî", "iisguocai")


def _fold(s):
    """Türkçe büyük/küçük harf ve şapka farklarını yok sayan arama biçimi."""
    return (s or "").translate(_TR_LOWER).lower().translate(_ASCII)


def search_funds(term, limit=30):
    words = _fold(term).split()
    if not words:
        return []
    out = []
    for r in db.q("SELECT * FROM tefas_funds ORDER BY code"):
        hay = _fold(r["code"]) + " " + _fold(r["title"])
        if all(w in hay for w in words):
            out.append(r)
    exact = _fold(term.strip())
    out.sort(key=lambda r: (_fold(r["code"]) != exact, r["code"]))
    return out[:limit]


import threading
_GUEST_LOCK = threading.Lock()


def _is_guest_request():
    try:
        from flask import g, has_request_context
        return has_request_context() and g.get("guest", False)
    except Exception:  # noqa
        return False


def collect_prices(code, days=120):
    """Misafir ziyaretçiler aynı anda en fazla bir TEFAS isteği tetikleyebilir; o sırada meşgulse
    sayfa elde olan verilerle açılır (60 kişi aynı anda girse bile TEFAS'a yüklenilmez)."""
    if _is_guest_request():
        if not _GUEST_LOCK.acquire(blocking=False):
            raise RuntimeError("TEFAS şu an meşgul, birazdan sayfayı yenile")
        try:
            return _collect_prices(code, days)
        finally:
            _GUEST_LOCK.release()
    return _collect_prices(code, days)


def _collect_prices(code, days=120):
    c = _crawler()
    end = date.today()
    start = end - timedelta(days=days)
    df = c.fetch(start=start.isoformat(), end=end.isoformat(), name=code.upper(),
                 columns=["date", "code", "title", "price"])
    if df is None or df.empty:
        db.log("TEFAS", f"{code}: fiyat bulunamadı (fon kodu doğru mu?)")
        return 0
    count = 0
    title = None
    for _, r in df.iterrows():
        if r.get("price") is None:
            continue
        title = r.get("title") or title
        db.run("INSERT OR REPLACE INTO prices(fund_code,date,price,source) VALUES(?,?,?, 'tefas')",
               (code.upper(), str(r["date"])[:10], float(r["price"])))
        count += 1
    if title:
        db.run("UPDATE funds SET title=? WHERE code=? AND (title IS NULL OR title='' OR title=code)",
               (title, code.upper()))
    db.process_pending_orders()
    db.log("TEFAS", f"{code}: {count} günlük fiyat kaydedildi")
    return count


def connection_test():
    """Adım adım bağlantı testi; her adımın sonucunu döndürür."""
    steps = []
    try:
        import tefas  # noqa
        steps.append(("ok", f"tefas-crawler kütüphanesi kurulu (sürüm {getattr(tefas, '__version__', '?')})"))
    except Exception as e:  # noqa
        steps.append(("err", f"tefas-crawler kurulu değil: {e}. Komut: .venv\\Scripts\\python -m pip install tefas-crawler"))
        return steps
    try:
        n = refresh_fund_list()
        steps.append(("ok" if n else "err", f"TEFAS fon listesi alındı: {n} fon" if n else "TEFAS fon listesi boş döndü"))
    except Exception as e:  # noqa
        steps.append(("err", f"TEFAS fon listesine ulaşılamadı: {type(e).__name__}: {str(e)[:200]}"))
        return steps
    sample = db.q("SELECT code FROM tefas_funds WHERE kind='YAT' ORDER BY code LIMIT 1", one=True)
    if sample:
        try:
            c = _crawler()
            end = date.today()
            df = c.fetch(start=(end - timedelta(days=10)).isoformat(), end=end.isoformat(), name=sample["code"])
            if df is not None and not df.empty:
                last = df.sort_values("date").iloc[-1]
                steps.append(("ok", f"Örnek fiyat alındı: {sample['code']} · {last['date']} · {last['price']}"))
            else:
                steps.append(("err", f"{sample['code']} için son 10 günde fiyat dönmedi"))
        except Exception as e:  # noqa
            steps.append(("err", f"Fiyat çekilemedi: {type(e).__name__}: {str(e)[:200]}"))
    return steps
