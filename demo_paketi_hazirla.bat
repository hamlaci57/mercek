@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  Sunucu icin demo veritabani hazirlaniyor...
echo  (Banka fonlarin, sanal portfoyun ve adin KOPYADAN silinir; orijinal dosyana dokunulmaz.)
echo.
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" demo_disa_aktar.py
) else (
  python demo_disa_aktar.py
)
echo.
pause
