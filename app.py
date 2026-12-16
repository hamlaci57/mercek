"""MERCEK - prototip web uygulaması.
Çalıştırmak için: baslat.bat (Windows) ya da baslat.sh (Mac/Linux). Tarayıcıda http://127.0.0.1:5000
"""
import csv
import io
import re
from datetime import datetime

from flask import Flask, Response, flash, jsonify, redirect, render_template, request, session, url_for

import db
import demo_veri
import duygu
import haber_arsivi
import mercek_ai
import analiz
import evreler
import enflasyon
import dagilim
import haftalik
import kararlar
import okuryazarlik
import uyari

import os
import shutil

# Sunucu (internet) sürümü: MERCEK_DEMO=1 iken herkes misafirdir; Fonlarım yalnızca örnek portföyü gösterir.
DEMO = os.environ.get("MERCEK_DEMO") == "1"

app = Flask(__name__, template_folder=".", static_folder=None)

# Düz paket: sayfa şablonları ve tasarım dosyaları ana klasörde. Yalnızca bu dosyalar dışarı verilir.
_STATIC_OK = {"style.css", "form.js", "kenar.js", "grafik.js", "ikon-192.png", "ikon-512.png", "ikon-apple.png", "ikon-maskable.png", "logo.svg", "logo-koyu.svg", "logo-tek-renk.svg"}


@app.route("/static/<path:filename>", endpoint="static")
def _static(filename):
    from flask import abort, send_from_directory
    if filename not in _STATIC_OK:
        abort(404)
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), filename)

app.secret_key = os.environ.get("SECRET_KEY", "mercek-prototip-yerel")
if DEMO and not os.path.exists(db.DB_PATH):
    _seed = os.path.join(db.BASE_DIR, "veri_demo", "mercek_demo.db")
    if not os.path.exists(_seed):
        _seed = os.path.join(db.BASE_DIR, "mercek_demo.db")
    if os.path.exists(_seed):
        os.makedirs(os.path.dirname(db.DB_PATH), exist_ok=True)
        shutil.copy(_seed, db.DB_PATH)
db.init()
haber_arsivi.load()

SOURCE_LABELS = mercek_ai.LABELS
LEVEL_LABELS = {"dogrudan": "Doğrudan fonla ilgili", "portfoy": "Portföy bağlantılı (gecikmeli olabilir)",
                "dolayli": "Dolaylı (sektör / piyasa)"}
CATEGORIES = ["Para Piyasası", "Hisse Senedi", "Altın", "Borçlanma Araçları", "Karma / Değişken",
              "Katılım", "Serbest", "Diğer"]


@app.template_filter("tl")
def tl(v, digits=2):
    if v is None:
        return "-"
    s = f"{v:,.{digits}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


@app.template_filter("pct")
def pct(v):
    if v is None:
        return "-"
    return ("+" if v >= 0 else "") + f"{v:.2f}".replace(".", ",") + "%"


def sym(category):
    """Fon kategorisine göre simge ve renk sınıfı."""
    c = (category or "").lower()
    if "para" in c:
        return "◉", "sym-para"
    if "altın" in c or "maden" in c:
        return "✦", "sym-altin"
    if "borç" in c:
        return "≋", "sym-borc"
    if "hisse" in c:
        return "↗", "sym-hisse"
    return "◈", "sym-diger"


def data_status():
    r = db.q("SELECT MAX(p.date) d FROM prices p JOIN funds f ON f.code=p.fund_code WHERE f.is_demo=0", one=True)
    if r and r["d"]:
        d = r["d"]
        return {"real": True, "text": f"TEFAS · son fiyat {d[8:10]}.{d[5:7]}.{d[:4]}"}
    return {"real": False, "text": "Örnek veri gösteriliyor"}


_AUTO = {"started": False, "running": False}


def otomatik_guncelle(force=False):
    """Günde bir kez takip edilen fonların fiyatlarını, birkaç saatte bir de haberleri günceller."""
    import threading

    def is_():
        _AUTO["running"] = True
        try:
            now = datetime.now()
            # TEFAS fon listesi (Fonları keşfet araması için): boşsa ya da 7 günden eskiyse yenile
            try:
                from toplayicilar import tefas as _tf
                son_liste = db.get_setting("tefas_list_updated")
                bos = db.q("SELECT COUNT(*) c FROM tefas_funds", one=True)["c"] == 0
                if bos or not son_liste or (now - datetime.strptime(son_liste[:10], "%Y-%m-%d")).days >= 7:
                    db.log("OTOMATİK", f"TEFAS fon listesi: {_tf.refresh_fund_list()} fon")
            except Exception as e:  # noqa
                db.log("HATA", f"TEFAS fon listesi alınamadı: {e}")
            if DEMO:
                _ornek_hazirla()
            if force or db.get_setting("fiyat_otomatik_tarih") != now.strftime("%Y-%m-%d"):
                from toplayicilar import tefas
                n = 0
                for f in db.q("SELECT code FROM funds WHERE watched=1 AND is_demo=0"):
                    has = db.q("SELECT COUNT(*) c FROM prices WHERE fund_code=? AND source='tefas'",
                               (f["code"],), one=True)["c"]
                    try:
                        tefas.collect_prices(f["code"], days=14 if has > 20 else 120)
                        n += 1
                    except Exception as e:  # noqa
                        db.log("HATA", f"Otomatik fiyat {f['code']}: {e}")
                db.process_pending_orders()
                db.set_setting("fiyat_otomatik_tarih", now.strftime("%Y-%m-%d"))
                db.log("OTOMATİK", f"{n} fonun fiyatı güncellendi")
            son = db.get_setting("haber_son_guncelleme")
            if force or not son or (now - datetime.strptime(son, "%Y-%m-%d %H:%M")).total_seconds() > 3600:
                from toplayicilar import haberler
                try:
                    r = haberler.fetch_all()
                    db.log("OTOMATİK", f"Haberler güncellendi: {r if not isinstance(r, tuple) else r[:2]}")
                except Exception as e:  # noqa
                    db.log("HATA", f"Haberler alınamadı: {e}")
        except Exception as e:  # noqa
            db.log("HATA", f"Otomatik güncelleme: {e}")
        finally:
            _AUTO["running"] = False

    if _AUTO["running"]:
        return False
    threading.Thread(target=is_, daemon=True).start()
    return True


@app.post("/guncelle")
def guncelle():
    if otomatik_guncelle(force=True):
        flash("Fiyatlar ve haberler arka planda güncelleniyor; birkaç saniye sonra sayfayı yenile.", "ok")
    else:
        flash("Güncelleme zaten sürüyor.", "ok")
    return redirect(request.referrer or url_for("anasayfa"))


@app.post("/haberler/guncelle")
def haberler_guncelle():
    import time
    from toplayicilar import haberler
    if is_guest() and time.time() - _AUTO.get("haber_manual", 0) < 300:
        flash("Haberler birkaç dakika önce güncellendi; biraz sonra tekrar deneyebilirsin.", "ok")
        return redirect(request.referrer or url_for("gundem"))
    _AUTO["haber_manual"] = time.time()
    added, seen, errors = haberler.fetch_all()
    db.log("HABER", f"Elle güncelleme: {seen} tarandı, {added} eklendi, hata: {errors}")
    flash(f"{seen} haber tarandı, fonlarla ilgili {added} yeni haber gündeme eklendi."
          + (f" Ulaşılamayan kaynak: {', '.join(errors)}." if errors else ""), "ok" if seen else "err")
    return redirect(request.referrer or url_for("gundem"))


# ------------------------------------------------------------------ Misafir (paylaşım linki) görünümü
# paylas.bat ile açılan internet linkinden gelenler "misafir"dir: siteyi gezip Mercek AI'ya soru sorabilir,
# ama banka verilerini (Fonlarım), Veri yönetimini, Profili göremez ve hiçbir şeyi değiştiremez.
GUEST_PAGES = {"anasayfa", "fonlar", "fon", "gundem", "ai", "hakkinda", "portfoy", "api_fiyat", "static", "fonlarim",
               "api_kenar", "api_kenar_ara", "uyarilar", "uyari_ekle", "uyari_sil", "bildirim_okundu", "test",
               "karsilastir", "profil", "pwa_manifest", "pwa_sw", "haftalik_ozet", "karar_ders",
               "emir", "emir_iptal", "portfoy_sifirla", "veri_tefas_ekle", "haberler_guncelle"}
# Misafir de: Mercek AI'ya soru sorabilir, fonu takibe alabilir ve KENDİ sanal portföyünde deneme yapabilir.
GUEST_POST = {"ai", "emir", "emir_iptal", "portfoy_sifirla", "veri_tefas_ekle", "haberler_guncelle", "karar_ders",
              "uyari_ekle", "uyari_sil", "bildirim_okundu", "test"}
GUEST_MAX_WATCH = 150


# Misafirler Fonlarım (banka) sayfasını ÖRNEK bir portföyle görür. Kurgusal tutarlar, gerçek TEFAS fiyatları:
# "30 gün önce bu bankalarda bu tutarlarda fon alınmış olsaydı bugün ne durumda olurdu?" Kimsenin gerçek verisi değildir.
ORNEK_BANKA = [("ZPC", "Ziraat Bankası", 25000), ("TTE", "İş Bankası", 15000), ("AFT", "Akbank", 10000)]
ORNEK_GUN = 30


def _ornek_hazirla():
    """Sunucu sürümünde örnek portföydeki fonların takipte ve fiyatlarının mevcut olmasını sağlar."""
    from toplayicilar import tefas
    for code, _b, _t in ORNEK_BANKA:
        try:
            if not db.q("SELECT 1 FROM tefas_funds WHERE code=?", (code,), one=True):
                continue
            ensure_fund(code)
            n = db.q("SELECT COUNT(*) c FROM prices WHERE fund_code=? AND price>0", (code,), one=True)["c"]
            if n < 20:
                tefas.collect_prices(code, days=120)
        except Exception as e:  # noqa
            db.log("HATA", f"Örnek portföy {code}: {e}")


def _ornek_holdings():
    from datetime import timedelta
    gun0 = (datetime.now() - timedelta(days=ORNEK_GUN)).strftime("%Y-%m-%d")
    out = []
    for code, bank, tutar in ORNEK_BANKA:
        lp = db.last_positive_price(code)
        p0 = db.q("SELECT date, price FROM prices WHERE fund_code=? AND price>0 AND date<=? ORDER BY date DESC LIMIT 1",
                  (code, gun0), one=True) or \
            db.q("SELECT date, price FROM prices WHERE fund_code=? AND price>0 ORDER BY date LIMIT 1", (code,), one=True)
        if not lp or not p0:
            continue
        fund = db.q("SELECT title, category, star, color FROM funds WHERE code=?", (code,), one=True)
        units = tutar / p0["price"]
        value = units * lp["price"]
        out.append({"code": code, "bank": bank, "title": fund["title"] if fund else code, "tasfiye": False,
                    "star": False, "color": None, "category": fund["category"] if fund else "Diğer",
                    "units": units, "cost": float(tutar), "price": lp["price"], "price_date": lp["date"],
                    "value": value, "pl": value - tutar, "pl_pct": (value / tutar - 1) * 100,
                    "n": 1, "last": p0["date"], "alis_tarihi": p0["date"]})
    return out


