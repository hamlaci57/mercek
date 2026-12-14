"""Finansal okuryazarlık mini testi (rapor 9.2: dört soruluk kısa test, ilk gün ve sonraki denemelerin karşılaştırması).

Sorular, uluslararası finansal okuryazarlık araştırmalarında ölçülen dört temel kavrama göre ekip tarafından
yazılmıştır: faiz hesabı, bileşik faiz, enflasyon ve risk çeşitlendirmesi.
"""
import json

import db

SORULAR = [
    {"id": "faiz", "kavram": "Faiz hesabı",
     "soru": "Bir hesaba 1.000 TL yatırdın ve yıllık faiz %10 (vergi ve kesinti yok). Hiç para çekmezsen 1 yıl sonra hesapta ne olur?",
     "secenekler": ["1.010 TL", "1.100 TL", "1.000 TL", "Bilmiyorum"], "dogru": 1,
     "aciklama": "1.000 TL'nin %10'u 100 TL'dir; bir yıl sonra hesapta 1.000 + 100 = 1.100 TL olur."},
    {"id": "bilesik", "kavram": "Bileşik faiz",
     "soru": "Aynı 1.000 TL'yi yıllık %10 faizle 2 yıl hiç dokunmadan bırakırsan, iki yıllık toplam kazancın nasıl olur?",
     "secenekler": ["200 TL'den az", "Tam 200 TL", "200 TL'den fazla", "Bilmiyorum"], "dogru": 2,
     "aciklama": "İkinci yıl faiz, ilk yılın faiziyle büyümüş 1.100 TL üzerinden işler: 1.100 × %10 = 110 TL. "
                 "Toplam kazanç 100 + 110 = 210 TL olur. Faizin faizine bileşik faiz denir."},
    {"id": "enflasyon", "kavram": "Enflasyon",
     "soru": "Fonun bir yılda %30 kazandırdı; aynı yıl fiyatlar (enflasyon) %40 arttı. Bir yıl sonra paranla ne alabilirsin?",
     "secenekler": ["Bir yıl öncekinden daha çok şey", "Aynı miktarda şey", "Bir yıl öncekinden daha az şey", "Bilmiyorum"],
     "dogru": 2,
     "aciklama": "Paran %30 arttı ama fiyatlar %40 arttı; paranın alım gücü azaldı. Getiriyi her zaman enflasyonla birlikte "
                 "düşünmek gerekir (reel getiri)."},
    {"id": "cesit", "kavram": "Risk çeşitlendirmesi",
     "soru": "Genellikle hangisi daha az risklidir?",
     "secenekler": ["Bütün parayı tek bir hisseye ya da tek bir fona yatırmak",
                    "Parayı farklı türdeki birkaç fona dağıtmak", "İkisinin riski aynıdır", "Bilmiyorum"], "dogru": 1,
     "aciklama": "Farklı türdeki varlıklar farklı etkenlere bağlıdır; biri düşerken diğeri dengeleyebilir. "
                 "Buna çeşitlendirme denir. Riski azaltır ama tamamen yok etmez."},
]


def puanla(form):
    cevaplar, puan = {}, 0
    for s in SORULAR:
        v = form.get(s["id"])
        try:
            v = int(v)
        except (TypeError, ValueError):
            v = None
        cevaplar[s["id"]] = v
        if v == s["dogru"]:
            puan += 1
    return puan, cevaplar


def kaydet(owner, puan, cevaplar):
    from datetime import datetime
    db.run("INSERT INTO quiz_attempts(owner,created_at,score,total,answers) VALUES(?,?,?,?,?)",
           (owner, datetime.now().strftime("%Y-%m-%d %H:%M"), puan, len(SORULAR), json.dumps(cevaplar)))


def gecmis(owner):
    rows = [dict(r) for r in db.q("SELECT * FROM quiz_attempts WHERE owner=? ORDER BY id", (owner,))]
    if not rows:
        return None
    first, last = rows[0], rows[-1]
    return {"n": len(rows), "first": first, "last": last, "best": max(r["score"] for r in rows),
            "delta": last["score"] - first["score"]}
