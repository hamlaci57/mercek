"""MERCEK AI - prototip sürümü.

Bu prototipte dil modeli KULLANILMAZ. Kural tabanlı bir 'kaynak getirme' motoru,
sistemdeki tarihli ve etiketli kayıtları arar, kaynak türüne göre gruplar ve
bulamadığını açıkça söyler. Üretim sürümünde bu adımın üstüne RAG ile çalışan
bir dil modeli eklenir (rapor 4.1 ve 4.3). İlkeler aynıdır:
kaynak yoksa yanıt yok, tahmin ve al/sat önerisi yok.
"""
import re

import bilgi
import sozluk
import db
import fon_profili

# Fon koduyla karışabilecek 3 harfli yaygın kelimeler (küçük harfle yazıldığında fon sayılmaz)
COMMON_WORDS = set("""bir iki üç ile son var yok ama ben sen biz siz kim hep her çok iyi kez yıl gün hafta ilk
nas ney neden fon tem eki ara alt üst yan dün bugün yarın sor ver kar zar net tam yarı top para pay yer ses not
için mal ana and the for one tek ilk ise ola tüm hem dek dur gel git bak tut kal kur kat bul gör tur oku""".split())

TR_MAP = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")

STOP = set("""ve veya ile de da mi mı mu mü bu şu o bir için çok daha en gibi ama ki ne neden nasıl
diyorlar diyor dedi deniyor kesin hemen yarın bugün ben sen biz siz onlar acaba olur olacak var yok
mıdır midir mudur""".split())

PREDICTION_WORDS = ["düşecek", "yükselecek", "artacak", "çıkacak", "alayım", "satayım", "almalı",
                    "satmalı", "alınır", "satılır", "kazandırır", "kaybettirir", "tahmin", "ne olur",
                    "batacak", "uçacak", "patlayacak", "alsam", "satsam", "yükselir mi", "düşer mi", "alınır mı"]

GLOSSARY = {
    "tefas": "TEFAS (Türkiye Elektronik Fon Alım Satım Platformu), Takasbank tarafından işletilen ve farklı kurumların "
             "fonlarının tek yerden alınıp satılabildiği platformdur. Fon fiyatları burada yayımlanır.",
    "kap": "KAP (Kamuyu Aydınlatma Platformu), şirketlerin ve fonların yasal bildirimlerini yayımladığı resmî platformdur.",
    "para piyasası": "Para piyasası fonları, kısa vadeli ve düşük riskli araçlara (ters repo, kısa vadeli borçlanma araçları) "
                     "yatırım yapan fonlardır. Getirileri kısa vadeli faizlerle yakından ilişkilidir.",
    "yönetim ücreti": "Yönetim ücreti, fon portföy yönetim şirketinin fon varlıklarından yıllık oran olarak aldığı ücrettir; "
                      "fiyat bu ücret düşüldükten sonra açıklanır.",
    "portföy dağılım": "Portföy dağılım raporu, fonun varlıklarının hangi araçlarda ne oranda tutulduğunu gösterir. "
                       "Periyodik yayımlandığı için fonun bugünkü portföyünü birebir yansıtmayabilir.",
    "izahname": "İzahname, fonun yatırım stratejisini, risklerini, ücretlerini ve işlem kurallarını anlatan resmî belgedir.",
    "getiri": "Getiri, belirli bir dönemde fon fiyatındaki yüzde değişimdir. Geçmiş getiri gelecekteki getirinin göstergesi değildir.",
    "stopaj": "Stopaj, fon kazancından kaynakta kesilen vergidir; oran fon türüne ve elde tutma süresine göre değişebilir. "
              "Güncel oranı resmî kaynaktan kontrol etmek gerekir.",
    "tasfiye": "Tasfiye, bir fonun kapatılması sürecidir: alım-satım durdurulur, fonun varlıkları satılıp nakde çevrilir, "
               "borçları ödenir ve kalan para yatırımcılara pay oranında dağıtılır. Bu süreçte hesapta görünen son fon "
               "değeri, kesin ödenecek tutar anlamına gelmez.",
    "ara ödeme": "Ara ödeme, tasfiyedeki bir fonda süreç bitmeden yatırımcılara yapılan kısmi ödemedir. 2026 tasfiyelerinde "
                 "ara ödeme, net yatırım tutarı ile 1 milyon TL'den düşük olanla sınırlıdır (SPK, 27.10.2026).",
    "net yatırım": "Net yatırım tutarı, bir fona yatırdığın toplam paradan çektiğin parayı düşünce kalan tutardır.",
    "risk değeri": "Risk değeri, fonun fiyat oynaklığına göre 1 (düşük) ile 7 (yüksek) arasında verilen göstergedir.",
}

