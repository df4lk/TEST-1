"""Dossier de travail, en dehors du kit.

Réglages (.env), connexion Twitch (jeton_twitch.json) et résultats (sortie/)
sont rangés ici, pour qu'on puisse supprimer et réinstaller le kit sans rien
perdre.

Ordre de choix :
1. la variable d'environnement VEILLE_DOSSIER, si elle existe ;
2. sous Windows, C:\\Forge du Faucon\\Veille si le dossier C:\\Forge du Faucon existe ;
3. sinon <dossier perso>\\Forge du Faucon\\Veille.
"""

import os
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
FORGE_WINDOWS = Path(r"C:\Forge du Faucon")


def choisir_dossier():
    if os.environ.get("VEILLE_DOSSIER"):
        return Path(os.environ["VEILLE_DOSSIER"])
    if sys.platform == "win32" and FORGE_WINDOWS.exists():
        return FORGE_WINDOWS / "Veille"
    return Path.home() / "Forge du Faucon" / "Veille"


DOSSIER = choisir_dossier()
DOSSIER.mkdir(parents=True, exist_ok=True)
FICHIER_ENV = DOSSIER / ".env"
FICHIER_JETON = DOSSIER / "jeton_twitch.json"
SORTIE = DOSSIER / "sortie"

# Reprend les réglages d'une ancienne version qui les gardait dans le kit.
for _ancien, _nouveau in ((KIT / ".env", FICHIER_ENV), (KIT / "jeton_twitch.json", FICHIER_JETON)):
    if _ancien.exists() and not _nouveau.exists():
        shutil.copy2(_ancien, _nouveau)
