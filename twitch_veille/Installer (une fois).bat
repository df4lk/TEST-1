@echo off
chcp 65001 >nul
REM Double-clic : installe les bibliotheques necessaires (une seule fois).
cd /d "%~dp0"

if not exist "requirements.txt" (
  echo [ERREUR] Fichiers introuvables.
  echo Le ZIP n'a pas ete extrait : clic droit sur le ZIP, "Extraire tout",
  echo puis relance ce fichier depuis le dossier extrait.
  pause
  exit /b 1
)

set "PY="
where py >nul 2>nul && set "PY=py"
if not defined PY (
  python -c "import sys" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo [ERREUR] Python est introuvable.
  echo Installe-le depuis https://www.python.org/downloads/
  echo en cochant "Add python.exe to PATH", puis relance ce fichier.
  pause
  exit /b 1
)

%PY% -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo.
  echo [ERREUR] L'installation a echoue. Envoie une capture de cette fenetre.
  pause
  exit /b 1
)

echo.
echo Installation terminee. Tu peux fermer cette fenetre et ouvrir "Veille Twitch".
pause
