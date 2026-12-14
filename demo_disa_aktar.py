"""Sunucu (internet) sürümü için demo veritabanı hazırlar.

Kendi bilgisayarındaki veri/mercek.db dosyasının KOPYASINI alır ve kopyadan
kişisel her şeyi siler: banka fonların (Fonlarım), sanal portföy emirlerin,
adın ve kayıtlar. Sonuç: veri_demo/mercek_demo.db (sadece fon listesi, fiyatlar,
haberler ve anonim yorumlar). Orijinal dosyana dokunulmaz.
"""
import os
import shutil
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(BASE, "veri", "mercek.db")
out_dir = os.path.join(BASE, "veri_demo")
dst = os.path.join(out_dir, "mercek_demo.db")

if not os.path.exists(src):
    raise SystemExit("veri/mercek.db bulunamadı. Önce baslat.bat ile siteyi bir kez aç.")
os.makedirs(out_dir, exist_ok=True)
con = sqlite3.connect(src)
bk = sqlite3.connect(dst)
con.backup(bk)          # açık olsa bile güvenli kopya
con.close()

tables = {r[0] for r in bk.execute("SELECT name FROM sqlite_master WHERE type='table'")}
for t in ("bank_tx", "orders", "logs", "alerts", "notifications", "quiz_attempts"):
    if t in tables:
        bk.execute(f"DELETE FROM {t}")
if "settings" in tables:
    bk.execute("DELETE FROM settings WHERE key IN ('kullanici_adi', 'ilk_giris')")
bk.commit()
bk.execute("PRAGMA journal_mode=DELETE")
bk.execute("VACUUM")
kalan = bk.execute("SELECT COUNT(*) FROM bank_tx").fetchone()[0] if "bank_tx" in tables else 0
fon = bk.execute("SELECT COUNT(*) FROM funds").fetchone()[0]
fiyat = bk.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
bk.close()
print(f"Hazır: {dst}")
print(f"  Takip edilen fon: {fon} · fiyat kaydı: {fiyat} · banka kaydı: {kalan} (0 olmalı)")
