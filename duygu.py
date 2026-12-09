"""Yorumlardan genel eğilimi (olumlu / olumsuz / nötr) çıkaran basit, kural tabanlı Türkçe sınıflandırıcı.

Ağır yapay zekâ kütüphanesi gerektirmez. Kelime listesi + olumsuzluk ('değil', 'yok') kontrolü ile çalışır.
Hata yapabilir: sitede her yorumun etiketi elle düzeltilebilir. Raporda 'kural tabanlı duygu analizi'
olarak anılmalı; üretim sürümünde Türkçe için eğitilmiş bir dil modeli kullanılabilir.
"""
import re

TR_MAP = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")

# Kelime KÖKLERİ (kelimenin başı bu kökle başlıyorsa eşleşir)
POS = {
    "yüksel": 2, "artış": 1, "artıyor": 1, "arttı": 1, "artar": 1, "kazan": 2, "kazandır": 2, "kâr": 1,
    "güzel": 1, "iyi": 1, "harika": 2, "süper": 2, "memnun": 2, "güven": 1, "sağlam": 2, "başarılı": 2,
    "tavsiye": 1, "beğen": 1, "mantıklı": 1, "istikrar": 1, "düzenli": 1, "toparlan": 1, "rekor": 1,
    "uçacak": 2, "uçuyor": 2, "uçtu": 2, "roket": 2, "zengin": 1, "prim": 1, "yeşil": 1, "pozitif": 1,
    "fırsat": 1, "olumlu": 1, "keyifli": 1, "teşekkür": 1, "bayıl": 2, "efsane": 2,
}
NEG = {
    "düş": 2, "zarar": 2, "kayb": 2, "kaybet": 2, "kötü": 2, "berbat": 3, "rezalet": 3, "çök": 3,
    "batacak": 3, "battı": 3, "batıyor": 3, "eridi": 2, "eriyor": 2, "endişe": 2, "kork": 2, "risk": 1,
    "pişman": 2, "şikayet": 2, "şikâyet": 2, "dolandır": 3, "tuzak": 2, "manipül": 2, "kırmızı": 1,
    "eksi": 1, "negatif": 1, "olumsuz": 1, "kaçıyor": 2, "kaçın hemen": 2, "hayal kırıklığı": 3, "vasat": 1, "yazık": 1,
    "dikkat": 1, "sakın": 2, "çıkın": 2, "satın": 0, "boşalt": 2, "panik": 2, "felaket": 3, "yerlerde": 2,
}
NEGATORS = {"değil", "yok", "değildi", "olmaz", "olmadı"}
EMOJI_POS = "🚀📈💰👍😊🔥💪🤑✅😍"
EMOJI_NEG = "📉😡😭👎💀⚠😱😤❌🤬"

LABELS = {"olumlu": "Olumlu", "olumsuz": "Olumsuz", "notr": "Nötr / soru"}


def _norm(s):
    return (s or "").translate(TR_MAP).lower()


def _match(word, lex):
    best = 0
    for root, w in lex.items():
        if " " in root:
            continue
        if word.startswith(root) and len(root) >= 3:
            best = max(best, w)
    return best


def score(text):
    t = _norm(text)
    words = re.findall(r"[a-zçğıöşüâî]+", t)
    s = 0
    for i, w in enumerate(words):
        if w.startswith("satın") or w.startswith("düşün") or w.startswith("kaçır"):  # "satın al", "düşünüyorum"
            continue
        p, n = _match(w, POS), _match(w, NEG)
        val = p - n
        if val and any(x in NEGATORS for x in words[i + 1:i + 3]):
            val = -val
        s += val
    for phrase, w in NEG.items():
        if " " in phrase and phrase in t:
            s -= w
    s += sum(text.count(e) for e in EMOJI_POS) - sum(text.count(e) for e in EMOJI_NEG)
    return s


def classify(text):
    sc = score(text or "")
    if "?" in (text or "") and abs(sc) <= 2:   # soru cümleleri: zayıf sinyal varsa nötr / soru say
        return "notr"
    if sc > 0:
        return "olumlu"
    if sc < 0:
        return "olumsuz"
    return "notr"


STOP = set("""ve veya ile de da mi mı mu mü bu şu o bir için çok daha en gibi ama ki ne neden nasıl ben sen biz
siz onlar var yok olan olarak kadar sonra önce şimdi hep her hiç bile diye dedi değil gün bugün yarın fon fonu
fonun fonda fonlar fonları fonu fondan mı acaba artık sadece bence galiba gerçekten zaten yani""".split())


def top_words(texts, exclude=(), n=8):
    cnt = {}
    ex = {_norm(e) for e in exclude}
    for tx in texts:
        seen = set()
        for w in re.findall(r"[a-zçğıöşüâî]{4,}", _norm(tx)):
            if w in STOP or w in ex or any(w.startswith(e) for e in ex if e) or w in seen:
                continue
            seen.add(w)
            cnt[w] = cnt.get(w, 0) + 1
    return [w for w, c in sorted(cnt.items(), key=lambda x: -x[1]) if c >= 2][:n]


MENTION = re.compile(r"@\w{1,30}")
URL = re.compile(r"https?://\S+")


def anonymize(text):
    """Metin içindeki @kullanıcı etiketlerini ve linkleri gizler."""
    return URL.sub("[link]", MENTION.sub("@kullanıcı", text or "")).strip()
