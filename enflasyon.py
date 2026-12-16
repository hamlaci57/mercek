"""Enflasyon ve reel getiri.

Reel getiri, kazancın enflasyondan arındırılmış hâlidir: paranın "satın alma gücü" ne kadar arttı?
  reel = (1 + nominal getiri) / (1 + aynı dönemdeki enflasyon) - 1
Örnek: fon %30 kazandırdı, aynı sürede fiyatlar %25 arttıysa reel getiri (1,30 / 1,25) - 1 = %4.

Veri: TÜİK Tüketici Fiyat Endeksi (TÜFE), aylık değişim oranları (%). TÜİK her ayın 3'ünde bir önceki ayı açıklar;
yeni ay açıklandıkça aşağıdaki tabloya bir satır eklenir. Son açıklanan aydan sonraki günler için son ayın oranı
varsayılır ve sonuç "tahmini" diye işaretlenir.
Kaynak: TÜİK TÜFE bültenleri (Ocak 2025 – Kasım 2026). 2025 yılı: yıllık %30,89; 2026 Ocak–Kasım: %28,94.
"""
import calendar
from datetime import date, datetime

TUFE_AYLIK = {
    "2025-01": 5.03, "2025-02": 2.27, "2025-03": 2.46, "2025-04": 3.00, "2025-05": 1.53, "2025-06": 1.37,
    "2025-07": 2.06, "2025-08": 2.04, "2025-09": 3.23, "2025-10": 2.55, "2025-11": 0.87, "2025-12": 0.89,
    "2026-01": 4.84, "2026-02": 2.96, "2026-03": 1.94, "2026-04": 4.18, "2026-05": 1.71, "2026-06": 0.99,
    "2026-07": 1.78, "2026-08": 1.84, "2026-09": 1.84, "2026-10": 2.58, "2026-11": 1.11,
}
SON_AY = max(TUFE_AYLIK)
ILK_AY = min(TUFE_AYLIK)
KAYNAK = "TÜİK TÜFE (aylık değişim), son veri: Kasım 2026"


def _d(x):
    if isinstance(x, date):
        return x
    return datetime.strptime(str(x)[:10], "%Y-%m-%d").date()


def _ay_orani(y, m):
    k = f"{y:04d}-{m:02d}"
    if k in TUFE_AYLIK:
        return TUFE_AYLIK[k] / 100, False
    return TUFE_AYLIK[SON_AY] / 100, True        # açıklanmamış ay: son ayın oranı varsayılır


def enflasyon(d0, d1):
    """d0'dan d1'e kadar birikimli TÜFE artışı (oran) ve tahmin içerip içermediği.
    Ay içinde fiyatların günden güne eşit hızla arttığı varsayılır."""
    a, b = _d(d0), _d(d1)
    if b <= a:
        return 0.0, False
    if f"{a.year:04d}-{a.month:02d}" < ILK_AY:
        return None, False
    carp, tahmini = 1.0, False
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        gun = calendar.monthrange(y, m)[1]
        bas = a.day - 1 if (y, m) == (a.year, a.month) else 0
        son = b.day - 1 if (y, m) == (b.year, b.month) else gun
        pay = max(0, son - bas) / gun
        r, t = _ay_orani(y, m)
        if pay > 0:
            carp *= (1 + r) ** pay
            tahmini = tahmini or t
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return carp - 1, tahmini


def reel(nominal, d0, d1):
    """nominal: oran (0,30 = %30). Dönüş: {'nominal','enf','reel','tahmini'} yüzde olarak ya da None."""
    if nominal is None:
        return None
    e, t = enflasyon(d0, d1)
    if e is None:
        return None
    return {"nominal": nominal * 100, "enf": e * 100, "reel": ((1 + nominal) / (1 + e) - 1) * 100, "tahmini": t,
            "d0": str(_d(d0)), "d1": str(_d(d1))}


def fon_reel(prices):
    """prices: [(tarih, fiyat)] artan sırada. 1 ay, 3 ay, 6 ay ve 1 yıl için reel getiri tablosu."""
    if len(prices) < 2:
        return []
    son_d, son_p = prices[-1]
    son = _d(son_d)
    out = []
    for ad, gun in (("1 ay", 30), ("3 ay", 91), ("6 ay", 182), ("1 yıl", 365)):
        hedef = date.fromordinal(son.toordinal() - gun)
        p0 = next(((d, p) for d, p in prices if _d(d) >= hedef), None)
        if not p0 or _d(p0[0]) > date.fromordinal(hedef.toordinal() + 7) or p0[1] <= 0:
            continue
        r = reel(son_p / p0[1] - 1, p0[0], son_d)
        if r:
            r["ad"] = ad
            out.append(r)
    return out
