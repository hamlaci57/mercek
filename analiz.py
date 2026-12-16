"""Fon ve portföy analizleri: günlük hareket özeti, olası etkenler, portföy riski ve fon karşılaştırması.

Tüm hesaplar sistemdeki gerçek fiyatlardan yapılır; dil modeli kullanılmaz. Açıklamalar genel eğitim
bilgisidir: bir fiyat hareketinin nedeni kesin olarak bilinemez, bu yüzden "olası etkenler" dili kullanılır.
Al/sat önerisi üretilmez.
"""
import math

import db
import fon_profili

# Fon türüne göre fiyatı en çok etkileyen genel etkenler (eğitim amaçlı, kesin neden değildir)
DRIVERS = {
    "para": "Para piyasası fonlarının fiyatı her gün küçük adımlarla artar; hızını kısa vadeli faizler (TCMB politika faizi, "
            "ters repo oranları) belirler. Belirgin bir günlük düşüş olağan değildir ve fonla ilgili resmî açıklamalara bakmayı gerektirir.",
    "hisse": "Hisse senedi fonları Borsa İstanbul'un genel seyriyle birlikte hareket eder. Faiz kararları, kur hareketleri, "
             "şirket bilançoları ve yabancı yatırımcı giriş-çıkışları günlük dalgalanmanın başlıca nedenleridir.",
    "yabanci_hisse": "Yabancı hisse fonları iki etkene bağlıdır: yurt dışı borsalar (ör. ABD teknoloji hisseleri) ve dolar/TL kuru. "
                     "Yurt dışı borsa düşerken kur yükselirse etkiler birbirini kısmen dengeleyebilir.",
    "altin": "Altın fonları ons altının dünya fiyatı ve dolar/TL kuruyla birlikte hareket eder. Küresel faiz beklentileri ve "
             "jeopolitik gelişmeler ons fiyatını etkiler.",
    "borc": "Borçlanma araçları fonlarında faizler yükseldiğinde elde tutulan tahvillerin fiyatı düşer, faizler düştüğünde yükselir. "
            "Enflasyon verileri ve faiz kararları günlük hareketin başlıca etkenidir.",
    "doviz": "Eurobond ve döviz fonları döviz kuru ile Türkiye'nin dolar cinsi tahvil faizlerine bağlıdır.",
    "degisken": "Değişken ve çoklu varlık fonları hisse, tahvil, altın gibi farklı varlıkları birlikte tutar; günlük hareket, "
                "fonun o andaki dağılımına göre bu piyasaların ortak etkisidir.",
    "karma": "Karma fonlar hisse ve borçlanma araçlarını birlikte tutar; borsa ve faiz hareketlerinin ortak etkisini taşır.",
    "fon_sepeti": "Fon sepeti fonları başka fonlara yatırım yapar; günlük hareket, içindeki fonların (hisse, altın, para piyasası vb.) "
                  "ağırlıklarına göre ortalamasıdır.",
    "endeks": "Endeks fonları takip ettikleri endeksi (ör. BIST 30) yakından izler; endeks ne yaparsa fon da benzerini yapar.",
    "serbest": "Serbest fonlar nitelikli yatırımcıya yöneliktir ve stratejisi geniştir; kaldıraç ve türev araç kullanabilir. "
               "Günlük hareketin nedeni ancak fonun izahnamesi ve portföy raporuyla anlaşılabilir.",
    "emeklilik": "Emeklilik fonlarının hareketi, fonun türüne (hisse, borçlanma, altın, katılım vb.) göre ilgili piyasaya bağlıdır.",
    "genel": "Fonun günlük hareketi, portföyündeki varlıkların (hisse, tahvil, döviz, altın vb.) o günkü fiyat değişimlerinin toplamıdır.",
}


def _title(code):
    r = db.q("SELECT title FROM funds WHERE code=?", (code,), one=True) or \
        db.q("SELECT title FROM tefas_funds WHERE code=?", (code,), one=True)
    return r["title"] if r else code


def _prices(code, n=None):
    rows = db.q("SELECT date, price FROM prices WHERE fund_code=? AND price>0 ORDER BY date", (code,))
    rows = [(r["date"], r["price"]) for r in rows]
    return rows[-n:] if n else rows


