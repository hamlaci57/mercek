"""MERCEK - veritabanı katmanı (SQLite, Python ile birlikte gelir)."""
import os
import sqlite3
from datetime import date, datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "veri", "mercek.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS funds (
    code TEXT PRIMARY KEY,
    title TEXT,
    category TEXT DEFAULT 'Diğer',
    buy_valor INTEGER DEFAULT 1,
    sell_valor INTEGER DEFAULT 1,
    twitter_query TEXT,
    watched INTEGER DEFAULT 1,
    is_demo INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS prices (
    fund_code TEXT,
    date TEXT,
    price REAL,
    source TEXT DEFAULT 'tefas',
    PRIMARY KEY (fund_code, date)
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_code TEXT,
    source_type TEXT NOT NULL,      -- resmi | haber | kullanici | ai
    source_name TEXT,
    title TEXT,
    content TEXT,
    url TEXT,
    published_at TEXT,
    link_level TEXT DEFAULT 'dogrudan', -- dogrudan | portfoy | dolayli
    external_id TEXT UNIQUE,
    likes INTEGER,
    retweets INTEGER,
    is_demo INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_code TEXT,
    side TEXT,                 -- AL | SAT
    amount REAL,               -- AL: TL tutarı, SAT: pay adedi
    order_date TEXT,
    exec_date TEXT,            -- valöre göre beklenen gerçekleşme günü
    status TEXT DEFAULT 'BEKLIYOR', -- BEKLIYOR | GERCEKLESTI | IPTAL
    exec_price REAL,
    units REAL,
    note TEXT,
    sources TEXT,              -- virgülle ayrılmış kaynak türleri
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS bank_tx (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_code TEXT,
    date TEXT,
    side TEXT,                 -- AL | SAT | ELDE (portföy özeti satırı)
    units REAL,
    price REAL,
    amount REAL,
    source TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tefas_funds (
    code TEXT PRIMARY KEY,
    title TEXT,
    kind TEXT,
    type_desc TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT DEFAULT CURRENT_TIMESTAMP,
    kind TEXT,
    message TEXT
);CREATE TABLE IF NOT EXISTS alerts (       -- fiyat ve haber uyarıları (owner: 'me' ya da misafir kimliği)
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT DEFAULT 'me',
    fund_code TEXT,
    kind TEXT,
    threshold REAL,
    created_at TEXT,
    last_key TEXT,
    active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT DEFAULT 'me',
    alert_id INTEGER,
    fund_code TEXT,
    kind TEXT,
    text TEXT,
    created_at TEXT,
    read INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS fund_alloc (      -- fonun varlık dağılımı (TEFAS), günde en fazla bir kez yenilenir
    code TEXT PRIMARY KEY,
    date TEXT,
    data TEXT,
    fetched_at TEXT
);
CREATE TABLE IF NOT EXISTS quiz_attempts (  -- finansal okuryazarlık mini testi
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT DEFAULT 'me',
    created_at TEXT,
    score INTEGER,
    total INTEGER,
    answers TEXT
);
"""

START_CASH = 100000.0


def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=20)   # aynı anda çok ziyaretçi olursa kilidi beklesin
    con.row_factory = sqlite3.Row
    return con


def init():
    with connect() as con:
        con.execute("PRAGMA journal_mode=WAL")     # okuma ve yazma aynı anda yapılabilsin (çok ziyaretçi için)
        con.executescript(SCHEMA)
        cols = [r[1] for r in con.execute("PRAGMA table_info(items)")]
        if "sentiment" not in cols:
            con.execute("ALTER TABLE items ADD COLUMN sentiment TEXT")
        fcols = [r[1] for r in con.execute("PRAGMA table_info(funds)")]
        if "star" not in fcols:
            con.execute("ALTER TABLE funds ADD COLUMN star INTEGER DEFAULT 0")
        if "color" not in fcols:
            con.execute("ALTER TABLE funds ADD COLUMN color TEXT")
        for tbl in ("funds", "tefas_funds"):
            if "risk" not in [r[1] for r in con.execute(f"PRAGMA table_info({tbl})")]:
                con.execute(f"ALTER TABLE {tbl} ADD COLUMN risk INTEGER")
        tx_cols = [r[1] for r in con.execute("PRAGMA table_info(bank_tx)")]
        if "bank" not in tx_cols:
            con.execute("ALTER TABLE bank_tx ADD COLUMN bank TEXT")
        ocols = [r[1] for r in con.execute("PRAGMA table_info(orders)")]
        if "owner" not in ocols:   # sanal portföy: her ziyaretçinin kendi emirleri ("me" = site sahibi)
            con.execute("ALTER TABLE orders ADD COLUMN owner TEXT DEFAULT 'me'")
        for col in ("ders", "tekrar", "ders_at"):   # Kararlarına geri dön: kararın sonradan gözden geçirilmesi
            if col not in ocols:
                con.execute(f"ALTER TABLE orders ADD COLUMN {col} TEXT")
        if "sentiment_manual" not in cols:
            con.execute("ALTER TABLE items ADD COLUMN sentiment_manual INTEGER DEFAULT 0")
        # Gizlilik: eski sürümden kalan kullanıcı adlarını ve tweet linklerini temizle
        con.execute("UPDATE items SET source_name='X kullanıcısı', url=NULL "
                    "WHERE source_type='kullanici' AND source_name LIKE 'X · @%'")
        con.commit()
    fill_sentiments()
    # Tek seferlik temizlik: eski sürümün örnek fonlarda açtığı sanal emirleri sil (bakiye 100.000 TL'ye döner)
    if get_setting("ornek_emirler_temizlendi") != "1":
        run("DELETE FROM orders WHERE fund_code IN (SELECT code FROM funds WHERE is_demo=1) "
            "OR fund_code IN ('DPP','DHS','DAL','DBR')")
        set_setting("ornek_emirler_temizlendi", "1")


def fill_sentiments():
    import duygu
    rows = q("SELECT id, content FROM items WHERE source_type='kullanici' AND sentiment IS NULL")
    for r in rows:
        run("UPDATE items SET sentiment=? WHERE id=?", (duygu.classify(r["content"]), r["id"]))


def opinion_pulse(code, days=30):
    """Bir fon için son N gündeki kullanıcı görüşlerinin dağılımı. Kullanıcı adı içermez."""
    import duygu
    rows = q("SELECT content, sentiment FROM items WHERE fund_code=? AND source_type='kullanici' "
             "AND published_at >= date('now', ?)", (code, f"-{days} day"))
    n = len(rows)
    c = {"olumlu": 0, "olumsuz": 0, "notr": 0}
    for r in rows:
        c[r["sentiment"] or "notr"] = c.get(r["sentiment"] or "notr", 0) + 1
    if not n:
        return {"n": 0, "counts": c, "pct": {k: 0 for k in c}, "majority": None, "words": [], "days": days}
    pct = {k: v / n * 100 for k, v in c.items()}
    top = max(c, key=c.get)
    srt = sorted(pct.values(), reverse=True)
    majority = top if (srt[0] - srt[1]) >= 10 else "karisik"
    return {"n": n, "counts": c, "pct": pct, "majority": majority, "days": days,
            "words": duygu.top_words([r["content"] for r in rows], exclude=[code])}


def q(sql, params=(), one=False):
    con = connect()
    try:
        rows = con.execute(sql, params).fetchall()
    finally:
        con.close()
    return (rows[0] if rows else None) if one else rows


def run(sql, params=()):
    con = connect()
    try:
        cur = con.execute(sql, params)
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


def get_setting(key, default=""):
    r = q("SELECT value FROM settings WHERE key=?", (key,), one=True)
    return r["value"] if r else default


def set_setting(key, value):
    run("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value))


def log(kind, message):
    print(f"[MERCEK] {kind}: {message}", flush=True)   # sunucu kayıtlarında (Render Logs) da görünsün
    run("INSERT INTO logs(kind,message) VALUES(?,?)", (kind, message))


# ---------- tarih yardımcıları ----------
def add_business_days(d, n):
    cur = d
    added = 0
    while added < n:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            added += 1
    return cur


def today():
    return date.today()


def parse_date(s):
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


# ---------- fiyatlar ----------
def latest_price(code):
    return q("SELECT date, price, source FROM prices WHERE fund_code=? ORDER BY date DESC LIMIT 1",
             (code,), one=True)


def last_positive_price(code):
    """Sıfırdan büyük son fiyat (tasfiyedeki fonlarda TEFAS fiyatı 0 görünür; son gerçek fiyat budur)."""
    return q("SELECT date, price, source FROM prices WHERE fund_code=? AND price>0 ORDER BY date DESC LIMIT 1",
             (code,), one=True)


def price_series(code, days=90):
    rows = q("SELECT date, price FROM prices WHERE fund_code=? ORDER BY date DESC LIMIT ?", (code, days))
    return list(reversed([dict(r) for r in rows]))


def change_pct(code, back=1):
    rows = q("SELECT price FROM prices WHERE fund_code=? ORDER BY date DESC LIMIT ?", (code, back + 1))
    if len(rows) < back + 1 or not rows[-1]["price"]:
        return None
    return (rows[0]["price"] / rows[-1]["price"] - 1) * 100


# ---------- sanal portföy (deterministik hesaplama motoru) ----------
def process_pending_orders():
    """Valör günü gelmiş ve o güne ait (ya da sonrası) fiyatı yayımlanmış emirleri gerçekleştirir."""
    pend = q("SELECT * FROM orders WHERE status='BEKLIYOR' ORDER BY id")
    for o in pend:
        p = q("SELECT date, price FROM prices WHERE fund_code=? AND date>=? ORDER BY date ASC LIMIT 1",
              (o["fund_code"], o["exec_date"]), one=True)
        if not p:
            continue
        if o["side"] == "AL":
            units = o["amount"] / p["price"]
        else:
            units = o["amount"]
        run("UPDATE orders SET status='GERCEKLESTI', exec_price=?, units=?, exec_date=? WHERE id=?",
            (p["price"], units, p["date"], o["id"]))


def portfolio_state(owner="me"):
    process_pending_orders()
    cash = START_CASH
    holdings = {}
    reserved_units = {}
    for o in q("SELECT * FROM orders WHERE status!='IPTAL' AND COALESCE(owner,'me')=? ORDER BY id", (owner,)):
        code = o["fund_code"]
        h = holdings.setdefault(code, {"units": 0.0, "cost": 0.0})
        if o["side"] == "AL":
            cash -= o["amount"]  # emir anında bakiye bloke edilir
            if o["status"] == "GERCEKLESTI":
                h["units"] += o["units"]
                h["cost"] += o["amount"]
        else:
            if o["status"] == "GERCEKLESTI":
                avg = h["cost"] / h["units"] if h["units"] else 0
                h["units"] -= o["units"]
                h["cost"] -= avg * o["units"]
                cash += o["units"] * o["exec_price"]
            else:
                reserved_units[code] = reserved_units.get(code, 0) + o["amount"]
    rows = []
    total_value = 0.0
    for code, h in holdings.items():
        if h["units"] <= 1e-9:
            continue
        lp = latest_price(code)
        price = lp["price"] if lp else 0
        value = h["units"] * price
        total_value += value
        fund = q("SELECT * FROM funds WHERE code=?", (code,), one=True)
        rows.append({
            "code": code,
            "title": fund["title"] if fund else code,
            "category": fund["category"] if fund else "Diğer",
            "units": h["units"],
            "available_units": h["units"] - reserved_units.get(code, 0),
            "cost": h["cost"],
            "price": price,
            "price_date": lp["date"] if lp else "-",
            "value": value,
            "pl": value - h["cost"],
            "pl_pct": ((value / h["cost"] - 1) * 100) if h["cost"] else 0,
        })
    pending_buy = sum(o["amount"] for o in q("SELECT amount FROM orders WHERE status='BEKLIYOR' AND side='AL' "
                                             "AND COALESCE(owner,'me')=?", (owner,)))
    total = cash + total_value + pending_buy
    return {
        "cash": cash,
        "pending_buy": pending_buy,
        "holdings": sorted(rows, key=lambda r: -r["value"]),
        "invested_value": total_value,
        "total": total,
        "pl": total - START_CASH,
        "pl_pct": (total / START_CASH - 1) * 100,
    }
