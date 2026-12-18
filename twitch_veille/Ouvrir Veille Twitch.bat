@echo off
REM Double-clic : ouvre la fenetre Veille Twitch (si le double-clic sur le .pyw ne marche pas).
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw "Veille Twitch.pyw" & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw "Veille Twitch.pyw" & exit /b 0)
py "Veille Twitch.pyw"
if errorlevel 1 pause