def owner_id():
    """Sanal portföy sahibi: site sahibi 'me', her misafir tarayıcısı kendi kimliği (çerez)."""
    if not is_guest():
        return "me"
    import uuid
    if "vid" not in session:
        session["vid"] = uuid.uuid4().hex[:16]
        session.permanent = True
    return "g:" + session["vid"]


def is_guest():
    if DEMO:
        return True
    host = (request.host or "").split(":")[0]
    return bool(request.headers.get("Cf-Connecting-Ip") or request.headers.get("X-Forwarded-For")) \
        or host not in ("127.0.0.1", "localhost")


def _periyodik_guncelle():
    """Site açıkken en fazla 30 dakikada bir kontrol eder; fiyatlar günde bir, haberler 3 saatte bir yenilenir."""
    import time
    if time.time() - _AUTO.get("last", 0) > 1800:
        _AUTO["started"] = True
        _AUTO["last"] = time.time()
        otomatik_guncelle()


@app.before_request
def karsilama():
    """İlk açılışta adını soran karşılama ekranı (şifre yok: yerel, tek kullanıcılı prototip)."""
    if request.endpoint in ("static", None):
        return None
    if is_guest():
        from flask import g
        g.guest = True
        _periyodik_guncelle()
        ok = request.endpoint in GUEST_PAGES and (request.method == "GET" or request.endpoint in GUEST_POST)
        if not ok:
            flash("Misafir görünümündesin: bu bölüm kapalı ve değişiklik yapılamaz. Siteyi gezebilir, "
                  "fonları inceleyebilir ve Mercek AI'ya soru sorabilirsin.", "err")
            ref = request.referrer if request.method == "POST" and request.referrer else None
            return redirect(ref or url_for("anasayfa"))
        return None
    if request.endpoint in ("hosgeldin", "pwa_manifest", "pwa_sw", "static"):
        return None
    _periyodik_guncelle()
    if not db.get_setting("kullanici_adi"):
        return redirect(url_for("hosgeldin"))
    return None


def _initials(name):
    parts = [p for p in (name or "").split() if p]
    return "".join({"i": "İ", "ı": "I"}.get(p[0], p[0].upper()) for p in parts[:2]) or "?"


@app.route("/hosgeldin", methods=["GET", "POST"])
def hosgeldin():
    if request.method == "POST":
        ad = (request.form.get("ad") or "").strip()[:40]
        if ad:
            db.set_setting("kullanici_adi", ad)
            return redirect(url_for("anasayfa"))
        flash("Adını yaz.", "err")
    return render_template("hosgeldin.html", ad=db.get_setting("kullanici_adi"))


@app.route("/profil", methods=["GET", "POST"])
def profil():
    if request.method == "POST":
        ad = (request.form.get("ad") or "").strip()[:40]
        if ad:
            db.set_setting("kullanici_adi", ad)
            flash("Adın güncellendi.", "ok")
        for k in TAG_COLORS:
            if f"etiket_{k}" in request.form:
                db.set_setting(f"etiket_{k}", (request.form.get(f"etiket_{k}") or "").strip()[:30] or TAG_COLORS[k][1])
        if any(f"etiket_{k}" in request.form for k in TAG_COLORS):
            flash("Renk anlamları kaydedildi.", "ok")
        return redirect(url_for("profil"))
    import banka_pdf
    if not db.get_setting("ilk_giris") and not is_guest():
        db.set_setting("ilk_giris", db.today().isoformat())
    me = owner_id()
    orders = [dict(o) for o in db.q("SELECT * FROM orders WHERE COALESCE(owner,'me')=? AND status!='IPTAL' "
                                    "ORDER BY id DESC", (me,))]
    state = db.portfolio_state(me)
    misafir = is_guest()
    bank = [] if misafir else banka_pdf.holdings()
    stats = {
        "takip": db.q("SELECT COUNT(*) c FROM funds WHERE watched=1 AND is_demo=0", one=True)["c"],
        "banka_fon": len(bank),
        "emir": len(orders),
        "yorum": db.q("SELECT COUNT(*) c FROM items WHERE source_type='kullanici' AND is_demo=0", one=True)["c"],
        "etiket": db.q("SELECT COUNT(*) c FROM funds WHERE star=1 OR color IS NOT NULL", one=True)["c"],
    }
    # Kararlarda kaynak kullanımı
    n = len(orders)
    basis = {k: sum(1 for o in orders if k in (o["sources"] or "").split(",")) for k in ["resmi", "haber", "kullanici", "ai"]}
    no_source = sum(1 for o in orders if not (o["sources"] or "").strip())
    # Risk ve çeşitlendirme: banka + sanal portföy, değere göre ağırlıklı
    pos = [(h["code"], h["category"], h["value"] or 0, "Banka") for h in bank] + \
          [(h["code"], h["category"], h["value"] or 0, "Sanal") for h in state["holdings"]]
    total = sum(v for _, _, v, _ in pos) or 0
    risk_w, risk_v, cats = 0.0, 0.0, {}
    for code, cat, v, _src in pos:
        r = _risk_of(code)
        if r and v > 0:
            risk_w += v
            risk_v += v * r["level"]
        cats[cat or "Diğer"] = cats.get(cat or "Diğer", 0) + v
    avg_risk = round(risk_v / risk_w, 1) if risk_w else None
    cat_list = sorted(((c, v / total * 100) for c, v in cats.items() if total), key=lambda x: -x[1])
    risk_txt = None
    if avg_risk is not None:
        risk_txt = ("düşük riskli, dalgalanması az fonlara" if avg_risk < 3 else
                    "orta riskli fonlara" if avg_risk < 5.5 else "yüksek riskli, dalgalanması güçlü fonlara")
    quiz = okuryazarlik.gecmis(me)
    steps = [
        ("Bir fonu takibe al", stats["takip"] > 0, url_for("fonlar")),
    ] + ([] if misafir else [
        ("Bir fona yıldız ya da renk etiketi ver", stats["etiket"] > 0, url_for("fonlar")),
        ("Banka fonlarını yükle", stats["banka_fon"] > 0, url_for("fonlarim")),
    ]) + [
        ("İlk sanal emrini ver", n > 0, url_for("portfoy")),
        ("Bir kararda resmî açıklamaya dayan", basis["resmi"] > 0, url_for("gundem")),
        ("Bir sanal satış yap", any(o["side"] == "SAT" for o in orders), url_for("portfoy")),
        ("En az iki farklı fon türüne yayıl", len(cats) >= 2, url_for("fonlar")),
        ("Finansal okuryazarlık testini çöz", quiz is not None, url_for("test")),
        ("Bir fiyat ya da haber uyarısı kur",
         db.q("SELECT 1 FROM alerts WHERE owner=?", (me,), one=True) is not None, url_for("uyarilar")),
    ]
    return render_template("profil.html", ad=db.get_setting("kullanici_adi"), stats=stats, s=state,
                           ilk=db.get_setting("ilk_giris"), basis=basis, n_orders=n, no_source=no_source,
                           avg_risk=avg_risk, risk_txt=risk_txt, cat_list=cat_list[:6], total=total,
                           bank_total=sum(h["value"] or 0 for h in bank), steps=steps,
                           son=[o for o in orders if o["note"]][:3], quiz=quiz)


def _tag_of(code):
    r = db.q("SELECT star, color FROM funds WHERE code=?", (code,), one=True)
    return {"star": bool(r and r["star"]), "color": r["color"] if r else None}


def _risk_of(code):
    import fon_profili
    return fon_profili.risk_info(code, try_fetch=False)


TAG_COLORS = {"yesil": ("#2e9e6b", "Almayı düşünüyorum"), "kirmizi": ("#c9403f", "Satmayı düşünüyorum"),
              "mavi": ("#2f6fd0", "Yakından takip et"), "sari": ("#e0a52f", "Araştıracağım")}


def tag_labels():
    return {k: {"hex": h, "ad": db.get_setting(f"etiket_{k}") or d} for k, (h, d) in TAG_COLORS.items()}


@app.post("/fon/<code>/etiket")
def fon_etiket(code):
    code = code.upper()
    if not db.q("SELECT 1 FROM funds WHERE code=?", (code,), one=True):
        ensure_fund(code)
    if "yildiz" in request.form:
        db.run("UPDATE funds SET star=1-IFNULL(star,0) WHERE code=?", (code,))
    if "renk" in request.form:
        c = request.form["renk"]
        db.run("UPDATE funds SET color=? WHERE code=?", (c if c in TAG_COLORS else None, code))
    return redirect(request.referrer or url_for("fon", code=code))


@app.post("/fon/<code>/risk")
def fon_risk(code):
    v = request.form.get("risk", "")
    db.run("UPDATE funds SET risk=? WHERE code=?", (int(v) if v.isdigit() and 1 <= int(v) <= 7 else None, code))
    flash("Risk değeri kaydedildi." if v else "Resmî risk değeri silindi; tahmini değer gösterilecek.", "ok")
    return redirect(url_for("fon", code=code))


@app.context_processor
def inject():
    return {"ENF_KAYNAK": enflasyon.KAYNAK, "SOURCE_LABELS": SOURCE_LABELS, "LEVEL_LABELS": LEVEL_LABELS, "CATEGORIES": CATEGORIES,
            "SENT_LABELS": duygu.LABELS, "sym": sym, "data_status": data_status(), "risk_of": _risk_of,
            "TAGS": tag_labels(), "tag_of": _tag_of, "auto_running": _AUTO["running"],
            "user_name": db.get_setting("kullanici_adi"), "user_initials": _initials(db.get_setting("kullanici_adi")),
            "nav": request.endpoint, "guest": is_guest(), "demo": DEMO, "notif": _notif()}


def _notif():
    try:
        uyari.kontrol(owner_id())
        return uyari.ozet(owner_id())
    except Exception as e:  # noqa
        db.log("HATA", f"Uyarı kontrolü: {e}")
        return {"unread": 0, "last": []}


def fund_card(f):
    f = dict(f)
    lp = db.latest_price(f["code"])
    f["price"] = lp["price"] if lp else None
    f["price_date"] = lp["date"] if lp else None
    f["change"] = db.change_pct(f["code"], 1)
    f["m1"] = db.change_pct(f["code"], 21)
    f["pulse"] = db.opinion_pulse(f["code"])
    f["bv"], f["sv"] = valor_of(f["code"])
    return f


def valor_of(code):
    """Fonun alım ve satım valörü (iş günü). Takipteki fonda kayıtlı değer, değilse fon türünden tahmin."""
    r = db.q("SELECT buy_valor, sell_valor FROM funds WHERE code=?", (code,), one=True)
    if r and r["buy_valor"] is not None:
        return int(r["buy_valor"]), int(r["sell_valor"])
    t = db.q("SELECT title FROM tefas_funds WHERE code=?", (code,), one=True)
    cat = guess_category(t["title"]) if t else ""
    return (0, 1) if cat == "Para Piyasası" else (1, 2)


