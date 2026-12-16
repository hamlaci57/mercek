"""Kararlarına geri dön: sanal emirlerdeki karar notlarını sonuçlarıyla birlikte yeniden önüne getirir.

Amaç "kim kazandı" değil, karar vermeyi öğrenmek: o gün ne düşünmüştün, hangi kaynaklara bakmıştın, sonra ne oldu,
bugün yine aynı kararı verir miydin? Tek bir kararın sonucu şansa da bağlı olabilir; bu yüzden sonuçlar
"iyi karar / kötü karar" diye değil, "sonra ne oldu?" diye gösterilir.
"""
from datetime import date, timedelta

import db
from analiz import _tr

GUN_ILK = 7      # bu kadar gün geçince karar listeye girer
GUN_TAM = 30     # bu kadar gün geçince "gözden geçirme zamanı" olur


def _fiyat_on(code, d):
    r = db.q("SELECT date, price FROM prices WHERE fund_code=? AND price>0 AND date<=? ORDER BY date DESC LIMIT 1",
             (code, d), one=True)
    return (r["date"], r["price"]) if r else (None, None)


def liste(owner, hepsi=False):
    bugun = date.today()
    orders = [dict(o) for o in db.q(
        "SELECT o.*, f.title FROM orders o LEFT JOIN funds f ON f.code=o.fund_code WHERE COALESCE(o.owner,'me')=? "
        "AND o.status='GERCEKLESTI' AND o.exec_price IS NOT NULL ORDER BY o.exec_date DESC, o.id DESC", (owner,))]
    out = []
    for o in orders:
        ed = date.fromisoformat(o["exec_date"][:10])
        gecen = (bugun - ed).days
        if gecen < GUN_ILK and not hepsi:
            continue
        hedef = min(bugun, ed + timedelta(days=GUN_TAM)).isoformat()
        d30, p30 = _fiyat_on(o["fund_code"], hedef)
        dn, pn = _fiyat_on(o["fund_code"], bugun.isoformat())
        if not pn:
            continue
        p0 = o["exec_price"]
        deg = (pn / p0 - 1) * 100
        deg30 = (p30 / p0 - 1) * 100 if p30 and gecen >= GUN_TAM else None
        units = o["units"] or 0
        if o["side"] == "AL":
            tl = units * (pn - p0)
            sonuc = (f"Aldığından bu yana fon {'+' if deg >= 0 else '−'}%{_tr(abs(deg), 2)} değişti: bu alım bugün "
                     f"{'+' if tl >= 0 else '−'}₺{_tr(abs(tl), 2)} {'kârda' if tl >= 0 else 'zararda'} "
                     f"(sonradan sattıysan o kısmı da sayılmıştır).")
        else:
            tl = units * (pn - p0)       # satmasaydın ne olurdu
            sonuc = (f"Sattığından bu yana fon {'+' if deg >= 0 else '−'}%{_tr(abs(deg), 2)} değişti: satmasaydın bugün "
                     f"₺{_tr(abs(tl), 2)} {'daha fazlan olurdu' if tl >= 0 else 'daha azın olurdu'}.")
        out.append({**o, "gecen": gecen, "deg": deg, "deg30": deg30, "tl": tl, "sonuc": sonuc, "son_tarih": dn,
                    "zamani": gecen >= GUN_TAM and not o.get("ders") and not o.get("tekrar"),
                    "kaynaklar": [k for k in (o.get("sources") or "").split(",") if k]})
    out.sort(key=lambda x: (not x["zamani"], -x["gecen"] if x["zamani"] else x["gecen"]))
    return out


def ozet(kararlar):
    """Kaynaklara göre küçük karşılaştırma. Az kararla anlamlı değildir; bu yüzden en az 2+2 karar gerekir."""
    alis = [k for k in kararlar if k["side"] == "AL"]
    if not alis:
        return None
    resmi = [k for k in alis if "resmi" in k["kaynaklar"]]
    diger = [k for k in alis if "resmi" not in k["kaynaklar"]]
    sadece_yorum = [k for k in alis if k["kaynaklar"] and set(k["kaynaklar"]) <= {"kullanici"}]
    r = {"n": len(alis), "gozden": sum(1 for k in kararlar if k.get("ders") or k.get("tekrar")),
         "bekleyen": sum(1 for k in kararlar if k["zamani"])}
    if len(resmi) >= 2 and len(diger) >= 2:
        r["resmi"] = sum(k["deg"] for k in resmi) / len(resmi)
        r["diger"] = sum(k["deg"] for k in diger) / len(diger)
        r["n_resmi"], r["n_diger"] = len(resmi), len(diger)
    if sadece_yorum:
        r["sadece_yorum"] = len(sadece_yorum)
    return r


def kaydet(owner, oid, ders, tekrar):
    ders = (ders or "").strip()[:600]
    tekrar = tekrar if tekrar in ("evet", "hayir", "emin_degil") else None
    db.run("UPDATE orders SET ders=?, tekrar=?, ders_at=? WHERE id=? AND COALESCE(owner,'me')=?",
           (ders or None, tekrar, date.today().isoformat(), oid, owner))
