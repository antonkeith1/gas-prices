@echo off
cd /d "%~dp0"
echo This puts the place and address lists for the whole US online, in your free Cloudflare account.
echo It can take up to an hour the first time. You can keep using the computer. Leave this window open.
echo If a browser window opens, sign in to Cloudflare there.
echo.
node unpack.js
if errorlevel 1 goto failed
set tries=0
:again
set /a tries+=1
call npx --yes wrangler@4.177.0 deploy
if not errorlevel 1 goto done
if %tries% lss 4 (
  echo.
  echo It stopped. Trying again: it goes on where it was.
  goto again
)
:failed
echo.
echo It did not finish. Send Claude a screenshot of this window.
pause
exit /b 1
:done
echo.
echo DONE. Tell Claude it finished.
pause
exit /b 0
