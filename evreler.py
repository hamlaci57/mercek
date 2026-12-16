"""Portföy evreleri ve "neden böyle oldu?" açıklamaları.

Bir portföyün değer grafiğini yükseliş / düşüş / yatay evrelere ayırır ve her evre için:
  * hangi fonun ne kadar katkı yaptığını (TL ve fon fiyatının yüzde değişimi),
  * o fon türünü genelde neyin etkilediğini,
  * o tarihlerde sistemdeki resmî açıklama ve haberleri,
  * evre içindeki alım-satımları
listeler. Karşılaştırma sayfası için de her fonun en sert gününü ve o günün çevresindeki kayıtları bulur.

Her şey sistemdeki gerçek fiyatlardan ve kayıtlardan hesaplanır; dil modeli kullanılmaz. Bir fiyat hareketinin
kesin nedeni bilinemez: açıklamalar "olası etken" ve "o tarihlerdeki kayıtlar" diliyle yazılır. Al/sat önerisi yoktur.
"""
from datetime import date, datetime, timedelta

import db
import fon_profili
from analiz import DRIVERS, _prices, _std, _title, _tr, iyelik

ONCELIK = {"resmi": 0, "haber": 1, "kullanici": 2, "ai": 3}


def _gun(d, n):
    return (datetime.strptime(d[:10], "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def _tarih(d):
    return f"{d[8:10]}.{d[5:7]}.{d[:4]}"


def _ilk_cumle(t):
    i = t.find(". ")
    return t[:i + 1] if i > 0 else t


def kayitlar(codes, d_from, d_to, limit=4, turler=("resmi", "haber", "kullanici")):
    """Verilen fonlar için [d_from, d_to] aralığındaki kayıtlar; önce resmî, sonra haber, sonra yorum."""
    codes = [c for c in codes if c]
    if not codes:
        return []
    ph, th = ",".join("?" * len(codes)), ",".join("?" * len(turler))
    rows = [dict(r) for r in db.q(
        f"SELECT * FROM items WHERE fund_code IN ({ph}) AND source_type IN ({th}) AND substr(published_at,1,10)>=? "
        f"AND substr(published_at,1,10)<=? ORDER BY published_at DESC", (*codes, *turler, d_from, d_to))]
    rows.sort(key=lambda r: (ONCELIK.get(r["source_type"], 9),
                             -int(r["published_at"][:10].replace("-", "")) if r["published_at"] else 0))
    return rows[:limit]


def _kelimeler(t):
    import re
    t = (t or "").translate(str.maketrans("İIŞĞÜÖÇ", "iışğüöç")).lower()
    return {w for w in re.findall(r"[a-zçğıöşü0-9]{5,}", t)}


def piyasa_kayitlari(d_from, d_to, limit=2, ilgili=None):
    """Fon kodu olmayan genel piyasa kayıtları. ilgili: fona ait kayıtlar verilirse onlarla ortak kelimesi olanlar öne alınır."""
    rows = [dict(r) for r in db.q(
        "SELECT * FROM items WHERE fund_code IS NULL AND source_type IN ('resmi','haber') AND substr(published_at,1,10)>=? "
        "AND substr(published_at,1,10)<=? ORDER BY published_at DESC", (d_from, d_to))]
    ref = set()
    for it in ilgili or []:
        ref |= _kelimeler((it.get("title") or "") + " " + (it.get("content") or ""))
    for r in rows:
        r["_skor"] = len(ref & _kelimeler((r["title"] or "") + " " + (r["content"] or ""))) if ref else 0
    rows.sort(key=lambda r: (-r["_skor"], r["source_type"] != "resmi"))
    if ref:
        top = rows[0]["_skor"] if rows else 0
        rows = [r for r in rows if r["_skor"] >= max(3, top * 0.6)]
    return rows[:limit]


def ek_nin(code):
    """Fon kodu + ilgi eki: AAL'nin, TTE'nin, TAU'nun, ZPO'nun (harfler okunduğu gibi: a, be, ce, ... ka, le)."""
    son = (code or "x")[-1].upper()
    sesli = {"A": "a", "I": "ı", "O": "o", "U": "u", "Ö": "ö", "Ü": "ü", "K": "a"}.get(son, "e")
    ek = {"a": "nın", "ı": "nın", "o": "nun", "u": "nun", "ö": "nün", "ü": "nün"}.get(sesli, "nin")
    return f"{code}'{ek}"


def _tur_key(code):
    return fon_profili.infer_type(_title(code))


def _zigzag(vals, thr):
    """Değer dizisinde, thr kadar geri dönüş olunca dönüm noktası sayan basit zigzag. Dönüm indekslerini döndürür."""
    n = len(vals)
    if n < 2:
        return [0, max(n - 1, 0)]
    piv = [0]
    yon = 0                     # 1 yükseliş, -1 düşüş
    ext_i = 0
    for i in range(1, n):
        v, e = vals[i], vals[ext_i]
        if yon == 0:
            if v - vals[0] >= thr:
                yon, ext_i = 1, i
            elif vals[0] - v >= thr:
                yon, ext_i = -1, i
            elif abs(v - vals[0]) > abs(e - vals[0]):
                ext_i = i
        elif yon == 1:
            if v >= e:
                ext_i = i
            elif e - v >= thr:
                piv.append(ext_i)
                yon, ext_i = -1, i
        else:
            if v <= e:
                ext_i = i
            elif v - e >= thr:
                piv.append(ext_i)
                yon, ext_i = 1, i
    if yon != 0 and ext_i not in piv and ext_i != n - 1:
        piv.append(ext_i)
    if piv[-1] != n - 1:
        piv.append(n - 1)
    return sorted(set(piv))


def _evrele(dates, cum, ref, contrib, px, trades, max_evre=6, birim="portföyün"):
    """cum: birikimli kâr/zarar (TL). ref: yüzde hesabı için o günkü riskli tutar. contrib: {kod: [günlük TL katkı]}.
    px: {kod: [o günkü fiyat ya da None]}. trades: [(tarih, metin)]."""
    n = len(dates)
    if n < 3:
        return []
    genlik = max(cum) - min(cum)
    ort = sum(r for r in ref if r) / max(1, sum(1 for r in ref if r))
    thr = max(genlik * 0.1, ort * 0.008, 1.0)
    piv = _zigzag(cum, thr)
    while len(piv) - 1 > max_evre:
        thr *= 1.4
        piv = _zigzag(cum, thr)
    if len(piv) > 2 and piv[-1] - piv[-2] < 3:      # son 1-2 günlük kıpırtı ayrı evre sayılmaz
        piv.pop(-2)
    out = []
    for k in range(len(piv) - 1):
        i0, i1 = piv[k], piv[k + 1]
        if i1 <= i0:
            continue
        chg = cum[i1] - cum[i0]
        rs = [r for r in ref[i0:i1 + 1] if r]
        base = sum(rs) / len(rs) if rs else 0      # evre boyunca fonlardaki ortalama tutar
        pct = chg / base * 100 if base else 0.0
        if abs(pct) < 0.3:
            yon = "yatay"
        else:
            yon = "yukselis" if chg > 0 else "dusus"
        katki = []
        for c, arr in contrib.items():
            tl = sum(arr[i0 + 1:i1 + 1])
            p0 = next((px[c][j] for j in range(i0, i1 + 1) if px[c][j]), None)
            p1 = next((px[c][j] for j in range(i1, i0 - 1, -1) if px[c][j]), None)
            fpct = (p1 / p0 - 1) * 100 if p0 and p1 else None
            if abs(tl) > 0.005:
                katki.append({"code": c, "tl": tl, "pct": fpct})
        katki.sort(key=lambda x: -abs(x["tl"]))
        gunluk = [cum[j] - cum[j - 1] for j in range(i0 + 1, i1 + 1)]
        sert = None
        if gunluk:
            j = min(range(len(gunluk)), key=lambda t: gunluk[t]) if yon != "yukselis" else \
                max(range(len(gunluk)), key=lambda t: gunluk[t])
            if abs(gunluk[j]) > 0.005:
                di = i0 + 1 + j
                fon_gun = sorted(((c, contrib[c][di]) for c in contrib), key=lambda x: -abs(x[1]))
                fc = fon_gun[0][0] if fon_gun and abs(fon_gun[0][1]) > 0.005 else None
                fp = None
                if fc and px[fc][di] and px[fc][di - 1]:
                    fp = (px[fc][di] / px[fc][di - 1] - 1) * 100
                sert = {"date": dates[di], "tl": gunluk[j], "fon": fc, "fon_pct": fp,
                        "kayit": kayitlar([fc], _gun(dates[di], -3), _gun(dates[di], 1), 2) if fc else []}
        d0, d1 = dates[i0], dates[i1]
        bas = [x["code"] for x in katki[:3]]
        ev = kayitlar(bas, _gun(d0, -3), d1, 4)
        if sert:
            ids = {e["id"] for e in ev}
            sert["kayit"] = [e for e in sert["kayit"] if e["id"] not in ids]
        piyasa = piyasa_kayitlari(_gun(d0, -2), d1, 2) if len(ev) < 2 else []
        islemler = sorted(t for t in trades if (d0 < t[0] <= d1) or (k == 0 and t[0] == d0))
        # Açıklama cümleleri
        ad = {"yukselis": "yükseliş", "dusus": "düşüş", "yatay": "yatay seyir"}[yon]
        cum_tl = ("+" if chg >= 0 else "−") + "₺" + _tr(abs(chg), 2)
        metin = [f"{_tarih(d0)} – {_tarih(d1)} arasında {birim} fiyat hareketlerinden gelen değişimi {cum_tl} "
                 f"({'+' if pct >= 0 else '−'}%{_tr(abs(pct), 2)})."]
        if katki and yon != "yatay":
            ana = katki[0]
            ayni = [x for x in katki if (x["tl"] > 0) == (chg > 0)]
            pay = (ana["tl"] / sum(x["tl"] for x in ayni) * 100) if ayni and (ana["tl"] > 0) == (chg > 0) else None
            s = f"Bu {'yükselişin' if yon == 'yukselis' else 'düşüşün'} en büyük kaynağı {ana['code']}"
            if ana["pct"] is not None:
                s += f": fonun fiyatı bu dönemde {'+' if ana['pct'] >= 0 else '−'}%{_tr(abs(ana['pct']), 2)} değişti"
            s += f" ve portföye {('+' if ana['tl'] >= 0 else '−')}₺{_tr(abs(ana['tl']), 2)} etki etti"
            if pay and len(ayni) > 1 and pay < 99.5:
                s += f" (bu yöndeki değişimin %{iyelik(_tr(pay, 0))})"
            metin.append(s + ".")
            ters = [x for x in katki[1:] if (x["tl"] > 0) != (chg > 0) and abs(x["tl"]) >= abs(chg) * 0.15]
            if ters:
                t = ters[0]
                metin.append(f"{t['code']} ise ters yönde hareket edip etkiyi {('+' if t['tl'] >= 0 else '−')}₺{_tr(abs(t['tl']), 2)} "
                             f"{'azalttı' if yon == 'dusus' else 'törpüledi'}.")
        elif yon == "yatay":
            metin.append("Fonlarının hareketleri küçük kaldı ya da birbirini dengeledi.")
        surucu = None
        if katki:
            tk = _tur_key(katki[0]["code"])
            surucu = {"code": katki[0]["code"], "tur": fon_profili.PROFILES[tk]["ad"],
                      "text": _ilk_cumle(DRIVERS.get(tk, DRIVERS["genel"]))}
        out.append({"no": len(out) + 1, "i0": i0, "i1": i1, "d0": d0, "d1": d1, "yon": yon, "ad": ad,
                    "tl": chg, "pct": pct, "katki": katki[:4], "sert": sert, "kayit": ev, "piyasa": piyasa,
                    "islemler": islemler, "metin": metin, "surucu": surucu})
    return out


def _hizala(codes, dates):
    """Her fon için verilen günlerde geçerli fiyat (o gün ya da öncesindeki son fiyat)."""
    px = {}
    for c in codes:
        s = _prices(c)
        arr, j, last = [], 0, None
        for d in dates:
            while j < len(s) and s[j][0] <= d:
                last = s[j][1]
                j += 1
            arr.append(last)
        px[c] = arr
    return px


def _ozet(evreler, toplam_tl, birim):
    if not evreler:
        return None
    son = evreler[-1]
    dus = [e for e in evreler if e["yon"] == "dusus"]
    en_kotu = min(dus, key=lambda e: e["tl"]) if dus else None
    s = f"Grafik {len(evreler)} evreye ayrıldı. "
    if en_kotu:
        ana = en_kotu["katki"][0]["code"] if en_kotu["katki"] else None
        s += (f"En büyük düşüş {en_kotu['no']}. evrede ({_tarih(en_kotu['d0'])} – {_tarih(en_kotu['d1'])}): "
              f"−₺{_tr(abs(en_kotu['tl']), 2)}" + (f", büyük kısmı {ana} kaynaklı. " if ana else ". "))
    s += f"Şu anki evre: {son['ad']}."
    return s


# ------------------------------------------------------------------ Sanal portföy
def sanal(owner):
    orders = [dict(o) for o in db.q("SELECT * FROM orders WHERE status!='IPTAL' AND COALESCE(owner,'me')=? ORDER BY id",
                                    (owner,))]
    if not orders:
        return None
    start = min(o["order_date"] for o in orders)
    codes = sorted({o["fund_code"] for o in orders})
    s_all = {c: _prices(c) for c in codes}
    dates = sorted({d for c in codes for d, _ in s_all[c] if d >= start} | {start})
    if len(dates) < 3:
        return None
    px = _hizala(codes, dates)
    totals, units_by = [], []
    for t, d in enumerate(dates):
        cash, pending, units = db.START_CASH, 0.0, {}
        for o in orders:
            c = o["fund_code"]
            done = o["status"] == "GERCEKLESTI" and (o["exec_date"] or "") <= d
            if o["side"] == "AL":
                if o["order_date"] > d:
                    continue
                cash -= o["amount"]
                if done:
                    units[c] = units.get(c, 0) + o["units"]
                else:
                    pending += o["amount"]
            elif done:
                units[c] = units.get(c, 0) - o["units"]
                cash += o["units"] * o["exec_price"]
        totals.append(cash + pending + sum(u * (px[c][t] or 0) for c, u in units.items() if u > 1e-9))
        units_by.append(units)
    contrib = {c: [0.0] * len(dates) for c in codes}
    for t in range(1, len(dates)):
        for c, u in units_by[t - 1].items():
            if u > 1e-9 and px[c][t] and px[c][t - 1]:
                contrib[c][t] = u * (px[c][t] - px[c][t - 1])
    cum = [0.0]
    for t in range(1, len(dates)):
        cum.append(cum[-1] + sum(contrib[c][t] for c in codes))
    ref = [sum(u * (px[c][t] or 0) for c, u in units_by[t].items() if u > 1e-9) or None for t in range(len(dates))]
    trades = []
    for o in orders:
        if o["status"] == "GERCEKLESTI" and o["exec_date"]:
            if o["side"] == "AL":
                trades.append((o["exec_date"], f"{o['fund_code']} alımın gerçekleşti (₺{_tr(o['amount'], 2)})"))
            else:
                trades.append((o["exec_date"], f"{o['fund_code']} satışın gerçekleşti ({_tr(o['units'], 2)} pay)"))
    ev = _evrele(dates, cum, ref, contrib, px, trades, birim="sanal fonlarının")
    seri = [{"date": d, "v": v} for d, v in zip(dates, totals)]
    return {"seri": seri, "evreler": ev, "ozet": _ozet(ev, cum[-1], "sanal"), "tur": "deger"}


# ------------------------------------------------------------------ Bankadaki fonlar
def banka(hold, ornek=False, gun=180):
    """hold: Fonlarım satırları. Gerçek kullanıcıda pay adetleri banka hareketlerinden (bank_tx) zamana yayılır;
    yalnızca 'elde' özeti olan fonlar dönem boyunca aynı adetle tutulmuş varsayılır."""
    hold = [h for h in hold if h.get("value") and not h.get("tasfiye")]
    if not hold:
        return None
    bugun = date.today().isoformat()
    en_eski = (date.today() - timedelta(days=gun)).isoformat()
    olaylar = {}          # kod -> [(tarih, +/- pay)]
    sabit = {}            # kod -> pay (dönem başından beri)
    varsayim = []
    trades = []
    for h in hold:
        c = h["code"]
        if ornek:
            olaylar.setdefault(c, []).append((h.get("alis_tarihi") or h.get("last") or en_eski, h["units"]))
            continue
        import banka_pdf
        txs = [dict(t) for t in db.q("SELECT * FROM bank_tx WHERE fund_code=? ORDER BY date, id", (c,))
               if (t["bank"] or banka_pdf.NO_BANK) == h.get("bank")]
        hareket = [t for t in txs if t["side"] in ("AL", "SAT")]
        net = sum((t["units"] or 0) * (1 if t["side"] == "AL" else -1) for t in hareket)
        if hareket and abs(net - h["units"]) <= max(1e-6, h["units"] * 0.02):
            for t in hareket:
                olaylar.setdefault(c, []).append((t["date"], (t["units"] or 0) * (1 if t["side"] == "AL" else -1)))
                trades.append((t["date"], f"{c} {'alımı' if t['side'] == 'AL' else 'satışı'} ({_tr(t['units'] or 0, 2)} pay)"))
        else:
            sabit[c] = sabit.get(c, 0) + h["units"]
            varsayim.append(c)
    codes = sorted(set(olaylar) | set(sabit))
    ilk = min([d for v in olaylar.values() for d, _ in v] + ([en_eski] if sabit else []) or [en_eski])
    dates = sorted({d for c in codes for d, p in _prices(c) if ilk <= d <= bugun})
    if len(dates) < 3:
        return None
    px = _hizala(codes, dates)
    units_by = []
    for d in dates:
        u = dict(sabit)
        for c, ol in olaylar.items():
            u[c] = u.get(c, 0) + sum(x for dd, x in ol if dd <= d)
        units_by.append(u)
    contrib = {c: [0.0] * len(dates) for c in codes}
    for t in range(1, len(dates)):
        for c, u in units_by[t - 1].items():
            if u > 1e-9 and px[c][t] and px[c][t - 1]:
                contrib[c][t] = u * (px[c][t] - px[c][t - 1])
    cum = [0.0]
    for t in range(1, len(dates)):
        cum.append(cum[-1] + sum(contrib[c][t] for c in codes))
    ref = [sum(u * (px[c][t] or 0) for c, u in units_by[t].items() if u > 1e-9) or None for t in range(len(dates))]
    ev = _evrele(dates, cum, ref, contrib, px, trades, birim="bankadaki fonlarının")
    seri = [{"date": d, "v": v, "deger": r or 0} for d, v, r in zip(dates, cum, ref)]
    return {"seri": seri, "evreler": ev, "ozet": _ozet(ev, cum[-1], "banka"), "tur": "kar", "varsayim": varsayim,
            "baslangic": dates[0]}


# ------------------------------------------------------------------ Fon karşılaştırma: neden?
def karsilastir_neden(rows):
    """karsilastir() satırları için her fonun en sert gününü ve o günün çevresindeki kayıtları bulur."""
    ok = [r for r in rows if r.get("ok") and len(r.get("series") or []) > 5]
    out = []
    for r in ok:
        s = r["series"]
        rets = [(s[i]["date"], s[i]["price"] / s[i - 1]["price"] - 1) for i in range(1, len(s))]
        toplam = s[-1]["price"] / s[0]["price"] - 1
        key = _tur_key(r["code"])
        dd, rmin = min(rets, key=lambda x: x[1])
        diger = [x for d, x in rets if d != dd]
        sd = _std(diger) or 0
        ort = sum(diger) / len(diger) if diger else 0
        z = (ort - rmin) / sd if sd else None
        olagan_disi = rmin < 0 and ((z is not None and z >= 4) or (key == "para" and rmin < -0.001))
        haric = (1 + toplam) / (1 + rmin) - 1 if olagan_disi else None
        ev = kayitlar([r["code"]], _gun(dd, -4), _gun(dd, 1), 3)
        resmi = kayitlar([r["code"]], s[0]["date"], s[-1]["date"], 3, ("resmi",))
        ids = {e["id"] for e in ev}
        resmi = [e for e in resmi if e["id"] not in ids]
        metin = []
        if olagan_disi:
            metin.append(f"{_tarih(dd)} tarihinde fiyat tek günde −%{_tr(abs(rmin) * 100, 2)} düştü. Bu, fonun kendi olağan "
                         f"günlük hareketinin çok dışında" + (f" (normalde ortalama ±%{_tr(sd * 100, 3)})" if sd else "") + ".")
            if key in ("para", "borc"):
                metin.append("Para piyasası ve borçlanma araçları fonlarında böyle ani, tek günlük bir düşüş genellikle "
                             "fondaki bir tahvil ya da bononun ihraççısının ödeme yapamaması (temerrüt) ve fonun bu varlık "
                             "için karşılık ayırması ya da değerlemesini düşürmesiyle oluşur.")
            else:
                metin.append("Böyle ani bir düşüş, fona özel bir olaydan (bir varlığın değerlemesinin düşürülmesi, karşılık "
                             "ayrılması gibi) ya da piyasada çok sert bir günden kaynaklanabilir.")
            metin.append(f"Bu gün olmasaydı fonun dönem getirisi yaklaşık {'+' if haric >= 0 else '−'}%{_tr(abs(haric) * 100, 2)} "
                         f"olurdu (gerçekleşen: {'+' if toplam >= 0 else '−'}%{_tr(abs(toplam) * 100, 2)}).")
        elif rmin >= 0:
            metin.append(f"Dönem boyunca hiç düşüş günü olmadı; en zayıf günü bile {_tarih(dd)} (+%{_tr(rmin * 100, 2)}).")
            metin.append(_ilk_cumle(DRIVERS.get(key, DRIVERS["genel"])))
        else:
            metin.append(f"Dönemdeki en sert günü {_tarih(dd)} (−%{_tr(abs(rmin) * 100, 2)}); bu, fonun "
                         "olağan dalgalanması içinde kalıyor.")
            metin.append(_ilk_cumle(DRIVERS.get(key, DRIVERS["genel"])))
        piyasa = piyasa_kayitlari(_gun(dd, -3), _gun(dd, 1), 2, ilgili=ev or None) if olagan_disi else []
        out.append({"code": r["code"], "title": r["title"], "tur": fon_profili.PROFILES[key]["ad"], "gun": dd, "piyasa": piyasa,
                    "gun_pct": rmin * 100, "olagan_disi": olagan_disi, "toplam": toplam * 100,
                    "haric": haric * 100 if haric is not None else None, "kayit": ev, "resmi": resmi, "metin": metin})
    # Fonlar arasındaki farkı açıklayan kısa cümle
    fark = None
    if len(out) >= 2:
        geri = min(out, key=lambda x: x["toplam"])
        ileri = max(out, key=lambda x: x["toplam"])
        if geri["olagan_disi"] and geri["haric"] is not None and ileri["code"] != geri["code"]:
            kapanan = geri["haric"] - geri["toplam"]
            acik = ileri["toplam"] - geri["toplam"]
            if acik > 0:
                oran = min(100, kapanan / acik * 100)
                fark = (f"{ek_nin(geri['code'])} {ek_nin(ileri['code'])} gerisinde kalmasının (%{_tr(acik, 2)} puan) yaklaşık "
                        f"%{iyelik(_tr(oran, 0))} {_tarih(geri['gun'])} tarihindeki tek günlük düşüşten geliyor.")
                if geri["kayit"]:
                    k = geri["kayit"][0]
                    tur = {"resmi": "resmî açıklama", "haber": "haber", "kullanici": "kullanıcı yorumu"}.get(k["source_type"], "kayıt")
                    fark += f" O günlere ait {tur}: “{k['title']}” ({k['source_name']})."
                else:
                    fark += " Sistemde o güne ait bir kayıt yok; fonun KAP sayfasındaki 'Genel Açıklama' bildirimlerine bakmakta fayda var."
    return {"fonlar": out, "fark": fark}