def _tr(x, d=1):
    """Türkçe sayı biçimi: 1234.5 -> 1.234,5"""
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def iyelik(sayi):
    """Yazılmış sayıya iyelik eki: '41' -> "41'i", '40' -> "40'ı", '14,8' -> "14,8'i" (okunuşa göre)."""
    t = str(sayi)
    tam, _, ond = t.partition(",")
    birler = {"1": "i", "2": "si", "3": "ü", "4": "ü", "5": "i", "6": "sı", "7": "si", "8": "i", "9": "u"}
    onlar = {"1": "u", "2": "si", "3": "u", "4": "ı", "5": "si", "6": "ı", "7": "i", "8": "i", "9": "ı"}
    ond = ond.rstrip("0")
    if ond:
        return f"{t}'{birler[ond[-1]]}" if ond[-1] in birler else f"{t}'i"
    d = tam.replace(".", "")
    if d and d[-1] != "0":
        return f"{t}'{birler[d[-1]]}"
    if len(d) >= 2 and d[-2] != "0":
        return f"{t}'{onlar[d[-2]]}"
    if len(d) >= 3 and d[-3] != "0":
        return f"{t}'ü"
    return f"{t}'ı" if d == "0" else f"{t}'i"


def _std(xs):
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def gunluk_ozet(code):
    """Fon sayfasındaki 'Bugün ne oldu?' kutusu."""
    rows = _prices(code, 64)
    if len(rows) < 2:
        return None
    (d0, p0), (d1, p1) = rows[-2], rows[-1]
    rets = [(rows[i][0], rows[i][1] / rows[i - 1][1] - 1) for i in range(1, len(rows))]
    today = rets[-1][1] * 100
    sd = _std([r for _, r in rets[:-1]])
    z = abs(rets[-1][1]) / sd if sd else None
    if z is None:
        olagan = None
    elif z < 1:
        olagan = ("sakin", "Bu, fonun son dönemdeki sıradan bir gününe benziyor.")
    elif z < 2:
        olagan = ("orta", "Bu, fonun son dönemdeki ortalamasından biraz daha hareketli bir gün.")
    elif z < 3:
        olagan = ("buyuk", "Bu, fonun son dönemine göre olağandan büyük bir hareket.")
    else:
        olagan = ("cokbuyuk", "Bu, fonun son dönemine göre olağan dışı büyük bir hareket; resmî açıklamalara bakmakta fayda var.")
    son5 = [{"date": d, "pct": r * 100} for d, r in rets[-5:]]
    mx = max((abs(x["pct"]) for x in son5), default=0) or 1
    for x in son5:
        x["w"] = abs(x["pct"]) / mx * 100
    pos = sum(1 for _, r in rets if r > 0)
    best = max(rets, key=lambda x: x[1])
    worst = min(rets, key=lambda x: x[1])
    key = fon_profili.infer_type(_title(code))
    news = [dict(r) for r in db.q(
        "SELECT * FROM items WHERE fund_code=? AND source_type IN ('resmi','haber') AND published_at>=date(?, '-7 day') "
        "ORDER BY published_at DESC LIMIT 3", (code, d1))]
    market = [dict(r) for r in db.q(
        "SELECT * FROM items WHERE fund_code IS NULL AND source_type IN ('resmi','haber') AND published_at>=date(?, '-3 day') "
        "ORDER BY published_at DESC LIMIT 3", (d1,))]
    return {"date": d1, "prev_date": d0, "price": p1, "prev": p0, "diff": p1 - p0, "pct": today,
            "sd": sd * 100 if sd else None, "olagan": olagan, "son5": son5,
            "pos_ratio": pos / len(rets) * 100, "n": len(rets),
            "best": {"date": best[0], "pct": best[1] * 100}, "worst": {"date": worst[0], "pct": worst[1] * 100},
            "tur": fon_profili.PROFILES[key]["ad"], "driver": DRIVERS.get(key, DRIVERS["genel"]),
            "news": news, "market": market}


