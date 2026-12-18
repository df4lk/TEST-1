"""Veille YouTube Shorts pour BEST-OF-CLIPS (API officielle YouTube Data v3).

Cherche les Shorts les plus vus sur un sujet (Valorant par défaut) et range
les liens dans des tableaux CSV, avec une colonne « montage » à remplir à la
main (brut / léger / travaillé) après avoir regardé les vidéos.

La clé API Google est lue dans .env (YOUTUBE_API_KEY), jamais écrite dans le code.

Quota gratuit : 10 000 unités par jour. Une page de recherche (50 vidéos)
coûte 100 unités, les détails des vidéos 1 unité par lot de 50.
Lancement :  python veille_youtube.py --help
"""

import argparse
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

from dossier_travail import FICHIER_ENV, SORTIE
from veille_twitch import ErreurVeille, ecrire_csv

ICI = Path(__file__).resolve().parent
API = "https://www.googleapis.com/youtube/v3"
DUREE_MAX_SHORT = 180  # un Short dure au plus 3 minutes


class YouTube:
    def __init__(self, cle):
        if not cle:
            raise ErreurVeille("Il manque la clé API YouTube.")
        self.cle = cle

    def get(self, chemin, params):
        r = requests.get(f"{API}/{chemin}", params={**params, "key": self.cle}, timeout=30)
        if r.status_code == 400 and "API key not valid" in r.text:
            raise ErreurVeille("La clé API YouTube est refusée : vérifie-la.")
        if r.status_code == 403:
            raison = ""
            try:
                raison = r.json()["error"]["errors"][0]["reason"]
            except (ValueError, KeyError, IndexError):
                pass
            if raison == "quotaExceeded":
                raise ErreurVeille("Quota YouTube du jour atteint : réessaie demain.")
            raise ErreurVeille(
                "YouTube refuse l'accès. Vérifie que « YouTube Data API v3 » est bien "
                f"activée pour ta clé. ({raison or r.status_code})"
            )
        r.raise_for_status()
        return r.json()


def duree_en_secondes(iso):
    """PT1M5S -> 65"""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    j, h, mi, s = (int(x or 0) for x in m.groups())
    return j * 86400 + h * 3600 + mi * 60 + s


def chercher(yt, requete, debut, pages, langue):
    """Ids des vidéos courtes les plus vues pour la requête."""
    params = {
        "part": "id",
        "type": "video",
        "q": requete,
        "videoDuration": "short",  # moins de 4 minutes, affiné ensuite à 3 minutes
        "order": "viewCount",
        "publishedAfter": debut.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "maxResults": 50,
    }
    if langue:
        params["relevanceLanguage"] = langue
        pays = {"fr": "FR", "en": "US", "es": "ES", "de": "DE", "pt": "BR"}.get(langue)
        if pays:
            params["regionCode"] = pays
    ids = []
    for _ in range(pages):
        donnees = yt.get("search", params)
        ids.extend(item["id"]["videoId"] for item in donnees.get("items", []))
        suite = donnees.get("nextPageToken")
        if not suite:
            break
        params["pageToken"] = suite
    return list(dict.fromkeys(ids))


