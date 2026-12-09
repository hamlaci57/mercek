#!/usr/bin/env bash
cd "$(dirname "$0")"
PY=python3; command -v python3 >/dev/null || PY=python
if ! command -v $PY >/dev/null; then echo "Python bulunamadi. python.org adresinden Python 3.11+ kur."; exit 1; fi
if [ ! -x .venv/bin/python ]; then echo "Sanal ortam olusturuluyor..."; $PY -m venv .venv; fi
if [ ! -f .venv/kurulum_tamam.txt ]; then
  echo "Paketler kuruluyor (sadece ilk seferde)..."
  .venv/bin/python -m pip install --upgrade pip && .venv/bin/python -m pip install -r requirements.txt && echo ok > .venv/kurulum_tamam.txt || { echo "Kurulum basarisiz"; exit 1; }
fi
( sleep 2; (open http://127.0.0.1:5000 || xdg-open http://127.0.0.1:5000) >/dev/null 2>&1 ) &
.venv/bin/python app.py
