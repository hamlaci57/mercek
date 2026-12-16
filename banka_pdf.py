"""Banka PDF'inden fon işlemlerini / fon portföyünü okuyan modül.

Nasıl çalışır?
- PDF yalnızca bellekte okunur, diske kaydedilmez. Kaydedilen tek şey, kullanıcının
  önizleme ekranında onayladığı fon satırlarıdır (kod, adet, fiyat, tutar, tarih).
- Her bankanın PDF düzeni farklı olduğu için "akıllı tahmin" yapılır: satırlarda TEFAS
  fon kodu (3 karakter) ya da fon adı aranır, yanındaki sayılardan pay adedi, fiyat ve
  tutar çıkarılır (adet × fiyat ≈ tutar kontrolüyle). Sonuç mutlaka önizlemede kontrol edilir.
- Taranmış (resim) PDF'lerde metin olmadığı için okuma yapılamaz.
"""
import io
import re
from datetime import datetime

import db

TR_LOWER = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")
ASCII = str.maketrans("ıişğüöçâî", "iisguocai")

# Fon kodu gibi görünen ama fon olmayan kısaltmalar
NOT_FUNDS = {
    "TRY", "USD", "EUR", "GBP", "CHF", "XAU", "ADT", "TOP", "NET", "KDV", "BSMV", "IBAN", "TCK", "VKN",
    "SAT", "ALS", "ALI", "TEF", "FON", "HES", "PAY", "TUT", "MUS", "NOT", "TAR", "SUB", "SON", "BUY",
    "SEL", "THE", "AND", "TCMB", "BIST", "KAP", "SPK", "TEFAS", "MKK", "YAT", "EMK", "BYF", "TL",
    "YTL", "ATM", "EFT", "POS", "SMS", "PDF", "DOC", "ADET", "PAGE", "SAY", "NO", "TCKN",
}

BUY_WORDS = ["alış", "alis", "alım", "alim", "satın", "satin", "giriş", "giris", "talimat al", "abonelik"]
SELL_WORDS = ["satış", "satis", "satım", "satim", "iade", "geri al", "çıkış", "cikis", "itfa"]

NUM_RE = re.compile(r"(?<![\d,.])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+|\d+\.\d+|\d+)(?![\d,.])")
DATE_RE = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b|\b(\d{4})-(\d{2})-(\d{2})\b")
CODE_RE = re.compile(r"(?<![A-ZÇĞİÖŞÜ0-9])([A-Z][A-Z0-9]{2})(?![A-ZÇĞİÖŞÜa-zçğıöşü0-9])")


def fold(s):
    return (s or "").translate(TR_LOWER).lower().translate(ASCII)


