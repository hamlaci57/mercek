@echo off
chcp 65001 >nul
title MERCEK
cd /d "%~dp0"
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY (
  echo.
  echo  [HATA] Python bulunamadi.
  echo  python.org/downloads adresinden Python 3.11 veya ustunu kur.
  echo  Kurulumun ILK ekraninda "Add python.exe to PATH" kutusunu isaretlemeyi unutma.
  echo.
  pause
  exit /b
)
if not exist ".venv\Scripts\python.exe" (
  echo  Ilk calistirma: sanal ortam olusturuluyor...
  %PY% -m venv .venv
)
if not exist ".venv\kurulum_tamam_v2.txt" (
  echo  Gerekli paketler kuruluyor ^(sadece ilk seferde, 1-3 dakika^)...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo  [HATA] Paketler kurulamadi. Internet baglantini kontrol edip tekrar dene.
    pause
    exit /b
  )
  echo ok> ".venv\kurulum_tamam_v2.txt"
)
start "" "http://127.0.0.1:5000"
".venv\Scripts\python.exe" app.py
pause