def details(yt, ids):
    videos = []
    for i in range(0, len(ids), 50):
        donnees = yt.get("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])})
        videos.extend(donnees.get("items", []))
    return videos


def ligne_video(v):
    sn, st = v["snippet"], v.get("statistics", {})
    return {
        "vues": int(st.get("viewCount", 0)),
        "likes": int(st.get("likeCount", 0)) if "likeCount" in st else "",
        "commentaires": int(st.get("commentCount", 0)) if "commentCount" in st else "",
        "duree_s": duree_en_secondes(v["contentDetails"].get("duration")),
        "chaine": sn.get("channelTitle", ""),
        "titre": sn.get("title", ""),
        "date": sn.get("publishedAt", "")[:10],
        "langue": sn.get("defaultAudioLanguage") or sn.get("defaultLanguage") or "",
        "lien": f"https://www.youtube.com/shorts/{v['id']}",
        "lien_chaine": f"https://www.youtube.com/channel/{sn.get('channelId', '')}",
        "montage": "",  # à remplir : brut / léger / travaillé
        "notes": "",
    }


def classer_chaines(lignes):
    par_chaine = defaultdict(list)
    for l in lignes:
        par_chaine[l["chaine"]].append(l)
    resultat = []
    for nom, ses in par_chaine.items():
        meilleur = max(ses, key=lambda l: l["vues"])
        resultat.append({
            "chaine": nom,
            "lien_chaine": meilleur["lien_chaine"],
            "shorts_dans_le_top": len(ses),
            "vues_totales": sum(l["vues"] for l in ses),
            "vues_moyennes": round(sum(l["vues"] for l in ses) / len(ses)),
            "duree_moyenne_s": round(sum(l["duree_s"] for l in ses) / len(ses), 1),
            "meilleur_short": meilleur["titre"],
            "lien_meilleur_short": meilleur["lien"],
            "montage": "",
        })
    resultat.sort(key=lambda r: r["vues_totales"], reverse=True)
    return resultat


def executer_youtube(cle, requetes, jours, langue, pages, sortie):
    """Veille YouTube complète. Renvoie le dossier des résultats."""
    yt = YouTube(cle)
    fin = datetime.now(timezone.utc)
    debut = fin - timedelta(days=jours)
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    horodatage = fin.astimezone().strftime("%Y-%m-%d_%Hh%M")
    liste = [r.strip() for r in requetes.split(",") if r.strip()]

    zones = [("monde", "", liste, pages)]
    if langue:
        # YouTube ne filtre pas vraiment par langue : on ajoute des mots-clés
        # dans la langue, on lit plus loin, puis on garde les vidéos de cette langue.
        extra = [f"{r} {langue}" for r in liste] + [f"{r} clip {langue}" for r in liste]
        zones.append((langue, langue, list(dict.fromkeys(liste + extra)), pages * 2))
    for nom_zone, code, requetes_zone, pages_zone in zones:
        print(f"YouTube Shorts · {nom_zone} · {', '.join(requetes_zone)} · {jours} derniers jours")
        ids = []
        for requete in requetes_zone:
            trouves = chercher(yt, requete, debut, pages_zone, code)
            print(f"  « {requete} » : {len(trouves)} vidéos trouvées")
            ids.extend(trouves)
        ids = list(dict.fromkeys(ids))
        videos = [v for v in details(yt, ids)
                  if 0 < duree_en_secondes(v["contentDetails"].get("duration")) <= DUREE_MAX_SHORT]
        lignes = sorted((ligne_video(v) for v in videos), key=lambda l: l["vues"], reverse=True)
        if code:
            # Langue de la vidéo indiquée par la chaîne ; si elle manque, on garde la vidéo.
            lignes = [l for l in lignes if not l["langue"] or l["langue"].lower().startswith(code)]
        print(f"  Shorts retenus (3 min max) : {len(lignes)}")
        ecrire_csv(sortie / f"{horodatage}_youtube_shorts_{nom_zone}.csv", lignes)
        ecrire_csv(sortie / f"{horodatage}_youtube_chaines_{nom_zone}.csv", classer_chaines(lignes))
    print("Terminé.")
    return sortie


def main():
    load_dotenv(FICHIER_ENV)
    p = argparse.ArgumentParser(description="Veille des YouTube Shorts les plus vus.")
    p.add_argument("--requetes", default=os.getenv("YOUTUBE_REQUETES", "valorant"),
                   help="Mots-clés séparés par des virgules (défaut : valorant)")
    p.add_argument("--jours", type=int, default=int(os.getenv("JOURS", "30")))
    p.add_argument("--langue", default=os.getenv("LANGUE", "fr"), help="fr, en… Vide = monde seulement")
    p.add_argument("--pages", type=int, default=2, help="Pages de 50 vidéos par mot-clé (100 unités de quota chacune)")
    p.add_argument("--sortie", default=str(SORTIE))
    a = p.parse_args()
    try:
        executer_youtube(os.getenv("YOUTUBE_API_KEY"), a.requetes, a.jours, a.langue, a.pages, a.sortie)
    except ErreurVeille as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