def portfoy_riski(positions):
    """positions: [{'code','value','category'(ops.)}]. Portföyün ağırlıklı riski, yoğunlaşması ve geçmiş davranışı."""
    pos = [p for p in positions if (p.get("value") or 0) > 0]
    total = sum(p["value"] for p in pos)
    if not pos or total <= 0:
        return None
    for p in pos:
        p["w"] = p["value"] / total
        r = fon_profili.risk_info(p["code"], try_fetch=False)
        p["risk"] = r["level"] if r else None
        p["tur"] = fon_profili.PROFILES[fon_profili.infer_type(_title(p["code"]))]["ad"]
    rw = sum(p["w"] for p in pos if p["risk"])
    avg_risk = sum(p["w"] * p["risk"] for p in pos if p["risk"]) / rw if rw else None
    turler = {}
    for p in pos:
        turler[p["tur"]] = turler.get(p["tur"], 0) + p["w"] * 100
    turler = sorted(turler.items(), key=lambda x: -x[1])
    big = max(pos, key=lambda p: p["w"])
    high = sum(p["w"] for p in pos if (p["risk"] or 0) >= 6) * 100
    low = sum(p["w"] for p in pos if p["risk"] and p["risk"] <= 2) * 100

    # Geçmiş davranış: bugünkü ağırlıklarla son ~3 ayın günlük portföy getirisi
    series = {p["code"]: dict(_prices(p["code"], 64)) for p in pos}
    dates = sorted(set.intersection(*[set(s) for s in series.values()])) if series else []
    hist = None
    if len(dates) >= 15:
        rets = []
        for i in range(1, len(dates)):
            a, b = dates[i - 1], dates[i]
            rets.append(sum(p["w"] * (series[p["code"]][b] / series[p["code"]][a] - 1) for p in pos))
        sd = _std(rets)
        vol = sd * math.sqrt(252) * 100 if sd else None
        idx, peak, mdd = 1.0, 1.0, 0.0
        for r in rets:
            idx *= 1 + r
            peak = max(peak, idx)
            mdd = min(mdd, idx / peak - 1)
        worst = min(rets)
        hist = {"from": dates[0], "to": dates[-1], "n": len(rets), "vol": vol,
                "risk_class": fon_profili.risk_class(vol) if vol is not None else None,
                "mdd": mdd * 100, "worst": worst * 100, "worst_tl": worst * total, "ret": (idx - 1) * 100}

    notes = []
    if big["w"] >= 0.5 and len(pos) > 1:
        notes.append(f"Portföyünün %{_tr(big['w'] * 100, 0)}'i tek fonda ({big['code']}). Bu fon %10 düşerse portföyün "
                     f"yaklaşık %{_tr(big['w'] * 10)} düşer.")
    elif len(pos) == 1:
        notes.append(f"Portföyün tek bir fondan ({big['code']}) oluşuyor; fonun her hareketi portföyüne aynen yansır.")
    if turler and turler[0][1] >= 70 and len(pos) > 1:
        notes.append(f"Fonların farklı olsa da %{_tr(turler[0][1], 0)}'i aynı türde ({turler[0][0].lower()}); "
                     "aynı türdeki fonlar genellikle birlikte hareket eder.")
    if len(turler) >= 3:
        notes.append(f"Paran {len(turler)} farklı fon türüne dağılmış; türler farklı etkenlere bağlı olduğundan "
                     "biri düşerken diğeri dengeleyebilir.")
    if high >= 40:
        notes.append(f"Portföyünün %{_tr(high, 0)}'i risk değeri 6–7 olan fonlarda: kısa vadede sert iniş-çıkışlar normaldir.")
    if low >= 60:
        notes.append(f"Portföyünün %{_tr(low, 0)}'i risk değeri 1–2 olan fonlarda: dalgalanma düşüktür ama getiri "
                     "enflasyonun gerisinde kalabilir.")
    if hist and hist["vol"] is not None:
        notes.append(f"Bugünkü dağılımla son {hist['n']} işlem gününde portföyün en kötü günündeki düşüş %{_tr(abs(hist['worst']), 2)} "
                     f"(bugünkü tutarla yaklaşık {_tr(abs(hist['worst_tl']), 0)} TL), zirveden en büyük düşüşü "
                     f"%{_tr(abs(hist['mdd']))} olurdu.")
    return {"total": total, "n": len(pos), "avg_risk": avg_risk, "turler": turler, "big": big,
            "positions": sorted(pos, key=lambda p: -p["w"]), "hist": hist, "notes": notes}


def karsilastir(codes):
    out = []
    for c in codes:
        rows = _prices(c, 64)
        if not rows:
            out.append({"code": c, "title": _title(c), "ok": False})
            continue
        perf = fon_profili.performance(c, try_fetch=False) or {}
        r = fon_profili.risk_info(c, perf=perf or None)
        rets = [rows[i][1] / rows[i - 1][1] - 1 for i in range(1, len(rows))]
        f = db.q("SELECT buy_valor, sell_valor FROM funds WHERE code=?", (c,), one=True)
        title = _title(c)
        key = fon_profili.infer_type(title)
        bv, sv = (f["buy_valor"], f["sell_valor"]) if f else ((0, 1) if key == "para" else (1, 2))
        out.append({"code": c, "title": title, "ok": True, "tur": fon_profili.PROFILES[key]["ad"],
                    "price": rows[-1][1], "date": rows[-1][0], "d1": rets[-1] * 100 if rets else None,
                    "w1": perf.get("w1"), "m1": perf.get("m1"), "m3": perf.get("m3"), "vol": perf.get("vol"),
                    "mdd": perf.get("mdd"), "risk": r["level"] if r else None, "risk_src": r["source"] if r else None,
                    "pos": sum(1 for x in rets if x > 0) / len(rets) * 100 if rets else None, "bv": bv, "sv": sv,
                    "series": [{"date": d, "price": p} for d, p in rows]})
    ok = [x for x in out if x["ok"]]
    notes = []
    if len(ok) >= 2:
        def best(k, rev=True, label="", fmt="{:+.2f}%"):
            xs = [x for x in ok if x.get(k) is not None]
            if len(xs) >= 2:
                x = sorted(xs, key=lambda x: x[k], reverse=rev)[0]
                notes.append(label.format(code=x["code"], v=fmt.format(x[k]).replace(".", ",")))
        best("m3", True, "Son 3 ayda en çok yükselen: {code} ({v}).")
        best("vol", False, "Dalgalanması en düşük olan: {code} (yıllık %{v}).", "{:.1f}")
        best("mdd", True, "Zirveden en az düşen: {code} ({v}).")
        valors = {(x["bv"], x["sv"]) for x in ok}
        if len(valors) > 1:
            fast = min(ok, key=lambda x: x["sv"])
            notes.append(f"Satışta parası en hızlı hesaba geçen: {fast['code']} (T+{fast['sv']}).")
    return out, notes