def to_float(tok):
    """Türkçe (1.234,56) ve İngilizce (1234.56) sayı biçimlerini çevirir."""
    t = tok.strip()
    if "," in t:
        return float(t.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", t):  # 1.234.567 → binlik ayraç
        return float(t.replace(".", ""))
    return float(t)


def sigdec(tok):
    """Ondalık kısmın sondaki sıfırlar atılmış uzunluğu: fiyatlar (0,583264) yüksek, adetler (3.000,000000) düşük."""
    d = decimals(tok)
    if not d:
        return 0
    frac = tok.split(",")[1] if "," in tok else tok.split(".")[1]
    return len(frac.rstrip("0"))


def decimals(tok):
    if "," in tok:
        return len(tok.split(",")[1])
    if "." in tok and not re.fullmatch(r"\d{1,3}(?:\.\d{3})+", tok):
        return len(tok.split(".")[1])
    return 0


class PdfError(Exception):
    pass


_OCR = None


def _ocr_engine():
    global _OCR
    if _OCR is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError:
            raise PdfError("Resimden yazı okuma paketi kurulu değil. PowerShell'de şunu çalıştır: "
                           ".venv\\Scripts\\python -m pip install rapidocr-onnxruntime")
        _OCR = RapidOCR()
    return _OCR


def ocr_lines(image_bytes):
    """Ekran görüntüsündeki yazıları okur, aynı hizadaki parçaları satır hâline getirir."""
    import numpy as np
    from PIL import Image
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception:  # noqa
        raise PdfError("Resim açılamadı. PNG ya da JPG biçiminde bir ekran görüntüsü yükle.")
    if img.width < 900:                      # küçük görüntüleri büyütmek okumayı iyileştirir
        k = 900 / img.width
        img = img.resize((int(img.width * k), int(img.height * k)))
    result, _ = _ocr_engine()(np.array(img))
    parts = []
    for box, text, score in result or []:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        parts.append({"y": sum(ys) / 4, "h": max(ys) - min(ys), "x": min(xs), "t": text.strip()})
    if not parts:
        return []
    parts.sort(key=lambda p: p["y"])
    hs = sorted(p["h"] for p in parts)
    tol = max(6, hs[len(hs) // 2] * 0.55)
    rows, cur = [], [parts[0]]
    for p in parts[1:]:
        if abs(p["y"] - cur[-1]["y"]) <= tol:
            cur.append(p)
        else:
            rows.append(cur)
            cur = [p]
    rows.append(cur)
    return ["   ".join(p["t"] for p in sorted(r, key=lambda p: p["x"]) if p["t"]) for r in rows]


def is_image(data):
    return data[:8].startswith(b"\x89PNG") or data[:3] == b"\xff\xd8\xff" or data[:4] in (b"RIFF", b"GIF8") \
        or data[4:12] in (b"ftypheic", b"ftypmif1")


def extract_lines(data, password=""):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise PdfError("PDF okuma paketi (pypdf) kurulu değil. Komut: .venv\\Scripts\\python -m pip install pypdf")
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as e:  # noqa
        raise PdfError(f"Dosya PDF olarak açılamadı ({type(e).__name__}).")
    if reader.is_encrypted:
        try:
            ok = reader.decrypt(password or "")
        except Exception as e:  # noqa
            raise PdfError(f"PDF şifreli ve açılamadı ({e}). Gerekirse 'cryptography' paketini kur.")
        if not ok:
            raise PdfError("PDF şifreli. Bankanın verdiği PDF şifresini (çoğu zaman TC kimlik no'nun bir kısmı "
                           "ya da doğum tarihi) şifre kutusuna yazıp tekrar dene.")
    lines = []
    for page in reader.pages:
        try:
            txt = page.extract_text(extraction_mode="layout") or ""
        except Exception:  # noqa
            txt = page.extract_text() or ""
        for ln in txt.splitlines():
            ln = re.sub(r"[ \t]+", " ", ln).strip()
            if ln:
                lines.append(ln)
    if not lines:
        # Ekran görüntüsünden yapılmış PDF: sayfadaki resimleri yazıya çevir
        for page in reader.pages:
            try:
                images = list(page.images)
            except Exception:  # noqa
                images = []
            for im in images:
                lines += ocr_lines(im.data)
    if not lines:
        raise PdfError("PDF'te okunabilir yazı bulunamadı. Ekran görüntüsünü doğrudan (PNG/JPG olarak) "
                       "yüklemeyi dene.")
    return lines


def _known_funds():
    known = {}
    for r in db.q("SELECT code, title FROM tefas_funds"):
        known[r["code"]] = r["title"] or ""
    for r in db.q("SELECT code, title FROM funds WHERE is_demo=0"):
        known.setdefault(r["code"], r["title"] or "")
    return known


def _title_keys(known):
    """Fon adını kodsuz yazan bankalar için: adın ilk 4 anlamlı kelimesi → kod."""
    keys = []
    for code, title in known.items():
        words = [w for w in fold(title).split() if len(w) > 1]
        if len(words) >= 4:
            keys.append((" ".join(words[:4]), code))
    return keys


def _parse_date(line):
    m = DATE_RE.search(line)
    if not m:
        return None, line
    try:
        if m.group(1):
            d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        else:
            d = datetime(int(m.group(4)), int(m.group(5)), int(m.group(6)))
    except ValueError:
        return None, line
    rest = line[:m.start()] + " " + line[m.end():]
    return d.strftime("%Y-%m-%d"), rest


def _side(line):
    f = fold(line)
    if any(w in f for w in [fold(x) for x in SELL_WORDS]):
        return "SAT"
    if any(w in f for w in [fold(x) for x in BUY_WORDS]):
        return "AL"
    return "ELDE"   # portföy/özet satırı: o an elde tutulan miktar


TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
PCT_RE = re.compile(r"%\s?-?\d+(?:[.,]\d+)?|-?\d+(?:[.,]\d+)?\s?%")


TOK_RE = re.compile(r"([+−–-]?)\s?(?<![\d,.])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+|\d+\.\d+|\d+)(?![\d,.])\s?(TL|TRY|₺)?",
                    re.IGNORECASE)


def _tokens(text):
    """Sayıları türüyle döndürür: money = yanında TL yazan 2 ondalıklı tutar, signed = +/- işaretli (kâr/zarar)."""
    text = PCT_RE.sub(" ", TIME_RE.sub(" ", text))
    out = []
    for m in TOK_RE.finditer(text):
        sign, tok, cur = m.group(1), m.group(2), m.group(3)
        try:
            v = to_float(tok)
        except ValueError:
            continue
        dec = decimals(tok)
        out.append({"tok": tok, "v": -v if sign in ("-", "−", "–") else v, "abs": v, "dec": dec,
                    "money": bool(cur) and dec <= 2, "signed": bool(sign), "price": dec >= 4})
    return out


def _money_layout(toks, labeled=None):
    """Pay adedi yazmayan ekranlar: fiyat + maliyet (TL) + kâr/zarar (±TL) → pay adedi = (maliyet + K/Z) / fiyat."""
    labeled = labeled or {}
    prices = [t for t in toks if t["price"] and not t["signed"]]
    unit_like = [t for t in toks if not t["money"] and not t["signed"] and not t["price"] and t["dec"] > 0]
    if not prices or unit_like or labeled.get("units"):
        return None
    price = labeled.get("price") or prices[0]["abs"]
    monies = [t for t in toks if t["money"] and not t["signed"]]
    signed = [t for t in toks if t["signed"] and t["dec"] <= 2 and not t["price"]]
    cost = labeled.get("cost")
    value = labeled.get("amount")
    pl = labeled.get("pl") if labeled.get("pl") is not None else (signed[0]["v"] if signed else None)
    if pl is None and len(monies) >= 2 and monies[1]["abs"] < monies[0]["abs"]:
        pl = monies[1]["abs"]                # Ziraat: fiyat · maliyet · kâr/zarar (kârda iken + işareti yazmaz)
    if cost is None and value is None and monies:
        if pl is not None:
            cost = monies[0]["abs"]          # yanında kâr/zarar varsa ilk tutar maliyettir
        else:
            value = monies[0]["abs"]
    if value is None and cost is not None:
        value = cost + (pl or 0)
    if cost is None and value is not None and pl is not None:
        cost = value - pl
    if not value or not price:
        return None
    return {"units": value / price, "price": price, "value": value, "cost": cost,
            "pl": pl if pl is not None else (value - cost if cost is not None else None)}


def _numbers(text):
    text = PCT_RE.sub(" ", TIME_RE.sub(" ", text))
    out = []
    for m in NUM_RE.finditer(text):
        tok = m.group(1)
        try:
            v = to_float(tok)
        except ValueError:
            continue
        out.append((tok, v))
    return out


def units_tok(units, ta, tb, a):
    return ta if units == a else tb


def _units_price_amount(nums, banned=()):
    """Sayılar arasında adet × fiyat ≈ tutar üçlüsünü arar. banned: adet olamayacak sayılar (TL'li tutarlar)."""
    vals = [(t, v) for t, v in nums if v > 0]
    best = None
    for i, (ta, a) in enumerate(vals):
        for j, (tb, b) in enumerate(vals):
            if i == j:
                continue
            for k, (tc, c) in enumerate(vals):
                if k in (i, j) or c <= 0:
                    continue
                if abs(a * b - c) / c < 0.006:
                    # fiyat genelde daha çok anlamlı ondalığı olandır; eşitse küçük olan fiyattır
                    ka, kb = (sigdec(ta), decimals(ta), -a), (sigdec(tb), decimals(tb), -b)
                    units, price = (a, b) if kb >= ka else (b, a)
                    if units_tok(units, ta, tb, a) in banned:
                        continue
                    score = decimals(tb) + decimals(ta)
                    if not best or score > best[3]:
                        best = (units, price, c, score)
    if best:
        return best[0], best[1], best[2], "yuksek"
    # Üçlü yoksa: 4+ ondalıklı sayı fiyat, kalanların en büyüğü adet kabul edilir
    prices = [(t, v) for t, v in vals if decimals(t) >= 4]
    others = [(t, v) for t, v in vals if decimals(t) < 4 and t not in banned]
    if prices and others:
        price = prices[0][1]
        units = max(v for _, v in others)
        return units, price, units * price, "orta"
    if len(vals) == 1:
        return None, None, vals[0][1], "dusuk"
    return None, None, None, "dusuk"


LABELS = [  # sıra önemli: "alış tutarı" maliyettir, "tutar" değildir
    ("cost", ["maliyet", "alis tutari", "alis degeri", "yatirilan", "alis maliyeti"]),
    ("pl", ["kar/zarar", "kar / zarar", "kar zarar", "kar-zarar", "k/z"]),
    ("skip", ["degisim", "getiri", "kazanc", "fark"]),
    ("units", ["pay adedi", "pay sayisi", "pay miktari", "adet", "miktar", "nominal", "bakiye adedi"]),
    ("price", ["birim fiyat", "pay fiyati", "son fiyat", "guncel fiyat", "fiyat"]),
    ("amount", ["guncel deger", "piyasa degeri", "toplam deger", "guncel tutar", "deger", "tutar", "bakiye", "toplam"]),
]


def _labeled(block_lines):
    found = {}
    for ln in block_lines:
        f = fold(ln)
        for key, words in LABELS:
            hit = next((w for w in words if w in f), None)
            if not hit:
                continue
            if key != "skip" and key not in found:
                pos = f.index(hit) + len(hit)
                toks = _tokens(ln[pos:]) or _tokens(ln)
                if toks:
                    found[key] = toks[0]["v"] if key == "pl" else toks[0]["abs"]
            break
    return found


RANK = {"yuksek": 3, "orta": 2, "dusuk": 1}
BANKCODE_RE = re.compile(r"\b\d{3,4}\s?-\s?([A-Z][A-Z0-9]{2})\b")


def parse_file(data, password=""):
    """PDF ya da resim (PNG/JPG) kabul eder."""
    if is_image(data):
        lines = ocr_lines(data)
        if not lines:
            raise PdfError("Resimde okunabilir yazı bulunamadı. Daha net bir ekran görüntüsü dene.")
        return parse_lines(lines)
    return parse_lines(extract_lines(data, password))


def parse(data, password=""):
    return parse_file(data, password)


def parse_lines(lines):
    known = _known_funds()
    title_keys = _title_keys(known)
    rows = []
    doc_dates = []
    for ln in lines:
        for m in DATE_RE.finditer(ln):
            d, _ = _parse_date(m.group(0))
            if d:
                doc_dates.append(d)
    doc_date = max(doc_dates) if doc_dates else db.today().isoformat()
    def detect(text):
        for m in CODE_RE.finditer(text):
            c = m.group(1)
            if c in NOT_FUNDS:
                continue
            if known:
                if c in known:
                    return c
            elif "fon" in fold(text) or "portfoy" in fold(text):
                return c
        if title_keys:
            fl = fold(text)
            for key, c in title_keys:
                if key in fl:
                    return c
        m = BANKCODE_RE.search(text)     # Ziraat gibi bankalar: "2028-ZPC" (banka no + TEFAS kodu)
        if m and m.group(1) not in NOT_FUNDS:
            return m.group(1)
        return None

    consumed = set()
    for idx, ln in enumerate(lines):
        if idx in consumed:
            continue
        if re.match(r"\s*(genel\s+)?toplam\b", fold(ln)):     # başlık / toplam satırı
            continue
        ln = re.sub(r"\b\d{3,4}\s?-\s?(?=[A-Z][A-Z0-9]{2}\b)", "", ln)   # "2028-ZPC" → "ZPC"
        date, rest = _parse_date(ln)
        code = detect(rest)
        if not code:
            continue
        # fon adındaki sayıları karıştırmamak için koddan sonrasını kullan
        after = rest.split(code, 1)[1] if code in rest else rest
        toks = _tokens(after)
        banned = {t["tok"] for t in toks if t["money"] or t["signed"]}
        units, price, amount, conf = _units_price_amount(_numbers(after), banned)
        cost = None
        pl_out = None
        note = ""
        if conf != "yuksek":
            ml = _money_layout(toks)
            if ml:
                units, price, amount, cost, conf = ml["units"], ml["price"], ml["value"], ml["cost"], "orta"
                pl_out = ml["pl"]
                note = "Pay adedi yazmıyordu: (maliyet + kâr/zarar) ÷ fiyat ile hesaplandı"
        if conf not in ("yuksek", "orta") or units is None:
            # Kart düzeni: değerler alt satırlarda ("Pay Adedi  1.523,45" gibi). Sonraki fona kadar oku.
            block, j = [after], idx + 1
            while j < len(lines) and j <= idx + 10:
                other = detect(lines[j])
                if other and other != code:
                    break
                if other == code:
                    consumed.add(j)
                block.append(lines[j])
                j += 1
            lab = _labeled(block)
            cost = lab.get("cost")
            btoks = _tokens(" ".join(block))
            bbanned = {t["tok"] for t in btoks if t["money"] or t["signed"]}
            ml = None if lab.get("units") else _money_layout(btoks, lab)
            u, p, a_ = lab.get("units"), lab.get("price"), lab.get("amount")
            if ml:
                u, p, a_, cost = ml["units"], ml["price"], ml["value"], ml["cost"]
                pl_out = ml["pl"]
                note = "Pay adedi yazmıyordu: (maliyet + kâr/zarar) ÷ fiyat ile hesaplandı"
            if u and p and not a_:
                a_ = u * p
            if u and p and cost is None and lab.get("pl") is not None:
                cost = u * p - lab["pl"]          # kâr/zarar = güncel değer − maliyet
            if not u and p and a_:
                u = a_ / p
            if u:
                ok = bool(p and a_ and abs(u * p - a_) / a_ < 0.01) and not ml
                units, price, amount, conf = u, p, a_, ("yuksek" if ok else "orta")
            else:
                u2, p2, a2, c2 = _units_price_amount(_numbers(" ".join(block)), bbanned)
                if RANK[c2] > RANK[conf]:
                    units, price, amount, conf = u2, p2, a2, c2
            if not date:
                for bl in block[1:]:
                    d2, _ = _parse_date(bl)
                    if d2:
                        date = d2
                        break
        if units is None and amount is None:
            continue
        side = _side(ln)
        rows.append({
            "code": code,
            "title": known.get(code, ""),
            "date": date or doc_date,
            "side": side,
            "units": round(units, 6) if units else None,
            "price": round(price, 6) if price else None,
            # Özet satırında maliyet yazıyorsa onu sakla (kâr/zarar hesabı için), yoksa güncel değeri
            "amount": round(cost if (side == "ELDE" and cost) else amount, 2) if (amount or cost) else None,
            "confidence": conf,
            "note": note,
            "pl": round(pl_out, 2) if pl_out is not None else None,
            "line": ln[:160],
        })
    return rows, len(lines), bool(known)


NO_BANK = "Banka belirtilmemiş"

BANKS = ["Ziraat Bankası", "VakıfBank", "Halkbank", "İş Bankası", "Garanti BBVA", "Akbank", "Yapı Kredi",
         "QNB", "DenizBank", "TEB", "ING", "Kuveyt Türk", "Vakıf Katılım", "Ziraat Katılım", "Enpara",
         "Aracı kurum", "Diğer"]


def holdings(bank=None):
    """Onaylanmış banka satırlarından güncel elde tutulan fonları (banka + fon bazında) hesaplar."""
    txs = db.q("SELECT * FROM bank_tx ORDER BY date, id")
    by = {}
    for t in txs:
        b = t["bank"] or NO_BANK
        if bank and b != bank:
            continue
        h = by.setdefault((b, t["fund_code"]), {"units": 0.0, "cost": 0.0, "snapshot": None, "first": t["date"],
                                           "last": t["date"], "n": 0})
        h["n"] += 1
        h["last"] = max(h["last"], t["date"])
        u = t["units"] or 0
        if t["side"] == "ELDE":
            h["snapshot"] = (u, t["amount"] or (u * (t["price"] or 0)), t["price"])
        elif t["side"] == "AL":
            h["units"] += u
            h["cost"] += t["amount"] or u * (t["price"] or 0)
        elif t["side"] == "SAT" and h["units"] > 0:
            avg = h["cost"] / h["units"]
            sold = min(u, h["units"])
            h["units"] -= sold
            h["cost"] -= avg * sold
    out = []
    for (b, code), h in by.items():
        units, cost = h["units"], h["cost"]
        if h["snapshot"] and (units <= 1e-9):
            units, cost = h["snapshot"][0], h["snapshot"][1]
        if units <= 1e-9:
            continue
        lp = db.latest_price(code)
        fund = db.q("SELECT title, category, star, color FROM funds WHERE code=?", (code,), one=True)
        value = units * lp["price"] if lp else None
        tasfiye = bool(lp and lp["price"] <= 0)
        if tasfiye:
            # Tasfiyedeki fon: TEFAS fiyatı 0; değer olarak bankaya girilen tutar (son gerçek fiyat) kullanılır
            ref = (h["snapshot"][2] if h["snapshot"] and h["snapshot"][2] else None) or \
                  ((db.last_positive_price(code) or {"price": None})["price"])
            value = units * ref if ref else None
        out.append({"code": code, "bank": b, "title": fund["title"] if fund else code, "tasfiye": tasfiye,
                    "star": bool(fund and fund["star"]), "color": fund["color"] if fund else None,
                    "category": fund["category"] if fund else "Diğer",
                    "units": units, "cost": cost, "price": lp["price"] if lp else None,
                    "price_date": lp["date"] if lp else None, "value": value,
                    "pl": (value - cost) if (value is not None and cost) else None,
                    "pl_pct": ((value / cost - 1) * 100) if (value is not None and cost) else None,
                    "n": h["n"], "last": h["last"], "first": h["first"]})
    return sorted(out, key=lambda r: (r["bank"] == NO_BANK, r["bank"], not r["star"], -(r["value"] or 0)))


def bank_groups(hold):
    groups = {}
    for h in hold:
        g = groups.setdefault(h["bank"], {"bank": h["bank"], "rows": [], "value": 0.0, "cost": 0.0})
        g["rows"].append(h)
        if h["value"] is not None:
            g["value"] += h["value"]
            g["cost"] += h["cost"] or 0
    for g in groups.values():
        g["pl"] = g["value"] - g["cost"]
    return list(groups.values())