# ------------------------------------------------------------------ Kenar paneli (Radar) API
@app.get("/api/kenar")
def api_kenar():
    """Kenar panelinde sabitlenen fonların özet bilgisi. Yalnızca okuma yapar; seçim tarayıcıda (localStorage) tutulur."""
    codes = [c.strip().upper() for c in (request.args.get("k") or "").split(",") if c.strip()][:12]
    out = []
    for c in codes:
        f = db.q("SELECT code, title, category FROM funds WHERE code=?", (c,), one=True)
        t = f or db.q("SELECT code, title FROM tefas_funds WHERE code=?", (c,), one=True)
        if not t:
            continue
        cat = (f["category"] if f else None) or guess_category(t["title"])
        lp = db.latest_price(c)
        bv, sv = valor_of(c)
        r = _risk_of(c)
        out.append({"code": c, "title": t["title"], "category": cat, "sym": sym(cat)[0], "symc": sym(cat)[1],
                    "price": lp["price"] if lp else None, "date": lp["date"] if lp else None,
                    "change": db.change_pct(c, 1) if lp else None, "m1": db.change_pct(c, 21) if lp else None,
                    "risk": r["level"] if r else None, "bv": bv, "sv": sv, "url": url_for("fon", code=c)})
    radar = [{"code": r["code"], "title": r["title"]} for r in
             db.q("SELECT code, title FROM funds WHERE watched=1 ORDER BY IFNULL(star,0) DESC, code LIMIT 40")]
    return jsonify({"items": out, "radar": radar})


@app.get("/api/kenar/ara")
def api_kenar_ara():
    from toplayicilar import tefas
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify({"items": []})
    rows = tefas.search_funds(q, limit=8)
    if not rows:
        fq = tefas._fold(q)
        rows = [r for r in db.q("SELECT code, title FROM funds") if fq in tefas._fold(r["code"] + " " + r["title"])][:8]
    return jsonify({"items": [{"code": r["code"], "title": r["title"]} for r in rows]})


# ------------------------------------------------------------------ Ana sayfa
@app.route("/")
def anasayfa():
    state = db.portfolio_state(owner_id())
    funds = [fund_card(f) for f in db.q("SELECT * FROM funds WHERE watched=1 ORDER BY IFNULL(star,0) DESC, is_demo, "
                                        "color IS NULL, code")]
    news = [dict(r) for r in db.q("SELECT * FROM items WHERE source_type IN ('resmi','haber') "
                                   "AND (fund_code IS NULL OR fund_code IN (SELECT code FROM funds WHERE watched=1)) "
                                   "ORDER BY published_at DESC LIMIT 4")]
    import banka_pdf
    bank = banka_pdf.holdings()
    bank_total = sum(h["value"] or 0 for h in bank)
    real_funds = db.q("SELECT COUNT(*) c FROM funds WHERE is_demo=0", one=True)["c"]
    n_orders = db.q("SELECT COUNT(*) c FROM orders o JOIN funds f ON f.code=o.fund_code WHERE f.is_demo=0",
                    one=True)["c"]
    n_comments = db.q("SELECT COUNT(*) c FROM items WHERE source_type='kullanici' AND is_demo=0", one=True)["c"]
    onboarding = [
        ("Fonları keşfet", "TEFAS'tan fon ara, takip listene ekle.", url_for("fonlar"), real_funds > 0),
        ("Banka fonlarını yükle", "Bankanın PDF dökümünü at, fonların otomatik gelsin.", url_for("fonlarim"), bool(bank)),
        ("Sanal olarak dene", "100.000 TL sanal bakiyeyle gerçek fiyatlardan al-sat.", url_for("portfoy"),
         n_orders > 0),
    ]
    pos = [{"code": h["code"], "value": h["value"], "src": "Sanal"} for h in state["holdings"]]
    if not is_guest():
        pos += [{"code": h["code"], "value": h["value"], "src": "Banka"} for h in bank]
    ozet = analiz.gunun_ozeti(pos, owner_id())
    _guvenli(haftalik.bildirim_olustur, owner_id())
    return render_template("anasayfa.html", s=state, funds=funds[:6], n_funds=len(funds), news=news, ozet=ozet,
                           bank=bank, bank_total=bank_total, onboarding=onboarding,
                           show_onboarding=not all(x[3] for x in onboarding), start=db.START_CASH)


# ------------------------------------------------------------------ Fonları keşfet
@app.route("/fonlar")
def fonlar():
    from toplayicilar import tefas
    ara = request.args.get("ara", "").strip()
    kat = request.args.get("kategori", "")
    watched = [fund_card(f) for f in db.q("SELECT * FROM funds WHERE watched=1 ORDER BY IFNULL(star,0) DESC, is_demo, "
                                          "color IS NULL, code")]
    if kat:
        watched = [f for f in watched if f["category"] == kat]
    renk = request.args.get("renk", "")
    if renk == "yildiz":
        watched = [f for f in watched if f.get("star")]
    elif renk:
        watched = [f for f in watched if f.get("color") == renk]
    n_list = db.q("SELECT COUNT(*) c FROM tefas_funds", one=True)["c"]
    results = []
    if ara and n_list:
        existing = {f["code"] for f in db.q("SELECT code FROM funds WHERE watched=1")}
        results = [dict(r, added=r["code"] in existing, category=guess_category(r["title"]))
                   for r in tefas.search_funds(ara)]
    cats = sorted({f["category"] for f in db.q("SELECT category FROM funds WHERE watched=1")})
    return render_template("fonlar.html", watched=watched, results=results, ara=ara, kat=kat, cats=cats, renk=renk,
                           n_list=n_list, list_updated=db.get_setting("tefas_list_updated"))


def why_text(item, watched_codes):
    if item["fund_code"] and item["fund_code"] in watched_codes:
        lvl = {"dogrudan": "doğrudan", "portfoy": "portföyündeki bir varlık üzerinden",
               "dolayli": "dolaylı olarak"}.get(item["link_level"], "")
        return f"Takip listendeki {item['fund_code']} fonuyla {lvl} ilgili olduğu için görüyorsun."
    return "Genel piyasa gündemi olduğu için görüyorsun."


# ------------------------------------------------------------------ Gündem
@app.route("/gundem")
def gundem():
    tur = request.args.get("tur", "")
    fon = request.args.get("fon", "")
    sql = "SELECT * FROM items WHERE 1=1"
    params = []
    benim = request.args.get("benim") == "1"
    my_codes = _benim_fonlarim()
    if benim:
        sql += " AND fund_code IN (%s)" % (",".join("?" * len(my_codes)) or "''")
        params += my_codes
    if tur:
        sql += " AND source_type=?"
        params.append(tur)
    if fon:
        sql += " AND fund_code=?"
        params.append(fon)
    elif not benim:
        sql += " AND (fund_code IS NULL OR fund_code IN (SELECT code FROM funds WHERE watched=1))"
    sira = request.args.get("sira", "yeni")
    sql += " ORDER BY published_at " + ("ASC" if sira == "eski" else "DESC") + " LIMIT 300"
    items = [dict(r) for r in db.q(sql, params)]
    funds = [dict(f) for f in db.q("SELECT * FROM funds WHERE watched=1 ORDER BY IFNULL(star,0) DESC, code")]
    watched = {f["code"] for f in funds}
    for it in items:
        it["why"] = why_text(it, watched)
    for f in funds:
        lp = db.latest_price(f["code"])
        f["price"] = lp["price"] if lp else None
        f["change"] = db.change_pct(f["code"], 1)
        f["pulse"] = db.opinion_pulse(f["code"])
    counts = {r["source_type"]: r["c"] for r in db.q("SELECT source_type, COUNT(*) c FROM items GROUP BY source_type")}
    return render_template("gundem.html", items=items, funds=funds, tur=tur, fon=fon, counts=counts, sira=sira,
                           benim=benim, my_codes=my_codes,
                           haber_son=db.get_setting("haber_son_guncelleme"))


def _benim_fonlarim():
    """Kullanıcının sahip olduğu fonlar: sanal portföy + (misafir değilse) banka fonları."""
    codes = [h["code"] for h in db.portfolio_state(owner_id())["holdings"]]
    if not is_guest():
        import banka_pdf
        codes += [h["code"] for h in banka_pdf.holdings()]
    return sorted(set(codes))


def _guvenli(fn, *a, **k):
    """Ek analizlerden biri hata verirse sayfa çökmesin; hata kayda geçsin, kutu gizlensin."""
    try:
        return fn(*a, **k)
    except Exception as e:  # noqa
        import traceback
        db.log("HATA", f"{getattr(fn, '__name__', fn)}: {e}\n" + traceback.format_exc()[-800:])
        return None


@app.errorhandler(500)
def hata_500(e):
    """Beklenmeyen hata: kullanıcıya sade bir sayfa, konsola/Render Logs'a ayrıntı."""
    import html
    import traceback
    orig = getattr(e, "original_exception", None) or e
    tb = "".join(traceback.format_exception(type(orig), orig, orig.__traceback__))
    print("[MERCEK] HATA " + request.path + "\n" + tb, flush=True)
    yer = [l.strip() for l in tb.splitlines() if l.strip().startswith("File ") and "site-packages" not in l]
    ozet = f"{type(orig).__name__}: {orig}"
    return (f"<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>MERCEK · hata</title><body style='font-family:system-ui;background:#f6f7f0;color:#25352c;padding:40px'>"
            f"<h2>Bir şeyler ters gitti 😕</h2><p>Bu sayfa açılırken bir hata oluştu. Bu ekranın görüntüsünü geliştiriciye iletebilirsin.</p>"
            f"<pre style='background:#fff;border:1px solid #e4e7dd;border-radius:12px;padding:14px;white-space:pre-wrap'>"
            f"Sayfa: {html.escape(request.path)}\n{html.escape(ozet)}\n{html.escape(yer[-1] if yer else '')}</pre>"
            f"<p><a href='/'>← Ana sayfaya dön</a></p>"), 500