LABELS = {"resmi": "Resmî açıklama", "haber": "Haber", "kullanici": "Kullanıcı görüşü (doğrulanmamış)",
          "ai": "Yapay zekâ özeti"}


def norm(s):
    return (s or "").translate(TR_MAP).lower()


def tokens(s):
    words = re.findall(r"[a-zçğıöşü0-9%]+", norm(s))
    return [w for w in words if len(w) > 1 and w not in STOP]


def _stem(w):
    return w[:5] if len(w) > 5 else w


def valor_of(code, title=""):
    """(alım valörü, satım valörü, kayıtlı mı). Takipteki fonda kayıtlı değer; yoksa fon adından tahmin."""
    r = db.q("SELECT buy_valor, sell_valor FROM funds WHERE code=?", (code,), one=True)
    if r and r["buy_valor"] is not None:
        return int(r["buy_valor"]), int(r["sell_valor"]), True
    return ((0, 1) if "para piyasas" in norm(title) else (1, 2)) + (False,)


def answer(question, guest=False):
    qn = norm(question)
    result = {"question": question, "glossary": [], "warnings": [], "groups": {}, "verdict": None,
              "funds": []}

    for term, expl in GLOSSARY.items():
        if term in qn:
            result["glossary"].append({"term": term, "text": expl})

    tur_kartlari, tur_yerleri = sozluk.fon_turu_kartlari(question)
    try:
        genel = bilgi.build(question, include_bank=not guest)
    except TypeError:          # eski bilgi.py ile de çalışsın
        genel = bilgi.build(question)
    result["topics"] = (tur_kartlari + genel)[:3]
    if any(t["id"] == "risk_degeri" for t in result["topics"]):
        result["glossary"] = [g for g in result["glossary"] if g["term"] != "risk değeri"]
    have = {g["term"].lower() for g in result["glossary"]}
    for g in sozluk.terimler(question, tur_yerleri):
        if g["term"].lower() not in have:
            result["glossary"].append(g)
    if tur_kartlari:   # fon türü kartı varsa aynı konudaki kısa terim tekrarını gösterme
        titles = " ".join(sozluk.norm(t["title"]) for t in tur_kartlari)
        result["glossary"] = [g for g in result["glossary"] if sozluk.norm(g["term"]) not in titles]
    general_q = bool(result["topics"] or result["glossary"])

    if any(w in qn for w in PREDICTION_WORDS) and not result["topics"]:
        result["warnings"].append(
            "MERCEK fiyat tahmini yapmaz ve al/sat önerisi vermez. Aşağıda yalnızca bu iddiayla ilgili "
            "sistemdeki kaynakları, türlerine göre ayrılmış olarak görüyorsun.")

    # Fon kodu: takip listesi + TEFAS listesi + banka kayıtları
    codes = {r["code"]: r["title"] for r in db.q("SELECT code, title FROM tefas_funds")}
    kinds = {r["code"]: r["kind"] for r in db.q("SELECT code, kind FROM tefas_funds")}
    codes.update({r["code"]: r["title"] for r in db.q("SELECT code, title FROM funds")})
    for r in db.q("SELECT DISTINCT fund_code FROM bank_tx"):
        codes.setdefault(r["fund_code"], r["fund_code"])
    mentioned = []
    for tok in re.findall(r"(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9])([A-Za-z][A-Za-z0-9]{2})(?![A-Za-zÇĞİÖŞÜçğıöşü0-9])", question):
        c = tok.upper()
        if c in codes and c not in mentioned and (tok.isupper() or norm(tok) not in COMMON_WORDS):
            mentioned.append(c)
    result["funds"] = mentioned
    status_q = any(w in qn for w in ["son durum", "haber", "ne oldu", "neler", "güncel", "gelişme", "durum", "ne olacak",
                                     "tasfiye", "ödeme", "kapandı", "kapalı"])

    generic = {"fon", "fonu", "fonla", "fonun", "fonda", "yatır", "hangi", "nedir", "neler", "olan"}
    qtok = [_stem(t) for t in tokens(question) if t not in [norm(m) for m in mentioned] and _stem(t) not in generic]
    if mentioned:
        rows = db.q(f"SELECT * FROM items WHERE fund_code IN ({','.join('?' * len(mentioned))}) OR fund_code IS NULL "
                    "ORDER BY published_at DESC", mentioned)
    else:
        rows = db.q("SELECT * FROM items ORDER BY published_at DESC")
    fund_items_text = " ".join(norm((r["title"] or "") + " " + (r["content"] or "")) for r in rows
                               if r["fund_code"] in mentioned)
    in_liquidation = "tasfiye" in fund_items_text

    scored = []
    for r in rows:
        text = norm((r["title"] or "") + " " + (r["content"] or ""))
        text_t = set(_stem(t) for t in tokens(text))
        overlap = len(set(qtok) & text_t)
        if mentioned and r["fund_code"] in mentioned:
            score = overlap + 3
        elif mentioned:            # genel piyasa haberi: soruyla ya da fonun tasfiye durumuyla ilgiliyse
            score = overlap + (2 if in_liquidation and "tasfiye" in text else 0)
        else:
            score = overlap
        if general_q and not mentioned:
            score = overlap if overlap >= 2 else 0   # genel bilgi sorusu: yalnızca gerçekten ilgili haberler
        if score > 0:
            scored.append((score, overlap, r))
    scored.sort(key=lambda x: x[2]["published_at"] or "", reverse=True)
    if not status_q:
        scored.sort(key=lambda x: -x[0])

    for st in ["resmi", "haber", "kullanici", "ai"]:
        result["groups"][st] = [dict(r) for s, o, r in scored if r["source_type"] == st][:(10 if status_q else 6)]

    # Fon kartı: fiyat ve (varsa) bankadaki payın
    result["fund_cards"] = []
    for c in mentioned:
        lp = db.latest_price(c)
        bank = db.q("SELECT SUM(CASE WHEN side='SAT' THEN -units ELSE units END) u FROM bank_tx WHERE fund_code=?",
                    (c,), one=True)
        last_item = next((dict(r) for s, o, r in scored if r["fund_code"] == c), None)
        result["fund_cards"].append({
            "code": c, "title": codes.get(c, c), "price": lp["price"] if lp else None,
            "price_date": lp["date"] if lp else None, "change": db.change_pct(c, 1) if lp else None,
            "bank_units": bank["u"] if bank and bank["u"] and not guest else None, "liquidation": in_liquidation,
            "last": last_item, "watched": db.q("SELECT 1 FROM funds WHERE code=? AND watched=1", (c,), one=True) is not None,
            "profile": fon_profili.profile(c, codes.get(c, ""), kinds.get(c, "YAT")),
            "perf": fon_profili.performance(c),
        })
        result["fund_cards"][-1]["risk"] = fon_profili.risk_info(c, perf=result["fund_cards"][-1]["perf"])
        bv, sv, kayitli = valor_of(c, codes.get(c, ""))
        result["fund_cards"][-1].update({"bv": bv, "sv": sv, "valor_kayitli": kayitli})
        if any(k in qn for k in ("valör", "valor", "t+")):
            result["glossary"].append({"term": f"{c} valörü", "text":
                f"{c} için alım valörü T+{bv}, satım valörü T+{sv}"
                + (" (sistemde kayıtlı değer). " if kayitli else " (fon türünden tahmin; kesin değer fonun izahnamesinde yazar). ")
                + f"Yani bugün verilen alım emri {'aynı gün' if bv == 0 else str(bv) + ' iş günü sonra'} açıklanan fiyattan "
                f"gerçekleşir; satışta para {'aynı gün' if sv == 0 else str(sv) + ' iş günü sonra'} hesaba geçer."})
    groups = result["groups"]
    off_match = [r for s, o, r in scored if r["source_type"] == "resmi" and o > 0]
    claim_hits = [r for s, o, r in scored if r["source_type"] != "resmi" and o > 0]
    has_claim = any(w in qn for w in PREDICTION_WORDS) or any(w in qn for w in ["diyor", "duydum", "söylen", "iddia"])
    fund_txt = ", ".join(mentioned)
    fund_hits = [r for s, o, r in scored if r["fund_code"] in mentioned]
    def tr_title(x):
        keep = {"tl": "TL", "(tl)": "(TL)", "bist": "BIST", "abd": "ABD", "ab": "AB", "(usd)": "(USD)", "(eur)": "(EUR)"}
        out = []
        for w in norm(x).split():
            if w in keep:
                out.append(keep[w])
                continue
            i = 1 if w[:1] == "(" else 0
            ch = w[i:i + 1]
            ch = {"i": "İ", "ı": "I"}.get(ch, ch.upper())
            out.append(w[:i] + ch + w[i + 1:])
        return " ".join(out)

    prof_parts = []
    for fc in result["fund_cards"]:
        p, pf = fc["profile"], fc["perf"]
        t = f"{fc['code']} ({tr_title(fc['title'] or '')}) bir {p['ad'].lower()}. {p['ne']} Risk: {p['risk'].lower()}."
        if pf:
            bits = [f"son 1 ayda %{pf['m1']:+.2f}" if pf["m1"] is not None else None,
                    f"son 3 ayda %{pf['m3']:+.2f}" if pf["m3"] is not None else None]
            bits = [x for x in bits if x]
            if bits:
                t += " Gerçek fiyatlara göre " + ", ".join(bits).replace(".", ",") + " değişti"
                t += f"; dalgalanması {pf['vol_txt']}." if pf["vol"] is not None else "."
        if fc["liquidation"]:
            t += " Dikkat: kayıtlara göre bu fon tasfiye sürecinde."
        prof_parts.append(t)
    prof_txt = " ".join(prof_parts)
    if general_q and not mentioned:
        result["verdict"] = None
        return result
    if mentioned and not has_claim and not status_q:
        result["verdict"] = prof_txt + (" Aşağıda kimler için mantıklı olabileceğini, risklerini ve haberleri "
                                        "bulabilirsin. Bu genel bilgidir, kişisel yatırım tavsiyesi değildir.")
    elif mentioned and status_q and not has_claim:
        if fund_hits:
            last = fund_hits[0]
            v = (f"{fund_txt} için sistemde {len(fund_hits)} kayıt var. En güncel gelişme "
                 f"({last['published_at'][:10]}): \u201c{last['title'] or last['content'][:80]}\u201d.")
            if in_liquidation:
                v += (" Kayıtlara göre fon tasfiye sürecinde: alım-satım yapılamıyor, ödemeler tasfiyeyi yürüten kuruluş "
                      "üzerinden ara ödemelerle yapılıyor. Kendi tutarını bankana ya da SPK'nın duyurularına sor.")
            v += " Kaynakları aşağıda yeniden eskiye sıraladım."
        else:
            v = (f"{fund_txt} için sistemde kayıtlı haber ya da resmî açıklama yok; fonla ilgili önemli bir gelişme "
                 "olursa KAP'ta yayımlanır. Bulduğun duyuruyu Veri yönetimi'nden gündeme ekleyebilirsin.")
        result["verdict"] = prof_txt + " " + v
    elif not scored and result["glossary"]:
        result["verdict"] = None
    elif not scored:
        result["verdict"] = ("Sistemde bu soruyla eşleşen kaynak bulunamadı. MERCEK kaynak olmadan yanıt üretmez. "
                             "Fon kodunu yazmayı ya da farklı kelimelerle sormayı deneyebilirsin. Genel konularda da yardımcı "
                             "olabilirim: fon türleri (ör. \"para piyasası fonu nedir\"), yatırım terimleri (ör. \"ters repo nedir\", "
                             "\"tahvil nedir\", \"politika faizi nedir\"), risk değeri, fon nasıl alınır, kâr/zarar hesabı, "
                             "çeşitlendirme, enflasyon, ücret ve vergi, mevduat ile farkı.")
    elif has_claim and not off_match:
        v = "Bu iddianın resmî kaynaklarda (KAP, fon şirketi) karşılığı bulunamadı."
        if claim_hits:
            types = sorted({LABELS[r["source_type"]].split(" (")[0].lower() for r in claim_hits})
            v += f" Benzer ifadeler yalnızca şu kaynak türlerinde geçiyor: {', '.join(types)}."
        if groups["resmi"]:
            last = groups["resmi"][0]
            v += (f" {fund_txt + ' hakkındaki en' if fund_txt else 'En'} güncel resmî açıklama "
                  f"({last['published_at'][:10]}, \u201c{last['title'] or 'başlıksız'}\u201d) bu iddiayla ilgili bir ifade içermiyor.")
        result["verdict"] = v
    elif has_claim:
        result["verdict"] = (f"Bu konuyla ilişkili {len(off_match)} resmî açıklama var. Resmî açıklamalar gelecekteki fiyat "
                             "hakkında bilgi vermez; metni kendin okuyup kullanıcı görüşleriyle karşılaştır.")
    else:
        result["verdict"] = (f"Bu soruyla ilgili {len(groups['resmi'])} resmî açıklama, {len(groups['haber'])} haber ve "
                             f"{len(groups['kullanici'])} kullanıcı görüşü bulundu. Kaynak türlerini ayrı ayrı değerlendir.")
    return result


