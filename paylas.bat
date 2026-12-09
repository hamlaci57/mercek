@echo off
chcp 65001 >nul
title MERCEK - Paylasim linki
cd /d "%~dp0"
echo.
echo  ==========================================================
echo   MERCEK paylasim linki
echo   Once baslat.bat ile siteyi acmis olman gerekiyor.
echo  ==========================================================
echo.

curl -s -o nul http://127.0.0.1:5000/static/logo.svg
if errorlevel 1 goto siteyok

call :bul
if defined CF goto calistir

echo  cloudflared bulunamadi, kuruluyor. Bu sadece ilk seferde olur...
winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements
call :bul
if defined CF goto calistir

echo.
echo  [HATA] cloudflared kurulamadi ya da bulunamadi.
echo  Bu pencereyi kapatip paylas.bat'a tekrar cift tikla.
echo  Yine olmazsa bilgisayari yeniden baslatip dene.
pause
exit /b

:siteyok
echo  [HATA] Site su an calismiyor.
echo  Once baslat.bat'a cift tikla, site acilinca paylas.bat'i tekrar calistir.
pause
exit /b

:calistir
echo.
echo  Link hazirlaniyor. Asagidaki yazilarin icinde
echo      https://....trycloudflare.com
echo  ile biten satiri bul. Arkadaslarina gonderecegin link o.
echo.
echo  - Link sadece bu pencere ACIKKEN calisir.
echo  - Paylasimi bitirmek icin bu pencereyi kapat.
echo  - Her calistirdiginda link degisir.
echo  - Linkten girenler Misafir gorunumunde: banka bilgilerin gizli,
echo    hicbir seyi degistiremezler.
echo.
"%CF%" tunnel --url http://127.0.0.1:5000
pause
exit /b

:bul
set "CF="
for /f "delims=" %%i in ('where cloudflared 2^>nul') do if not defined CF set "CF=%%i"
if not defined CF if exist "%ProgramFiles(x86)%\cloudflared\cloudflared.exe" set "CF=%ProgramFiles(x86)%\cloudflared\cloudflared.exe"
if not defined CF if exist "%ProgramFiles%\cloudflared\cloudflared.exe" set "CF=%ProgramFiles%\cloudflared\cloudflared.exe"
if not defined CF if exist "%LOCALAPPDATA%\Microsoft\WinGet\Links\cloudflared.exe" set "CF=%LOCALAPPDATA%\Microsoft\WinGet\Links\cloudflared.exe"
exit /b 0