# ------------------------------------------------------------------ Fon detay
@app.route("/fon/<code>")
def fon(code):
    code = code.upper()
    f = db.q("SELECT * FROM funds WHERE code=?", (code,), one=True)
    if not f:
        # Takipte olmayan fon: TEFAS listesindeyse sayfasını yine de göster (takibe almadan incele)
        t = db.q("SELECT * FROM tefas_funds WHERE code=?", (code,), one=True)
        if not t:
            flash(f"{code} bulunamadı. Fonları keşfet sayfasından arayabilirsin.", "err")
            return redirect(url_for("fonlar", ara=code))
        if db.q("SELECT COUNT(*) c FROM prices WHERE fund_code=?", (code,), one=True)["c"] < 2:
            try:
                from toplayicilar import tefas
                tefas.collect_prices(code)
            except Exception as e:  # noqa
                db.log("HATA", f"TEFAS {code}: {e}")
                flash("TEFAS'tan fiyat alınamadı; grafik boş görünebilir.", "err")
        cat = guess_category(t["title"])
        bv, sv = (0, 1) if cat == "Para Piyasası" else (1, 2)
        f = {"code": code, "title": t["title"], "category": cat, "buy_valor": bv, "sell_valor": sv,
             "watched": 0, "is_demo": 0, "risk": None, "tracked": False}
    else:
        f = dict(f)
        f["tracked"] = True
    series = db.price_series(code, 90)
    items = [dict(r) for r in db.q("SELECT * FROM items WHERE fund_code=? ORDER BY published_at DESC", (code,))]
    for it in items:
        it["why"] = why_text(it, {code})
    lp = db.latest_price(code)
    stats = {"d1": db.change_pct(code, 1), "w1": db.change_pct(code, 5), "m1": db.change_pct(code, 21),
             "m3": db.change_pct(code, len(series) - 1) if len(series) > 1 else None}
    state = db.portfolio_state(owner_id())
    holding = next((h for h in state["holdings"] if h["code"] == code), None)
    liquidation = any("tasfiye" in ((it["title"] or "") + " " + (it["content"] or "")).lower() for it in items)
    return render_template("fon.html", f=f, series=series, items=items, lp=lp, stats=stats, liquidation=liquidation,
                           pulse=db.opinion_pulse(code, int(request.args.get("gun", 30) or 30)),
                           summary=mercek_ai.fund_summary(code), holding=holding, cash=state["cash"],
                           gunluk=_guvenli(analiz.gunluk_ozet, code), KINDS=uyari.KINDS,
                           dagilim=_guvenli(dagilim.getir, code), tufe=enflasyon.TUFE_AYLIK,
                           olaylar=[{"d": (r["published_at"] or "")[:10], "t": r["source_type"], "b": (r["title"] or r["content"] or "")[:80]}
                                    for r in items if r["source_type"] in ("resmi", "haber") and r["published_at"]],
                           reel=_guvenli(enflasyon.fon_reel, [(r["date"], r["price"]) for r in db.q(
                               "SELECT date, price FROM prices WHERE fund_code=? AND price>0 ORDER BY date", (code,))]),
                           hist=[[r["date"], r["price"]] for r in db.q("SELECT date, price FROM prices WHERE fund_code=? "
                                                                       "AND price>0 ORDER BY date", (code,))],
                           alerts=[dict(a) for a in db.q("SELECT * FROM alerts WHERE owner=? AND fund_code=? AND active=1",
                                                         (owner_id(), code))])


# ------------------------------------------------------------------ MERCEK AI
@app.route("/ai", methods=["GET", "POST"])
def ai():
    res = None
    qtext = request.values.get("soru", "").strip()
    state = db.portfolio_state(owner_id())
    pos = [{"code": h["code"], "value": h["value"]} for h in state["holdings"]]
    if not is_guest():
        import banka_pdf
        pos += [{"code": h["code"], "value": h["value"]} for h in banka_pdf.holdings()]
    if qtext:
        res = mercek_ai.answer(qtext, guest=is_guest())
        res["pulses"] = [(c, db.opinion_pulse(c)) for c in res["funds"]]
        qn = mercek_ai.norm(qtext)
        # "Portföyüm ne kadar riskli / portföyümü açıkla"
        if ("portföy" in qn or "portfoy" in qn or "fonlarım" in qn or "fonlarim" in qn) and any(
                w in qn for w in ("risk", "açıkla", "acikla", "nasıl", "nasil", "durum", "analiz", "dağıl", "dagil",
                                  "ne kadar", "değerlendir", "anlat")):
            res["portfoy"] = analiz.portfoy_riski([dict(p) for p in pos]) or {"empty": True}
            if res.get("verdict", "").startswith("Sistemde bu soruyla eşleşen kaynak bulunamadı"):
                res["verdict"] = None
        # "AFT neden düştü / yükseldi"
        if res["funds"] and any(w in qn for w in ("neden", "niye", "niçin", "sebep", "ne oldu", "dalgalan")):
            res["neden"] = [(c, analiz.gunluk_ozet(c)) for c in res["funds"][:2]]
    return render_template("ai.html", res=res, soru=qtext, ornekler=_ai_ornekleri(pos))


def _ai_ornekleri(pos):
    """Kullanıcının fonlarına göre değişen örnek sorular."""
    out = []
    mine = [p["code"] for p in sorted(pos, key=lambda p: -(p["value"] or 0))]
    watch = [r["code"] for r in db.q("SELECT code FROM funds WHERE watched=1 AND is_demo=0 ORDER BY IFNULL(star,0) DESC, code")]
    pool = list(dict.fromkeys(mine + watch))
    if pool:
        out.append((f"{pool[0]} ne durumda", "fonunun son durumu"))
        moves = [(c, db.change_pct(c, 1)) for c in pool[:8]]
        moves = [m for m in moves if m[1] is not None]
        if moves:
            c, ch = max(moves, key=lambda m: abs(m[1]))
            out.append((f"{c} neden {'düştü' if ch < 0 else 'yükseldi'}", "bugünkü hareket"))
    if mine:
        out.append(("Portföyüm ne kadar riskli", "portföyünü açıkla"))
    if pool:
        out.append((f"T+n ne demek, {pool[-1] if len(pool) > 1 else pool[0]} valörü ne", "valör"))
    out += [("DHS fonu yarın düşecek diyorlar", "iddia sorgula"), ("en riskli fon türü nedir", "fon türleri"),
            ("ters repo nedir", "terim"), ("tasfiye ne demek", "tasfiye"),
            ("fon yatırımına yeni başlıyorum nelere bakmalıyım", "yeni başlıyorum")]
    return out[:9]


# ------------------------------------------------------------------ Sanal portföy
def learning_summary(state):
    orders = [dict(o) for o in db.q("SELECT * FROM orders WHERE status!='IPTAL' AND COALESCE(owner,'me')=?",
                                    (owner_id(),))]
    if not orders:
        return None
    basis = {"resmi": 0, "haber": 0, "kullanici": 0, "ai": 0, "yok": 0}
    only_opinion = 0
    for o in orders:
        s = [x for x in (o["sources"] or "").split(",") if x]
        if not s:
            basis["yok"] += 1
        for x in s:
            basis[x] = basis.get(x, 0) + 1
        if s and set(s) <= {"kullanici"}:
            only_opinion += 1
    cats = {}
    for h in state["holdings"]:
        cats[h["category"]] = cats.get(h["category"], 0) + h["value"]
    tot = sum(cats.values()) or 1
    cats = sorted(((k, v / tot * 100) for k, v in cats.items()), key=lambda x: -x[1])
    insights = []
    if cats and cats[0][1] >= 60:
        insights.append(f"Sanal yatırımlarının %{cats[0][1]:.0f}'i tek kategoride ({cats[0][0]}). "
                        "Bu, riskin tek bir yerde yoğunlaştığını gösterir.")
    if only_opinion:
        insights.append(f"{len(orders)} kararının {only_opinion} tanesi yalnızca doğrulanmamış kullanıcı görüşlerine "
                        "dayanıyor. Gündemdeki 'Resmî açıklama' filtresini deneyebilirsin.")
    if basis["yok"]:
        insights.append(f"{basis['yok']} kararında hiçbir kaynak işaretlemedin.")
    if basis["resmi"] >= len(orders) / 2:
        insights.append("Kararlarının en az yarısında resmî kaynaklara baktın. Güzel bir alışkanlık.")
    if not insights:
        insights.append("Kararların farklı kaynak türlerine dağılmış görünüyor.")
    return {"n": len(orders), "basis": basis, "cats": cats, "insights": insights}


@app.route("/portfoy")
def portfoy():
    state = db.portfolio_state(owner_id())
    orders = [dict(o) for o in db.q("SELECT o.*, f.title FROM orders o LEFT JOIN funds f ON f.code=o.fund_code "
                                    "WHERE COALESCE(o.owner,'me')=? ORDER BY o.id DESC", (owner_id(),))]
    funds = [dict(f) for f in db.q("SELECT * FROM funds ORDER BY code")]
    pre = request.args.get("fon", "")
    has_demo = db.q("SELECT 1 FROM funds WHERE is_demo=1 LIMIT 1", one=True) is not None
    for h in state["holdings"]:
        h["bv"], h["sv"] = valor_of(h["code"])
    yon = "SAT" if request.args.get("yon") == "SAT" else "AL"
    avail = {h["code"]: round(h["available_units"], 6) for h in state["holdings"]}
    prisk = analiz.portfoy_riski([{"code": h["code"], "value": h["value"]} for h in state["holdings"]])
    gecmis = analiz.portfoy_gecmisi(owner_id())
    for o in orders:
        o["valor"] = _emir_valor(o)
    kar = _guvenli(kararlar.liste, owner_id())
    return render_template("portfoy.html", s=state, orders=orders, funds=funds, pre=pre, yon=yon, avail=avail, prisk=prisk, gecmis=gecmis,
                           summary=learning_summary(state), start=db.START_CASH, has_demo=has_demo,
                           evre=_guvenli(evreler.sanal, owner_id()), karar=kar, karar_ozet=_guvenli(kararlar.ozet, kar or []),
                           reel=_sanal_reel(orders, state))


def _sanal_reel(orders, state):
    """Sanal portföyün ilk emirden bugüne getirisi, aynı dönemin enflasyonuyla birlikte."""
    gecerli = [o for o in orders if o["status"] != "IPTAL"]
    if not gecerli:
        return None
    d0 = min(o["order_date"] for o in gecerli)
    return enflasyon.reel(state["total"] / db.START_CASH - 1, d0, db.today().isoformat())


@app.post("/karar/<int:oid>/ders")
def karar_ders(oid):
    kararlar.kaydet(owner_id(), oid, request.form.get("ders"), request.form.get("tekrar"))
    flash("Kararına notunu ekledin. Zamanla bu notlar en iyi öğretmenin olur.", "ok")
    return redirect(url_for("portfoy") + "#kararlar")


@app.route("/haftalik")
def haftalik_ozet():
    import banka_pdf
    ornek = is_guest()
    bank = _ornek_holdings() if ornek else banka_pdf.holdings()
    state = db.portfolio_state(owner_id())
    oz = haftalik.hazirla(owner_id(), state["holdings"], bank, _benim_fonlarim(), ornek_banka=ornek)
    db.run("UPDATE notifications SET read=1 WHERE owner=? AND kind='haftalik'", (owner_id(),))
    return render_template("haftalik.html", o=oz, ornek=ornek)