def _trnum(v, d):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fund_summary(code):
    """Fon sayfası için deterministik (dil modeli olmayan) özet. Hesaplar koddan gelir."""
    lp = db.latest_price(code)
    ch1 = db.change_pct(code, 1)
    ch5 = db.change_pct(code, 5)
    cnt = {st: db.q("SELECT COUNT(*) c FROM items WHERE fund_code=? AND source_type=? "
                    "AND published_at >= date('now','-7 day')", (code, st), one=True)["c"]
           for st in ["resmi", "haber", "kullanici"]}
    parts = []
    if lp:
        parts.append(f"Son açıklanan fiyat {_trnum(lp['price'], 6)} TL ({lp['date']}).")
    if ch1 is not None:
        ch5s = _trnum(ch5, 2) if ch5 is not None else "-"
        parts.append(f"Bir önceki güne göre %{'+' if ch1 >= 0 else ''}{_trnum(ch1, 2)}, son 5 işlem gününde "
                     f"%{'+' if (ch5 or 0) >= 0 else ''}{ch5s} değişim.")
    parts.append(f"Son 7 günde {cnt['resmi']} resmî açıklama, {cnt['haber']} haber ve "
                 f"{cnt['kullanici']} doğrulanmamış kullanıcı görüşü kaydedildi.")
    if cnt["kullanici"] > cnt["resmi"] + cnt["haber"]:
        parts.append("Bu fonla ilgili konuşmaların çoğu doğrulanmamış kullanıcı görüşü; resmî kaynakları ayrıca kontrol et.")
    return " ".join(parts)
