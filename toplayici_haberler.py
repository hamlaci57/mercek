"""Gündem için haber toplayıcı: ekonomi sitelerinin herkese açık RSS akışlarını okur.

RSS, sitelerin başlık + kısa özet + link olarak başka uygulamaların okuması için yayınladığı listedir.
Haberin tamamı kopyalanmaz: yalnızca başlık, kısa özet ve kaynağın linki saklanır.
Sadece fonlarla ilgili haberler (takip ettiğin fonun kodu/şirketi ya da fon, TEFAS, SPK, faiz gibi
konular) gündeme eklenir. Ticari kullanımda haber sitelerinden lisans gerekir.
"""
import hashlib
import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

import db

FEEDS = [
    ("Anadolu Ajansı", "https://www.aa.com.tr/tr/rss/default?cat=ekonomi"),
    ("Bloomberg HT", "https://www.bloomberght.com/rss"),
    ("Habertürk", "https://www.haberturk.com/rss/ekonomi.xml"),
    ("Dünya", "https://www.dunya.com/rss"),
    ("NTV", "https://www.ntv.com.tr/ekonomi.rss"),
    ("TRT Haber", "https://www.trthaber.com/ekonomi_articles.rss"),
]
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/131.0 Safari/537.36 MERCEK-RSS",
           "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.8, */*;q=0.5",
           "Accept-Language": "tr-TR,tr;q=0.9"}

TR_LOWER = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")

# Genel fon/piyasa gündemi için anahtar ifadeler (küçük harf, Türkçe)
KEYWORDS = [
    r"yatırım fon", r"\bfon(u|un|lar|ları|lara|larda|lardan|da|dan|unda|una)?\b", r"\btefas\b", r"\bspk\b",
    r"sermaye piyasası kurulu", r"portföy yönetim", r"tasfiye", r"para piyasası", r"politika faiz",
    r"faiz karar", r"merkez bankası", r"\btcmb\b", r"borsa istanbul", r"\bbist\b", r"\bkap\b", r"katılım payı",
    r"bireysel emeklilik", r"\bbes\b", r"\baltın\b", r"enflasyon", r"eurobond", r"tahvil", r"hazine",
]
SKIP = [r"futbol", r"maç", r"transfer", r"dizi", r"magazin"]


def _low(s):
    return (s or "").translate(TR_LOWER).lower()


def _clean(text, limit=320):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(html.unescape(text))
    text = re.sub(r"\s+", " ", text).strip()
    return (text[:limit].rsplit(" ", 1)[0] + "…") if len(text) > limit else text


def _date(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo:
        d = d.astimezone().replace(tzinfo=None)
    return d


def _text(el, *names):
    for n in names:
        x = el.find(n)
        if x is not None:
            if x.text and x.text.strip():
                return x.text
            if x.get("href"):
                return x.get("href")
    return ""


def parse_feed(xml_bytes):
    """RSS 2.0 ve Atom akışlarını okur → [{title, summary, link, date}]"""
    root = ET.fromstring(xml_bytes)
    out = []
    atom = "{http://www.w3.org/2005/Atom}"
    for it in root.iter("item"):
        out.append({"title": _clean(_text(it, "title"), 200), "summary": _clean(_text(it, "description")),
                    "link": _text(it, "link").strip(), "date": _date(_text(it, "pubDate"))})
    for it in root.iter(atom + "entry"):
        link = ""
        for l in it.findall(atom + "link"):
            if l.get("rel", "alternate") == "alternate" and l.get("href"):
                link = l.get("href")
        out.append({"title": _clean(_text(it, atom + "title"), 200), "summary": _clean(_text(it, atom + "summary")),
                    "link": link or _text(it, atom + "id"), "date": _date(_text(it, atom + "published", atom + "updated"))})
    return out


def _fund_matchers():
    """Takip edilen (örnek olmayan) fonların kodu ve portföy şirketi adı."""
    out = []
    for f in db.q("SELECT code, title FROM funds WHERE watched=1 AND is_demo=0"):
        words = _low(f["title"]).split()
        company = None
        if "portföy" in words and words.index("portföy") > 0:
            company = " ".join(words[:words.index("portföy") + 1])   # ör. "tera portföy"
        out.append((f["code"], company))
    return out


def relevance(title, summary, matchers):
    raw = f"{title} {summary}"
    text = _low(raw)
    if any(re.search(p, text) for p in SKIP):
        return None
    for code, company in matchers:
        if re.search(rf"(?<![A-Za-z0-9]){re.escape(code)}(?![A-Za-z0-9])", raw):
            return code, "dogrudan"
    for code, company in matchers:
        if company and company in text:
            return code, "portfoy"
    if any(re.search(p, text) for p in KEYWORDS):
        return None, "dolayli"
    return None


def fetch_all(max_age_days=14):
    import requests
    matchers = _fund_matchers()
    since = datetime.now() - timedelta(days=max_age_days)
    added, seen, errors = 0, 0, []
    for name, url in FEEDS:
        try:
            r = requests.get(url, timeout=12, headers=HEADERS)
            r.raise_for_status()
            items = parse_feed(r.content)
        except Exception as e:  # noqa
            errors.append(f"{name}: {type(e).__name__}")
            continue
        for it in items:
            seen += 1
            if not it["title"] or not it["link"] or (it["date"] and it["date"] < since):
                continue
            rel = relevance(it["title"], it["summary"], matchers)
            if not rel:
                continue
            code, level = rel
            ext = "rss:" + hashlib.sha1(it["link"].encode()).hexdigest()[:20]
            if db.q("SELECT 1 FROM items WHERE external_id=?", (ext,), one=True):
                continue
            db.run("""INSERT INTO items(fund_code,source_type,source_name,title,content,url,published_at,link_level,
                      external_id,is_demo) VALUES(?,?,?,?,?,?,?,?,?,0)""",
                   (code, "haber", name, it["title"], it["summary"] or it["title"], it["link"],
                    (it["date"] or datetime.now()).strftime("%Y-%m-%d %H:%M"), level, ext))
            added += 1
    db.set_setting("haber_son_guncelleme", datetime.now().strftime("%Y-%m-%d %H:%M"))
    db.log("HABER", f"RSS: {seen} haber tarandı, {added} ilgili haber eklendi" + (f" · ulaşılamayan: {', '.join(errors)}" if errors else ""))
    return added, seen, errors