def _emir_valor(o):
    """Emrin uygulanan valörü: emir günü ile gerçekleşme günü arasındaki iş günü sayısı (T+n)."""
    try:
        od = datetime.strptime(o["order_date"][:10], "%Y-%m-%d").date()
        ed = datetime.strptime((o["exec_date"] or o["order_date"])[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
    n = 0
    while n < 15 and db.add_business_days(od, n) < ed:
        n += 1
    return n


@app.post("/emir")
def emir():
    code = request.form["fon"]
    side = request.form["yon"]
    note = request.form.get("not", "").strip()
    sources = ",".join(request.form.getlist("kaynak"))
    geri = request.form.get("geri") or ""
    geri = geri if geri.startswith("/") and not geri.startswith("//") else ""
    try:
        amount = float(request.form["tutar"].replace(",", "."))
    except ValueError:
        flash("Tutar sayı olmalı.", "err")
        return redirect(geri or url_for("portfoy", fon=code))
    f = db.q("SELECT * FROM funds WHERE code=?", (code,), one=True)
    if not f:
        flash("Önce fonu takibe al (Fonları keşfet → ☆ Takibe al).", "err")
        return redirect(geri or url_for("portfoy"))
    state = db.portfolio_state(owner_id())
    if side == "SAT" and request.form.get("hepsi") == "1":
        h = next((h for h in state["holdings"] if h["code"] == code), None)
        amount = h["available_units"] if h else 0
    if amount <= 0:
        flash("Tutar sıfırdan büyük olmalı.", "err")
        return redirect(geri or url_for("portfoy", fon=code))
    if side == "AL" and amount > state["cash"] + 1e-6:
        flash("Sanal bakiyen yetersiz.", "err")
        return redirect(geri or url_for("portfoy", fon=code))
    if side == "SAT":
        h = next((h for h in state["holdings"] if h["code"] == code), None)
        if not h or amount > h["available_units"] + 1e-6:
            flash("Bu kadar payın yok (bekleyen satış emirleri düşülür).", "err")
            return redirect(geri or url_for("portfoy", fon=code))
    if not note:
        flash("Karar notu boş olamaz: kararının gerekçesini kısaca yaz.", "err")
        return redirect(geri or url_for("portfoy", fon=code))
    od = db.today()
    valor = f["buy_valor"] if side == "AL" else f["sell_valor"]
    ed = db.add_business_days(od, valor) if valor else od
    db.run("INSERT INTO orders(fund_code,side,amount,order_date,exec_date,note,sources,owner) VALUES(?,?,?,?,?,?,?,?)",
           (code, side, amount, od.isoformat(), ed.isoformat(), note, sources, owner_id()))
    db.process_pending_orders()
    flash(f"Sanal {side} emrin alındı. Valör: T+{valor}. Emir, {ed.strftime('%d.%m.%Y')} veya sonrasında "
          "açıklanan ilk fiyattan gerçekleşecek.", "ok")
    return redirect(geri or url_for("portfoy"))


@app.post("/emir/<int:oid>/iptal")
def emir_iptal(oid):
    db.run("UPDATE orders SET status='IPTAL' WHERE id=? AND status='BEKLIYOR' AND COALESCE(owner,'me')=?",
           (oid, owner_id()))
    flash("Bekleyen emir iptal edildi.", "ok")
    return redirect(url_for("portfoy"))


@app.post("/portfoy/sifirla")
def portfoy_sifirla():
    db.run("DELETE FROM orders WHERE COALESCE(owner,'me')=?", (owner_id(),))
    flash("Sanal portföy sıfırlandı. Bakiye yeniden 100.000 TL.", "ok")
    return redirect(url_for("portfoy"))


# ------------------------------------------------------------------ Veri yönetimi
@app.route("/veri")
def veri():
    funds = [dict(f) for f in db.q("SELECT * FROM funds ORDER BY is_demo, code")]
    for f in funds:
        lp = db.latest_price(f["code"])
        f["last"] = lp
        f["n_items"] = db.q("SELECT COUNT(*) c FROM items WHERE fund_code=?", (f["code"],), one=True)["c"]
        f["n_comments"] = db.q("SELECT COUNT(*) c FROM items WHERE fund_code=? AND source_type='kullanici'",
                               (f["code"],), one=True)["c"]
    logs = db.q("SELECT * FROM logs ORDER BY id DESC LIMIT 40")
    has_demo = db.q("SELECT 1 FROM funds WHERE is_demo=1 LIMIT 1", one=True) is not None
    ara = request.args.get("ara", "").strip()
    results, n_list = [], db.q("SELECT COUNT(*) c FROM tefas_funds", one=True)["c"]
    if ara and n_list:
        from toplayicilar import tefas
        existing = {f["code"] for f in funds}
        results = [dict(r, added=r["code"] in existing) for r in tefas.search_funds(ara)]
    return render_template("veri.html", funds=funds, logs=logs, has_demo=has_demo, ara=ara, results=results,
                           n_list=n_list, list_updated=db.get_setting("tefas_list_updated"),
                           today=db.today().isoformat(), pre=request.args.get("fon", ""))


@app.post("/veri/fon")
def veri_fon_ekle():
    code = request.form["kod"].strip().upper()
    if not code:
        return redirect(url_for("veri"))
    db.run("""INSERT INTO funds(code,title,category,buy_valor,sell_valor,twitter_query,watched,is_demo)
              VALUES(?,?,?,?,?,?,1,0) ON CONFLICT(code) DO UPDATE SET
              title=COALESCE(NULLIF(excluded.title,''),funds.title), category=excluded.category,
              buy_valor=excluded.buy_valor, sell_valor=excluded.sell_valor,
              twitter_query=NULLIF(excluded.twitter_query,'')""",
           (code, request.form.get("ad", "").strip() or code, request.form.get("kategori", "Diğer"),
            int(request.form.get("alim_valor", 1) or 1), int(request.form.get("satim_valor", 1) or 1), ""))
    flash(f"{code} kaydedildi. Şimdi fiyatlarını yükle ve yorum ekle.", "ok")
    return redirect(url_for("veri"))


@app.post("/veri/fon/<code>/sil")
def veri_fon_sil(code):
    db.run("DELETE FROM funds WHERE code=?", (code,))
    db.run("DELETE FROM prices WHERE fund_code=?", (code,))
    db.run("DELETE FROM items WHERE fund_code=?", (code,))
    db.run("DELETE FROM orders WHERE fund_code=?", (code,))
    flash(f"{code} ve ilişkili verileri silindi.", "ok")
    return redirect(url_for("veri"))


@app.post("/veri/fon/<code>/takip")
def veri_fon_takip(code):
    db.run("UPDATE funds SET watched=1-watched WHERE code=?", (code,))
    return redirect(request.referrer or url_for("veri"))


def _real_funds(code):
    if code == "_hepsi":
        return [r["code"] for r in db.q("SELECT code FROM funds WHERE is_demo=0 AND watched=1")]
    return [code]


@app.post("/veri/tefas/<code>")
def veri_tefas(code):
    from toplayicilar import tefas
    codes = _real_funds(code)
    if not codes:
        flash("Önce gerçek bir fon kodu ekle (örnek fonlar TEFAS'ta yok).", "err")
    for c in codes:
        try:
            n = tefas.collect_prices(c)
            flash(f"{c}: {n} günlük fiyat TEFAS'tan alındı.", "ok" if n else "err")
        except Exception as e:  # noqa
            db.log("HATA", f"TEFAS {c}: {e}")
            flash(f"{c}: TEFAS'tan fiyat alınamadı ({type(e).__name__}: {str(e)[:150]}). "
                  "'TEFAS bağlantı testi' ile sorunu görebilir ya da fiyatları elle yükleyebilirsin.", "err")
    return redirect(url_for("veri"))


def guess_category(title):
    t = (title or "").upper().replace("İ", "I")
    for key, cat in [("PARA PIYASASI", "Para Piyasası"), ("ALTIN", "Altın"), ("KIYMETLI MADEN", "Altın"),
                     ("HISSE", "Hisse Senedi"), ("BORÇLANMA", "Borçlanma Araçları"), ("TAHVIL", "Borçlanma Araçları"),
                     ("KATILIM", "Katılım"), ("SERBEST", "Serbest"), ("DEĞIŞKEN", "Karma / Değişken"),
                     ("KARMA", "Karma / Değişken")]:
        if key in t:
            return cat
    return "Diğer"


@app.post("/veri/tefas-test")
def veri_tefas_test():
    from toplayicilar import tefas
    for status, msg in tefas.connection_test():
        flash(("✓ " if status == "ok" else "✗ ") + msg, status if status == "ok" else "err")
    return redirect(request.referrer or url_for("veri"))


@app.post("/veri/tefas-liste")
def veri_tefas_liste():
    from toplayicilar import tefas
    try:
        n = tefas.refresh_fund_list()
        flash(f"TEFAS fon listesi indirildi: {n} fon. Artık adla ya da kodla arayabilirsin.", "ok")
    except Exception as e:  # noqa
        db.log("HATA", f"TEFAS liste: {e}")
        flash(f"TEFAS fon listesi alınamadı ({type(e).__name__}: {str(e)[:150]}).", "err")
    return redirect(url_for(request.form.get("geri", "fonlar"), ara=request.form.get("ara", "")))


def ensure_fund(code, title=""):
    """Fonu takip listesine ekler (varsa sadece takibe alır). Kategori ve valör addan tahmin edilir."""
    code = code.upper()
    row = db.q("SELECT * FROM tefas_funds WHERE code=?", (code,), one=True)
    title = (row["title"] if row else "") or title or code
    cat = guess_category(title)
    bv, sv = (0, 1) if cat == "Para Piyasası" else (1, 2)
    db.run("""INSERT INTO funds(code,title,category,buy_valor,sell_valor,watched,is_demo) VALUES(?,?,?,?,?,1,0)
              ON CONFLICT(code) DO UPDATE SET watched=1""", (code, title, cat, bv, sv))
    return title, cat, bv, sv


@app.post("/veri/tefas-ekle/<code>")
def veri_tefas_ekle(code):
    from toplayicilar import tefas
    code = code.upper()
    if is_guest():
        if not db.q("SELECT 1 FROM tefas_funds WHERE code=?", (code,), one=True):
            flash("Bu kod TEFAS listesinde yok.", "err")
            return redirect(url_for("fonlar"))
        n_w = db.q("SELECT COUNT(*) c FROM funds WHERE watched=1", one=True)["c"]
        exists = db.q("SELECT 1 FROM funds WHERE code=?", (code,), one=True)
        if not exists and n_w >= GUEST_MAX_WATCH:
            flash("Demo sürümünde takip listesi dolu; mevcut fonlarla deneyebilirsin.", "err")
            return redirect(url_for("fon", code=code))
    title, cat, bv, sv = ensure_fund(code)
    try:
        n = tefas.collect_prices(code)
        flash(f"{code} eklendi ve TEFAS'tan {n} günlük fiyat alındı. Kategori '{cat}', valör T+{bv}/T+{sv} "
              "olarak tahmin edildi; fonun izahnamesinden kontrol edip gerekirse düzelt.", "ok" if n else "err")
    except Exception as e:  # noqa
        db.log("HATA", f"TEFAS {code}: {e}")
        flash(f"{code} eklendi ama fiyat alınamadı ({type(e).__name__}: {str(e)[:150]}).", "err")
    return redirect(url_for("fon", code=code))


COMMENT_LINE = re.compile(r"^\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{4})\s*[|;\t]\s*(.+)$")


def _parse_date_any(s):
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


@app.post("/veri/yorumlar")
def veri_yorumlar():
    """Sosyal medyadan elle derlenen yorumları toplu ekler. Her satır bir yorum.
    İsteğe bağlı olarak satır başına tarih yazılabilir:  2026-12-05 | yorum metni"""
    code = request.form.get("fon") or None
    platform = (request.form.get("platform") or "Sosyal medya").strip()
    default_date = request.form.get("tarih") or db.today().isoformat()
    lines = [ln.strip() for ln in (request.form.get("metin") or "").splitlines()]
    n = 0
    for ln in lines:
        ln = re.sub(r"^(?:[-•*]|\d+[.)])\s+", "", ln)  # madde işaretlerini temizle
        if len(ln) < 3:
            continue
        d = default_date
        m = COMMENT_LINE.match(ln)
        if m and _parse_date_any(m.group(1)):
            d, ln = _parse_date_any(m.group(1)), m.group(2).strip()
        text = duygu.anonymize(ln)
        db.run("""INSERT INTO items(fund_code,source_type,source_name,content,published_at,link_level,sentiment,is_demo)
                  VALUES(?,?,?,?,?,?,?,0)""",
               (code, "kullanici", f"{platform} kullanıcısı (elle derlendi)", text, d + " 12:00",
                "dogrudan" if code and code.lower() in text.lower() else ("dolayli" if code else "dolayli"),
                duygu.classify(text)))
        n += 1
    db.log("YORUM", f"{code or 'genel'}: {platform} kaynağından {n} yorum elle eklendi")
    flash(f"{n} yorum anonim olarak eklendi ve otomatik olarak olumlu / nötr / olumsuz diye etiketlendi."
          if n else "Eklenecek yorum bulunamadı. Her satıra bir yorum yaz.", "ok" if n else "err")
    return redirect(url_for("fon", code=code) if code and n else url_for("veri"))


@app.post("/veri/fiyat-csv")
def veri_fiyat_csv():
    """TEFAS sitesinden elle alınan fiyatları yükler. Sütunlar: tarih;fiyat (tarih 2026-12-05 ya da 05.12.2026)."""
    code = request.form.get("fon")
    file = request.files.get("dosya")
    if not code or not file:
        return redirect(url_for("veri"))
    raw = file.read().decode("utf-8-sig", errors="replace")
    n = 0
    for line in raw.splitlines():
        parts = [p.strip().strip('"') for p in re.split(r"[;\t]", line) if p.strip()]
        if len(parts) < 2:
            parts = [p.strip() for p in line.split(",")]
            if len(parts) != 2:
                continue
        d = _parse_date_any(parts[0])
        try:
            price = float(parts[1].replace(".", "").replace(",", ".")) if "," in parts[1] else float(parts[1])
        except ValueError:
            continue
        if not d or price <= 0:
            continue
        db.run("INSERT OR REPLACE INTO prices(fund_code,date,price,source) VALUES(?,?,?, 'elle')", (code, d, price))
        n += 1
    db.process_pending_orders()
    db.log("FİYAT", f"{code}: {n} günlük fiyat dosyadan yüklendi")
    flash(f"{code}: {n} günlük fiyat yüklendi." if n else "Dosyada okunabilir fiyat satırı bulunamadı (tarih;fiyat).",
          "ok" if n else "err")
    return redirect(url_for("veri"))


@app.post("/veri/kayit")
def veri_kayit():
    f = request.form
    is_user = f["tur"] == "kullanici"
    db.run("""INSERT INTO items(fund_code,source_type,source_name,title,content,url,published_at,link_level,is_demo)
              VALUES(?,?,?,?,?,?,?,?,0)""",
           (f.get("fon") or None, f["tur"], "Sosyal medya kullanıcısı" if is_user else f.get("kaynak_adi"),
            f.get("baslik"), duygu.anonymize(f.get("icerik")) if is_user else f.get("icerik"),
            None if is_user else (f.get("link") or None), (f.get("tarih") or datetime.now().strftime("%Y-%m-%dT%H:%M")).replace("T", " "),
            f.get("duzey", "dogrudan")))
    db.fill_sentiments()
    flash("Kayıt gündeme eklendi." + (" Kullanıcı görüşü anonim olarak kaydedildi." if is_user else ""), "ok")
    return redirect(url_for("veri"))


@app.post("/kayit/<int:iid>/egilim")
def kayit_egilim(iid):
    v = request.form.get("egilim")
    if v in duygu.LABELS:
        db.run("UPDATE items SET sentiment=?, sentiment_manual=1 WHERE id=?", (v, iid))
    return redirect(request.referrer or url_for("gundem"))


@app.post("/veri/kayit/<int:iid>/sil")
def veri_kayit_sil(iid):
    db.run("DELETE FROM items WHERE id=?", (iid,))
    flash("Kayıt silindi.", "ok")
    return redirect(request.referrer or url_for("gundem"))


CSV_COLS = ["tarih", "kaynak_turu", "kaynak_adi", "baslik", "icerik", "link", "fon_kodu", "baglanti_duzeyi"]


@app.post("/veri/csv")
def veri_csv():
    file = request.files.get("dosya")
    if not file:
        return redirect(url_for("veri"))
    raw = file.read().decode("utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(raw.splitlines()[0], delimiters=",;") if raw else csv.excel
    n = 0
    for r in csv.DictReader(io.StringIO(raw), dialect=dialect):
        st = (r.get("kaynak_turu") or "").strip().lower()
        st = {"resmî": "resmi", "resmi": "resmi", "haber": "haber", "kullanıcı": "kullanici",
              "kullanici": "kullanici", "yorum": "kullanici", "x": "kullanici", "ai": "ai"}.get(st, "haber")
        u = st == "kullanici"
        db.run("""INSERT INTO items(fund_code,source_type,source_name,title,content,url,published_at,link_level,is_demo)
                  VALUES(?,?,?,?,?,?,?,?,0)""",
               ((r.get("fon_kodu") or "").strip().upper() or None, st,
                "Sosyal medya kullanıcısı" if u else r.get("kaynak_adi"), r.get("baslik"),
                duygu.anonymize(r.get("icerik")) if u else r.get("icerik"), None if u else (r.get("link") or None), r.get("tarih") or datetime.now().strftime("%Y-%m-%d %H:%M"),
                (r.get("baglanti_duzeyi") or "dogrudan").strip()))
        n += 1
    db.fill_sentiments()
    flash(f"CSV'den {n} kayıt eklendi. Kullanıcı görüşlerinde kullanıcı adı ve linkler gizlendi.", "ok")
    return redirect(url_for("veri"))


@app.get("/veri/disa-aktar.csv")
def veri_disa():
    tur = request.args.get("tur", "")
    rows = db.q("SELECT * FROM items" + (" WHERE source_type=?" if tur else "") + " ORDER BY published_at DESC",
                (tur,) if tur else ())
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(CSV_COLS + ["egilim", "begeni", "retweet", "ornek_veri"])
    for r in rows:
        w.writerow([r["published_at"], r["source_type"], r["source_name"], r["title"], r["content"], r["url"],
                    r["fund_code"], r["link_level"], r["sentiment"], r["likes"], r["retweets"], r["is_demo"]])
    return Response("﻿" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=mercek_kayitlar{('_' + tur) if tur else ''}.csv"})


@app.get("/veri/ornek.csv")
def veri_ornek_csv():
    body = ";".join(CSV_COLS) + "\n" + \
        "2026-12-05 10:30;resmi;KAP;Portföy dağılım raporu;Fonun Kasım ayı portföy dağılım raporu yayımlandı.;" \
        "https://www.kap.org.tr;KOD;dogrudan\n"
    return Response("﻿" + body, mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=ornek_sablon.csv"})


@app.post("/veri/demo/<islem>")
def veri_demo(islem):
    if islem == "yukle":
        demo_veri.seed(force=True)
        flash("Örnek veriler yüklendi.", "ok")
    elif islem == "sil":
        demo_veri.clear()
        flash("Örnek veriler silindi. Artık yalnızca senin topladığın veriler görünüyor.", "ok")
    elif islem == "gun":
        demo_veri.advance_day()
        flash("Simülasyon: örnek fonlar için bir sonraki iş gününün fiyatı açıklandı. Valörü gelen emirler gerçekleşti.", "ok")
    return redirect(request.referrer or url_for("veri"))


# ------------------------------------------------------------------ Fonlarım (banka PDF'i)
@app.route("/fonlarim")
def fonlarim():
    import banka_pdf
    secili = request.args.get("banka", "")
    ornek = is_guest()
    all_hold = _ornek_holdings() if ornek else banka_pdf.holdings()
    tabs = banka_pdf.bank_groups(all_hold)
    hold = [h for h in all_hold if not secili or h["bank"] == secili]
    groups = banka_pdf.bank_groups(hold)
    txs = [] if ornek else [dict(t) for t in db.q("SELECT b.*, f.title FROM bank_tx b LEFT JOIN funds f "
                                                  "ON f.code=b.fund_code ORDER BY b.date DESC, b.id DESC")
                            if not secili or (t["bank"] or banka_pdf.NO_BANK) == secili]
    total = sum(h["value"] or 0 for h in hold)
    cost = sum(h["cost"] or 0 for h in hold if h["value"] is not None)
    cats = {}
    for h in hold:
        cats[h["category"]] = cats.get(h["category"], 0) + (h["value"] or 0)
    cats = sorted(((k, v / total * 100) for k, v in cats.items() if total), key=lambda x: -x[1])
    n_list = db.q("SELECT COUNT(*) c FROM tefas_funds", one=True)["c"]
    return render_template("fonlarim.html", hold=hold, txs=txs, total=total, cost=cost, cats=cats,
                           missing=[h["code"] for h in hold if h["value"] is None], n_list=n_list,
                           groups=groups, tabs=tabs, secili=secili, banks=banka_pdf.BANKS,
                           all_total=sum(h["value"] or 0 for h in all_hold), NO_BANK=banka_pdf.NO_BANK,
                           ornek=ornek, ornek_gun=ORNEK_GUN,
                           prisk=analiz.portfoy_riski([{"code": h["code"], "value": h["value"]} for h in hold]),
                           evre=_guvenli(evreler.banka, hold, ornek), reel=_guvenli(_banka_reel, hold, ornek))


def _banka_reel(hold, ornek):
    """Bankadaki fonların kâr/zararı, alış tarihinden bugüne enflasyondan arındırılmış olarak."""
    bugun = db.today().isoformat()
    deger = maliyet = reel_deger = 0.0
    tahmini, eksik = False, []
    for h in hold:
        if h["value"] is None or not h["cost"]:
            continue
        bas = h.get("alis_tarihi") if ornek else h.get("first")
        e, t = enflasyon.enflasyon(bas, bugun) if bas else (None, False)
        if e is None:
            eksik.append(h["code"])
            continue
        deger += h["value"]
        maliyet += h["cost"]
        reel_deger += h["value"] / (1 + e)
        tahmini = tahmini or t
    if not maliyet:
        return None
    return {"nominal_tl": deger - maliyet, "nominal": (deger / maliyet - 1) * 100,
            "reel_tl": reel_deger - maliyet, "reel": (reel_deger / maliyet - 1) * 100,
            "enf_kayip": deger - reel_deger, "tahmini": tahmini, "eksik": eksik}


@app.post("/fonlarim/pdf")
def fonlarim_pdf():
    import banka_pdf
    files = [f for f in request.files.getlist("dosya") if f and f.filename]
    if not files:
        flash("Bir PDF ya da ekran görüntüsü seç.", "err")
        return redirect(url_for("fonlarim"))
    password = request.form.get("sifre", "")
    bank = (request.form.get("banka") or "").strip()
    rows, notes = [], []
    has_known = True
    for f in files:
        data = f.read()          # dosya yalnızca bellekte işlenir, diske kaydedilmez
        try:
            r, n_lines, has_known = banka_pdf.parse(data, password)
        except banka_pdf.PdfError as e:
            notes.append(f"{f.filename}: {e}")
            continue
        for x in r:
            x["source"] = f.filename
        rows += r
        notes.append(f"{f.filename}: {n_lines} satır okundu, {len(r)} fon satırı bulundu.")
    db.log("BANKA PDF", " | ".join(notes))
    if not rows:
        for n in notes:
            flash(n, "err")
        flash("Fon bulunamadı. Şunları kontrol et: 1) 'Fonları keşfet' sayfasından TEFAS fon listesini indirdin mi? "
              "(fon adlarını tanımak için gerekli) 2) Ekran görüntüsünde fon adı ya da kodu ve pay adedi görünüyor mu? "
              "Olmazsa 'Elle işlem ekle' ile ekleyebilirsin.", "err")
        return redirect(url_for("fonlarim"))
    return render_template("fonlarim_onizle.html", rows=rows, notes=notes, has_known=has_known, bank=bank,
                           banks=banka_pdf.BANKS,
                           sides={"AL": "Alış", "SAT": "Satış", "ELDE": "Eldeki (özet)"})


def _num(v):
    v = (v or "").strip().replace(" ", "").replace("₺", "").replace("TL", "").replace("−", "-")
    if not v:
        return None
    if re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+", v):   # 3.000 → üç bin (Türkçe binlik ayraç)
        v = v.replace(".", "")
    try:
        return float(v.replace(".", "").replace(",", ".")) if "," in v else float(v)
    except ValueError:
        return None


@app.post("/fonlarim/kaydet")
def fonlarim_kaydet():
    f = request.form
    n = int(f.get("n", 0))
    bank = (f.get("banka") or "").strip() or None
    saved, skipped, codes = 0, 0, []
    for i in range(n):
        if not f.get(f"sec_{i}"):
            continue
        code = (f.get(f"kod_{i}") or "").strip().upper()
        date = f.get(f"tarih_{i}") or db.today().isoformat()
        side = f.get(f"yon_{i}") if f.get(f"yon_{i}") in ("AL", "SAT", "ELDE") else "ELDE"
        units, price, amount = _num(f.get(f"adet_{i}")), _num(f.get(f"fiyat_{i}")), _num(f.get(f"tutar_{i}"))
        pl = _num(f.get(f"kz_{i}"))
        if not code or not re.fullmatch(r"[A-Z0-9]{2,6}", code):
            continue
        if not price and (units is None or (pl is not None and amount is None)):
            lp = db.latest_price(code)
            if not lp:
                try:
                    from toplayicilar import tefas as _t
                    _t.collect_prices(code)
                except Exception as e:  # noqa
                    db.log("HATA", f"TEFAS {code}: {e}")
                lp = db.latest_price(code)
            price = lp["price"] if lp else None
        if units is None and price and amount is not None and pl is not None and amount + pl > 0:
            units = (amount + pl) / price          # adet = (maliyet + kâr/zarar) ÷ güncel fiyat
        elif units is None and price and amount:
            units = amount / price
        if units and price and amount is None and pl is not None:
            amount = units * price - pl            # maliyet = güncel değer − kâr/zarar
        if amount is None and units and price:
            amount = units * price
        if not units:
            continue
        if db.q("SELECT 1 FROM bank_tx WHERE fund_code=? AND date=? AND side=? AND abs(units-?)<1e-6 "
                "AND IFNULL(bank,'')=IFNULL(?,'')", (code, date, side, units, bank), one=True):
            skipped += 1
            continue
        if side == "ELDE":   # aynı bankadaki aynı fonun eski özet kaydının yerine geçer
            db.run("DELETE FROM bank_tx WHERE fund_code=? AND side='ELDE' AND IFNULL(bank,'')=IFNULL(?,'')",
                   (code, bank))
        db.run("INSERT INTO bank_tx(fund_code,date,side,units,price,amount,source,bank) VALUES(?,?,?,?,?,?,?,?)",
               (code, date, side, units, price, amount, f.get(f"kaynak_{i}", "PDF"), bank))
        ensure_fund(code)
        codes.append(code)
        saved += 1
    # Fiyatı olmayan fonlar için TEFAS'tan fiyat çekmeyi dene (hata olursa sessizce geç)
    fetched, failed = 0, []
    from toplayicilar import tefas
    for code in sorted(set(codes)):
        if db.latest_price(code):
            continue
        try:
            if tefas.collect_prices(code):
                fetched += 1
            else:
                failed.append(code)
        except Exception as e:  # noqa
            db.log("HATA", f"TEFAS {code}: {e}")
            failed.append(code)
    # TEFAS'tan fiyat alınamayan fonlar için dosyada okunan fiyatı kullan (değer boş kalmasın)
    for code in list(failed):
        row = db.q("SELECT date, price FROM bank_tx WHERE fund_code=? AND price>0 ORDER BY date DESC LIMIT 1",
                   (code,), one=True)
        if row:
            db.run("INSERT OR IGNORE INTO prices(fund_code,date,price,source) VALUES(?,?,?,'banka')",
                   (code, row["date"], row["price"]))
            failed.remove(code)
    msg = f"{saved} işlem kaydedildi, {len(set(codes))} fon takip listene eklendi."
    if skipped:
        msg += f" {skipped} satır zaten kayıtlı olduğu için atlandı."
    if fetched:
        msg += f" {fetched} fonun fiyatı TEFAS'tan alındı."
    flash(msg, "ok" if saved else "err")
    if failed:
        flash("Şu fonların güncel fiyatı alınamadı, değerleri boş görünecek: " + ", ".join(failed) +
              ". TEFAS bağlantısını Veri yönetimi'nden test edebilirsin.", "err")
    return redirect(url_for("fonlarim", banka=bank or ""))


def save_holding(code, units, price=None, pl=None, cost=None, date=None, source="elle", replace=False, bank=None):
    """Bir fonun bankadaki durumunu kaydeder.
    Kâr/zarar = (adet × güncel birim fiyat) − ilk alış tutarı (maliyet).
    Maliyet yazılmışsa o kullanılır; yazılmamışsa güncel kâr/zarardan geri hesaplanır."""
    code = code.upper()
    ensure_fund(code)
    if db.q("SELECT COUNT(*) c FROM prices WHERE fund_code=? AND source='tefas'", (code,), one=True)["c"] < 2:
        try:                                  # grafik ve risk değeri için geçmiş fiyatları da çek
            from toplayicilar import tefas
            tefas.collect_prices(code)
        except Exception as e:  # noqa
            db.log("HATA", f"TEFAS {code}: {e}")
    if not price:
        lp = db.latest_price(code)
        if not lp:
            from toplayicilar import tefas
            try:
                tefas.collect_prices(code)
            except Exception as e:  # noqa
                db.log("HATA", f"TEFAS {code}: {e}")
            lp = db.latest_price(code)
        price = lp["price"] if lp else None
        if lp and lp["price"] <= 0:
            price = 0.0                       # tasfiyedeki fon: TEFAS fiyatı 0
    else:
        # Kullanıcının yazdığı güncel fiyat: TEFAS fiyatı yoksa ya da bugüne ait değilse kaydet
        today = (date or db.today().isoformat())
        if not db.q("SELECT 1 FROM prices WHERE fund_code=? AND date=? AND source='tefas'", (code, today), one=True):
            db.run("INSERT OR REPLACE INTO prices(fund_code,date,price,source) VALUES(?,?,?,'banka')",
                   (code, today, price))
    if price is not None and price <= 0:
        # Tasfiyedeki fon (ör. TP2): TEFAS fiyatı 0. Banka değeri (maliyet + kâr/zarar) esas alınır;
        # adet, fonun 0'a düşmeden önceki son gerçek fiyatıyla hesaplanır.
        ref = db.last_positive_price(code)
        if not ref:
            try:
                from toplayicilar import tefas
                tefas.collect_prices(code, days=400)
            except Exception as e:  # noqa
                db.log("HATA", f"TEFAS {code}: {e}")
            ref = db.last_positive_price(code)
        price = ref["price"] if ref else 1.0   # hiç gerçek fiyat yoksa: 1 adet = 1 TL kabul edilir
        source = "tasfiye"
    if not units:
        if cost is None or pl is None or not price or (cost + pl) <= 0:
            return None, None, None
        units = (cost + pl) / price          # Ziraat tipi: adet = (maliyet + kâr/zarar) ÷ güncel fiyat
    value = units * price if price else None
    if cost is None and pl is not None and value is not None:
        cost = value - pl
    if cost is None:
        cost = value
    if replace:
        db.run("DELETE FROM bank_tx WHERE fund_code=? AND IFNULL(bank,'')=IFNULL(?,'')", (code, bank))
    db.run("INSERT INTO bank_tx(fund_code,date,side,units,price,amount,source,bank) VALUES(?,?,'ELDE',?,?,?,?,?)",
           (code, date or db.today().isoformat(), units, price, cost, source, bank))
    return price, value, cost


def holding_form(f):
    """Formdaki moda göre yalnızca ilgili iki alanı kullanır."""
    mod = f.get("mod", "adet_kz")
    use = {"maliyet_kz": ("maliyet", "kz"), "adet_kz": ("adet", "kz"), "adet_maliyet": ("adet", "maliyet")}.get(mod, ("adet", "kz"))
    units = _num(f.get("adet")) if "adet" in use else None
    cost = _num(f.get("maliyet")) if "maliyet" in use else None
    pl = _num(f.get("kz")) if "kz" in use else None
    names = {"adet": ("adet", units), "maliyet": ("maliyet", cost), "kz": ("kâr/zarar", pl)}
    missing = [names[k][0] for k in use if names[k][1] is None]
    return units, cost, pl, _num(f.get("fiyat")), missing


@app.get("/api/fiyat/<code>")
def api_fiyat(code):
    """Fon kodunu yazınca güncel fiyatı otomatik getirir (önce sistemdeki TEFAS fiyatı, yoksa TEFAS'tan çeker)."""
    from flask import jsonify
    code = code.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{2,6}", code):
        return jsonify(ok=False, msg="Geçersiz fon kodu")
    lp = db.q("SELECT date, price FROM prices WHERE fund_code=? AND source='tefas' ORDER BY date DESC LIMIT 1",
              (code,), one=True)
    stale = (not lp) or (db.today() - db.parse_date(lp["date"])).days > 3   # hafta sonu payıyla en fazla 3 gün eski
    if stale:
        try:
            from toplayicilar import tefas
            tefas.collect_prices(code, days=30 if lp else 120)
        except Exception as e:  # noqa
            db.log("HATA", f"TEFAS {code}: {e}")
        lp = db.q("SELECT date, price FROM prices WHERE fund_code=? AND source='tefas' ORDER BY date DESC LIMIT 1",
                  (code,), one=True)
    if not lp:
        lp = db.latest_price(code)
        if not lp:
            return jsonify(ok=False, msg="TEFAS'tan fiyat alınamadı. Fon kodunu kontrol et ya da fiyatı kendin yaz.")
    t = db.q("SELECT title FROM tefas_funds WHERE code=?", (code,), one=True)
    d = lp["date"]
    if lp["price"] <= 0:
        return jsonify(ok=True, price=0, tasfiye=True, date=f"{d[8:10]}.{d[5:7]}.{d[:4]}", text="0,000000",
                       title=t["title"] if t else "",
                       msg="Bu fon tasfiyede, TEFAS fiyatı 0 görünüyor. Sorun değil: bankandaki maliyet ve "
                           "kâr/zararı yaz, değerini bankanın gösterdiği tutardan hesaplarız.")
    return jsonify(ok=True, price=lp["price"], date=f"{d[8:10]}.{d[5:7]}.{d[:4]}",
                   text=f"{lp['price']:.6f}".replace(".", ","), title=t["title"] if t else "")


@app.post("/fonlarim/elle")
def fonlarim_elle():
    f = request.form
    code = (f.get("kod") or "").strip().upper()
    bank = (f.get("banka") or "").strip() or None
    units, cost, pl, price, missing = holding_form(f)
    if not code or not re.fullmatch(r"[A-Z0-9]{2,6}", code) or missing:
        flash("Fon kodu ve seçtiğin iki bilgi gerekli" + (f" (eksik: {', '.join(missing)})" if missing else "") + ".", "err")
        return redirect(url_for("fonlarim"))
    replace = db.q("SELECT 1 FROM bank_tx WHERE fund_code=? AND IFNULL(bank,'')=IFNULL(?,'')",
                   (code, bank), one=True) is not None
    price, value, cost = save_holding(code, units, price, pl, cost, replace=replace, bank=bank)
    if price is None and value is None:
        flash(f"{code} için güncel fiyat bulunamadı, adet hesaplanamadı. 'Güncel fiyat' alanını doldurup tekrar dene.", "err")
        return redirect(url_for("fonlarim"))
    if value is None:
        flash(f"{code} eklendi ama güncel fiyatı bulunamadı; 'Düzenle'den güncel fiyatı yazabilirsin.", "err")
    else:
        u = db.q("SELECT units FROM bank_tx WHERE fund_code=? AND IFNULL(bank,'')=IFNULL(?,'') ORDER BY id DESC LIMIT 1",
                 (code, bank), one=True)["units"]
        flash((f"{code} ({bank or 'banka belirtilmemiş'}) kaydedildi: {u:,.4f} adet · güncel değer {value:,.2f} TL · "
               f"maliyet {cost:,.2f} TL · kâr/zarar {(value - cost):+,.2f} TL").replace(",", "X").replace(".", ",").replace("X", "."), "ok")
    return redirect(url_for("fonlarim", banka=bank or ""))


@app.route("/fonlarim/fon/<code>", methods=["GET", "POST"])
def fonlarim_duzenle(code):
    import banka_pdf
    code = code.upper()
    old_bank = request.args.get("banka") or None
    if old_bank == banka_pdf.NO_BANK:
        old_bank = None
    h = next((x for x in banka_pdf.holdings() if x["code"] == code
              and x["bank"] == (old_bank or banka_pdf.NO_BANK)), None)
    if request.method == "POST":
        f = request.form
        if f.get("islem") == "kaldir":
            db.run("DELETE FROM bank_tx WHERE fund_code=? AND IFNULL(bank,'')=IFNULL(?,'')", (code, old_bank))
            flash(f"{code} ({old_bank or banka_pdf.NO_BANK}) Fonlarım listesinden kaldırıldı.", "ok")
            return redirect(url_for("fonlarim"))
        units, cost, pl, price, missing = holding_form(f)
        if missing:
            flash("Seçtiğin iki bilgiyi doldur (eksik: " + ", ".join(missing) + ").", "err")
            return redirect(url_for("fonlarim_duzenle", code=code, banka=old_bank or ""))
        new_bank = (f.get("banka") or "").strip() or None
        res = save_holding(code, units, price, pl, cost, source="düzenlendi", replace=True, bank=new_bank)
        if res == (None, None, None):
            flash("Güncel fiyat bulunamadığı için adet hesaplanamadı; 'Güncel fiyat' alanını doldur.", "err")
            return redirect(url_for("fonlarim_duzenle", code=code, banka=old_bank or ""))
        if new_bank != old_bank:     # banka değiştiyse eski bankadaki kaydı kaldır
            db.run("DELETE FROM bank_tx WHERE fund_code=? AND IFNULL(bank,'')=IFNULL(?,'')", (code, old_bank))
        flash(f"{code} güncellendi.", "ok")
        return redirect(url_for("fonlarim", banka=new_bank or ""))
    fund = db.q("SELECT * FROM funds WHERE code=?", (code,), one=True)
    lp = db.latest_price(code)
    return render_template("fonlarim_duzenle.html", code=code, h=h, fund=fund, lp=lp, bank=old_bank,
                           banks=banka_pdf.BANKS)


@app.post("/fonlarim/islem/<int:tid>/sil")
def fonlarim_islem_sil(tid):
    db.run("DELETE FROM bank_tx WHERE id=?", (tid,))
    flash("İşlem silindi.", "ok")
    return redirect(url_for("fonlarim"))


@app.post("/fonlarim/temizle")
def fonlarim_temizle():
    db.run("DELETE FROM bank_tx")
    flash("Banka fonu kayıtlarının tümü silindi. Takip listendeki fonlar yerinde duruyor.", "ok")
    return redirect(url_for("fonlarim"))


# ------------------------------------------------------------------ Uyarılar ve bildirimler (Premium özelliği)
@app.route("/uyarilar")
def uyarilar():
    me = owner_id()
    alerts = [dict(a) for a in db.q("SELECT * FROM alerts WHERE owner=? AND active=1 ORDER BY id DESC", (me,))]
    notes = [dict(n) for n in db.q("SELECT * FROM notifications WHERE owner=? ORDER BY id DESC LIMIT 50", (me,))]
    db.run("UPDATE notifications SET read=1 WHERE owner=? AND read=0", (me,))
    funds = [dict(f) for f in db.q("SELECT code, title FROM funds WHERE watched=1 ORDER BY code")]
    return render_template("uyarilar.html", alerts=alerts, notes=notes, funds=funds, KINDS=uyari.KINDS,
                           pre=request.args.get("fon", "").upper())


@app.post("/uyari")
def uyari_ekle():
    me = owner_id()
    code = (request.form.get("fon") or "").strip().upper()
    kind = request.form.get("tur", "")
    back = request.form.get("geri") or url_for("uyarilar")
    if not re.fullmatch(r"[A-Z0-9]{2,6}", code) or not (
            db.q("SELECT 1 FROM funds WHERE code=?", (code,), one=True)
            or db.q("SELECT 1 FROM tefas_funds WHERE code=?", (code,), one=True)):
        flash("Bu fon kodu bulunamadı.", "err")
        return redirect(back)
    if is_guest() and db.q("SELECT COUNT(*) c FROM alerts WHERE owner=? AND active=1", (me,), one=True)["c"] >= uyari.GUEST_MAX:
        flash(f"Demo sürümünde en fazla {uyari.GUEST_MAX} uyarı kurabilirsin.", "err")
        return redirect(back)
    err = uyari.ekle(me, code, kind, request.form.get("esik"))
    if err:
        flash(err, "err")
    else:
        if kind in uyari.FIYAT:
            sev = f"{float(str(request.form.get('esik')).replace(',', '.')):,.4f}".replace(",", "X").replace(".", ",").replace("X", ".")
            ne = f"fiyat ₺{sev} {'altına inerse' if kind == 'fiyat_alti' else 'üstüne çıkarsa'}"
        else:
            ne = uyari.KINDS[kind]
        flash(f"{code} için uyarı kuruldu: {ne}. Koşul gerçekleşince sağ üstteki zilde göreceksin.", "ok")
    return redirect(back)


@app.post("/uyari/<int:aid>/sil")
def uyari_sil(aid):
    db.run("UPDATE alerts SET active=0 WHERE id=? AND owner=?", (aid, owner_id()))
    flash("Uyarı kaldırıldı.", "ok")
    return redirect(request.form.get("geri") or url_for("uyarilar"))


@app.post("/bildirim/okundu")
def bildirim_okundu():
    db.run("UPDATE notifications SET read=1 WHERE owner=? AND read=0", (owner_id(),))
    return jsonify(ok=True)


# ------------------------------------------------------------------ Finansal okuryazarlık mini testi
@app.route("/test", methods=["GET", "POST"])
def test():
    me = owner_id()
    sonuc = None
    if request.method == "POST":
        puan, cevaplar = okuryazarlik.puanla(request.form)
        okuryazarlik.kaydet(me, puan, cevaplar)
        sonuc = {"puan": puan, "cevaplar": cevaplar}
    return render_template("test.html", SORULAR=okuryazarlik.SORULAR, sonuc=sonuc, gecmis=okuryazarlik.gecmis(me))


# ------------------------------------------------------------------ Fon karşılaştırma
@app.route("/karsilastir")
def karsilastir():
    codes = []
    raw = request.args.get("k") or ",".join(request.args.get(f"f{i}", "") for i in range(3))
    for c in raw.replace(" ", ",").split(","):
        c = c.strip().upper()
        if re.fullmatch(r"[A-Z0-9]{2,6}", c) and c not in codes:
            codes.append(c)
    codes = codes[:3]
    for c in codes:   # takipte olmayan fonun fiyatı yoksa bir kez TEFAS'tan çekmeyi dene
        if db.q("SELECT COUNT(*) c FROM prices WHERE fund_code=?", (c,), one=True)["c"] < 2 and \
                db.q("SELECT 1 FROM tefas_funds WHERE code=?", (c,), one=True):
            try:
                from toplayicilar import tefas
                tefas.collect_prices(c)
            except Exception as e:  # noqa
                db.log("HATA", f"TEFAS {c}: {e}")
    rows, notes = analiz.karsilastir(codes) if codes else ([], [])
    radar = [dict(r) for r in db.q("SELECT code, title FROM funds WHERE watched=1 ORDER BY IFNULL(star,0) DESC, code LIMIT 40")]
    for r in rows:
        if r.get("ok"):
            r["dagilim"] = _guvenli(dagilim.getir, r["code"])
    neden = _guvenli(evreler.karsilastir_neden, rows) if len([r for r in rows if r.get("ok")]) >= 1 else None
    return render_template("karsilastir.html", rows=rows, notes=notes, codes=codes, radar=radar, neden=neden)


# ------------------------------------------------------------------ Uygulama olarak yükleme (PWA)
def _static_dir():
    return app.static_folder or os.path.dirname(os.path.abspath(__file__))


@app.get("/manifest.webmanifest")
def pwa_manifest():
    from flask import send_from_directory
    return send_from_directory(_static_dir(), "manifest.webmanifest", mimetype="application/manifest+json")


@app.get("/sw.js")
def pwa_sw():
    from flask import send_from_directory
    r = send_from_directory(_static_dir(), "sw.js", mimetype="application/javascript")
    r.headers["Cache-Control"] = "no-cache"
    r.headers["Service-Worker-Allowed"] = "/"
    return r


@app.route("/hakkinda")
def hakkinda():
    return render_template("hakkinda.html")


if __name__ == "__main__":
    db.init()
    demo_veri.seed()
    print("\n  MERCEK çalışıyor →  http://127.0.0.1:5000   (kapatmak için bu pencerede Ctrl+C)\n")
    try:
        from waitress import serve      # çok ziyaretçiye dayanıklı sunucu (paylaşım linki için)
        serve(app, host="127.0.0.1", port=5000, threads=24, connection_limit=300, channel_timeout=60)
    except ImportError:
        app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
