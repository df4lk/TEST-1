@echo off
REM Double-clic : installe les bibliotheques necessaires (une seule fois).
py -m pip install -r "%~dp0requirements.txt" || python -m pip install -r "%~dp0requirements.txt"
echo.
echo Installation terminee. Tu peux fermer cette fenetre et ouvrir "Veille Twitch".
pause