def portfoy_gecmisi(owner):
    """Sanal portföyün günlük toplam değeri (nakit + bekleyen alım + fonlar), ilk emirden bugüne."""
    orders = [dict(o) for o in db.q("SELECT * FROM orders WHERE status!='IPTAL' AND COALESCE(owner,'me')=? ORDER BY id",
                                    (owner,))]
    if not orders:
        return []
    start = min(o["order_date"] for o in orders)
    codes = sorted({o["fund_code"] for o in orders})
    px = {c: _prices(c) for c in codes}
    dates = sorted({d for c in codes for d, _ in px[c] if d >= start} | {start})
    out = []
    idx = {c: 0 for c in codes}
    last = {c: None for c in codes}
    for d in dates:
        for c in codes:
            s = px[c]
            while idx[c] < len(s) and s[idx[c]][0] <= d:
                last[c] = s[idx[c]][1]
                idx[c] += 1
        cash, pending, units = db.START_CASH, 0.0, {}
        for o in orders:
            c = o["fund_code"]
            if o["side"] == "AL":
                if o["order_date"] > d:
                    continue
                cash -= o["amount"]
                if o["status"] == "GERCEKLESTI" and (o["exec_date"] or "") <= d:
                    units[c] = units.get(c, 0) + o["units"]
                else:
                    pending += o["amount"]
            elif o["status"] == "GERCEKLESTI" and (o["exec_date"] or "") <= d:
                units[c] = units.get(c, 0) - o["units"]
                cash += o["units"] * o["exec_price"]
        val = sum(u * (last[c] or 0) for c, u in units.items() if u > 1e-9)
        out.append({"date": d, "total": cash + pending + val})
    return out


def gunun_ozeti(positions, owner):
    """Ana sayfa 'Bugün portföyünde ne oldu?' kutusu. positions: [{'code','value','src'}] (banka + sanal)."""
    pos = [p for p in positions if (p.get("value") or 0) > 0]
    if not pos:
        return None
    total = sum(p["value"] for p in pos)
    movers, wsum, tl = [], 0.0, 0.0
    for p in pos:
        rows = db.q("SELECT date, price FROM prices WHERE fund_code=? AND price>0 ORDER BY date DESC LIMIT 2", (p["code"],))
        if len(rows) < 2:
            continue
        ch = rows[0]["price"] / rows[1]["price"] - 1
        prev_val = p["value"] / (1 + ch)
        tl += p["value"] - prev_val
        wsum += prev_val
        movers.append({"code": p["code"], "pct": ch * 100, "src": p.get("src", ""), "date": rows[0]["date"]})
    if not movers:
        return None
    merged = {}
    for m in movers:
        merged.setdefault(m["code"], m)
    movers = sorted(merged.values(), key=lambda m: m["pct"])
    codes = [m["code"] for m in movers]
    ph = ",".join("?" * len(codes))
    resmi = db.q(f"SELECT COUNT(*) c FROM items WHERE source_type='resmi' AND fund_code IN ({ph}) "
                 f"AND published_at>=date('now','-1 day')", codes, one=True)["c"]
    unread = db.q("SELECT COUNT(*) c FROM notifications WHERE owner=? AND read=0", (owner,), one=True)["c"]
    return {"total": total, "tl": tl, "pct": (tl / wsum * 100) if wsum else 0, "n": len(movers),
            "up": [m for m in reversed(movers) if m["pct"] > 0][:2], "down": [m for m in movers if m["pct"] < 0][:2],
            "date": max(m["date"] for m in movers), "resmi": resmi, "unread": unread}
