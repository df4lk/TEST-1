"""Veille Clips, partie Twitch (BEST-OF-CLIPS).

Interroge l'API Twitch Helix pour savoir quels clips et quels streamers
marchent le mieux sur les jeux de Falka, et range le résultat dans des
tableaux CSV qui s'ouvrent dans Excel ou Google Sheets.

Les identifiants de l'application Twitch sont lus dans le fichier .env
(à côté de ce script), jamais écrits dans le code.

Lancement :  python veille_twitch.py
Aide :       python veille_twitch.py --help
"""

import argparse
import csv
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

from dossier_travail import FICHIER_ENV, SORTIE

ICI = Path(__file__).resolve().parent
API = "https://api.twitch.tv/helix"
URL_JETON = "https://id.twitch.tv/oauth2/token"

# Nom des clips téléchargés depuis Twitch :
# 20261212_PerfectAbstemiousTroutCclamChamp-EtfhQjdZEEo1fyzB_source.mp4
MOTIF_FICHIER = re.compile(r"(\d{8})_([A-Za-z0-9]+-[A-Za-z0-9_-]{16})_(?:source|portrait)")


# --------------------------------------------------------------------------
# Connexion à Twitch
# --------------------------------------------------------------------------

class ErreurVeille(Exception):
    """Erreur expliquée en français, à montrer telle quelle."""


class Twitch:
    def __init__(self, client_id, client_secret=None, jeton=None):
        """Connexion avec le secret (appli Confidentielle) ou avec un jeton
        déjà obtenu par « Se connecter avec Twitch » (appli Public)."""
        self.client_id = client_id
        if jeton:
            self.jeton = jeton
            return
        reponse = requests.post(
            URL_JETON,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "grant_type": "client_credentials",
            },
            timeout=30,
        )
        if reponse.status_code != 200:
            raise ErreurVeille(
                "Twitch refuse la connexion : le Client ID ou le secret est faux "
                f"(code {reponse.status_code})."
            )
        self.jeton = reponse.json()["access_token"]

    def get(self, chemin, params):
        reponse = requests.get(
            f"{API}/{chemin}",
            params=params,
            headers={"Client-Id": self.client_id, "Authorization": f"Bearer {self.jeton}"},
            timeout=30,
        )
        reponse.raise_for_status()
        return reponse.json()

    def get_pages(self, chemin, params, maximum):
        """Récupère plusieurs pages de résultats, jusqu'à `maximum` éléments."""
        params = dict(params)
        resultats = []
        while len(resultats) < maximum:
            params["first"] = min(100, maximum - len(resultats))
            donnees = self.get(chemin, params)
            resultats.extend(donnees.get("data", []))
            suite = donnees.get("pagination", {}).get("cursor")
            if not suite or not donnees.get("data"):
                break
            params["after"] = suite
        return resultats


# --------------------------------------------------------------------------
# Recherches
# --------------------------------------------------------------------------

def trouver_jeux(twitch, noms):
    jeux = twitch.get("games", [("name", n) for n in noms])["data"]
    trouves = {j["name"].lower() for j in jeux}
    for nom in noms:
        if nom.lower() not in trouves:
            print(f"  ! Jeu introuvable sur Twitch : « {nom} » (vérifie l'orthographe exacte)")
    return jeux


def top_clips_du_jeu(twitch, jeu, debut, fin, nombre):
    """Lit les clips les plus vus du jeu, toutes langues.

    Twitch ne renvoie qu'environ 1 000 clips par recherche : la période est
    donc découpée en tranches de 7 jours, lues chacune jusqu'à `nombre` clips,
    pour aller chercher plus loin que le haut du classement mondial (et
    trouver ainsi davantage de clips en français).
    """
    vus = {}
    tranche_debut = debut
    while tranche_debut < fin:
        tranche_fin = min(tranche_debut + timedelta(days=7), fin)
        for c in twitch.get_pages(
            "clips",
            {"game_id": jeu["id"], "started_at": date_api(tranche_debut), "ended_at": date_api(tranche_fin)},
            nombre,
        ):
            c["jeu"] = jeu["name"]
            vus[c["id"]] = c
        tranche_debut = tranche_fin
    return list(vus.values())


def date_api(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def classer_streamers(clips):
    par_streamer = defaultdict(list)
    for c in clips:
        par_streamer[c["broadcaster_name"]].append(c)
    lignes = []
    for nom, ses_clips in par_streamer.items():
        vues = [c["view_count"] for c in ses_clips]
        meilleur = max(ses_clips, key=lambda c: c["view_count"])
        lignes.append({
            "streamer": nom,
            "chaine": f"https://twitch.tv/{meilleur['broadcaster_name'].lower()}",
            "clips_dans_le_top": len(ses_clips),
            "vues_totales": sum(vues),
            "vues_moyennes": round(sum(vues) / len(vues)),
            "duree_moyenne_s": round(sum(c["duration"] for c in ses_clips) / len(ses_clips), 1),
            "jeux": ", ".join(sorted({c["jeu"] for c in ses_clips})),
            "meilleur_clip": meilleur["title"],
            "lien_meilleur_clip": meilleur["url"],
        })
    lignes.sort(key=lambda l: l["vues_totales"], reverse=True)
    return lignes


def clips_de_la_chaine(twitch, login, debut, fin, nombre):
    utilisateurs = twitch.get("users", {"login": login})["data"]
    if not utilisateurs:
        print(f"  ! Chaîne Twitch introuvable : « {login} »")
        return []
    return twitch.get_pages(
        "clips",
        {"broadcaster_id": utilisateurs[0]["id"], "started_at": debut, "ended_at": fin},
        nombre,
    )


def slugs_des_fichiers(dossier):
    """Retrouve l'identifiant Twitch de chaque clip à partir du nom de fichier."""
    slugs = {}
    for fichier in Path(dossier).rglob("*.mp4"):
        trouve = MOTIF_FICHIER.search(fichier.name)
        if trouve:
            slugs.setdefault(trouve.group(2), fichier.name)
    return slugs


def infos_clips_locaux(twitch, slugs):
    ids = list(slugs)
    clips = []
    for i in range(0, len(ids), 100):
        lot = ids[i:i + 100]
        clips.extend(twitch.get("clips", [("id", s) for s in lot])["data"])
    for c in clips:
        c["fichier"] = slugs.get(c["id"], "")
    absents = set(ids) - {c["id"] for c in clips}
    for s in sorted(absents):
        print(f"  ! Clip plus disponible sur Twitch : {slugs[s]}")
    return clips


# --------------------------------------------------------------------------
# Tableaux
# --------------------------------------------------------------------------

COLONNES_CLIP = [
    ("vues", "view_count"),
    ("streamer", "broadcaster_name"),
    ("titre", "title"),
    ("duree_s", "duration"),
    ("date", "created_at"),
    ("langue", "language"),
    ("cree_par", "creator_name"),
    ("lien", "url"),
]


def ligne_clip(c, extra=()):
    ligne = {nom: c.get(cle, "") for nom, cle in COLONNES_CLIP}
    ligne["date"] = str(ligne["date"])[:10]
    for cle in extra:
        ligne[cle] = c.get(cle, "")
    return ligne


def ecrire_csv(chemin, lignes):
    if not lignes:
        print(f"  (rien à écrire pour {chemin.name})")
        return
    # Point-virgule + BOM : Excel en français l'ouvre directement en colonnes.
    with open(chemin, "w", newline="", encoding="utf-8-sig") as f:
        ecrivain = csv.DictWriter(f, fieldnames=list(lignes[0]), delimiter=";")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    print(f"  -> {chemin}  ({len(lignes)} lignes)")


# --------------------------------------------------------------------------
# Programme principal
# --------------------------------------------------------------------------

def lire_arguments():
    p = argparse.ArgumentParser(description="Veille des clips Twitch qui marchent le mieux.")
    p.add_argument("--jeux", default=os.getenv("JEUX", "VALORANT"),
                   help="Jeux à analyser, séparés par des virgules (défaut : VALORANT)")
    p.add_argument("--jours", type=int, default=int(os.getenv("JOURS", "30")),
                   help="Période analysée, en jours (défaut : 30)")
    p.add_argument("--langue", default=os.getenv("LANGUE", "fr"),
                   help="Langue des clips (fr, en…). Vide = toutes (défaut : fr)")
    p.add_argument("--nombre", type=int, default=int(os.getenv("NOMBRE", "1000")),
                   help="Clips lus par jeu et par semaine, toutes langues (défaut et maximum Twitch : 1000)")
    p.add_argument("--chaine", default=os.getenv("CHAINE_FALKA", ""),
                   help="Login Twitch de Falka, pour classer ses propres clips")
    p.add_argument("--dossier-clips", default=os.getenv("DOSSIER_CLIPS", ""),
                   help="Dossier des clips déjà téléchargés (.mp4), pour retrouver leurs stats")
    p.add_argument("--sortie", default=str(SORTIE), help="Dossier des tableaux")
    return p.parse_args()


def executer(client_id, client_secret, jeux, jours, langue, nombre, chaine, dossier_clips, sortie,
             jeton=None):
    """Fait toute la veille. Utilisé par la ligne de commande et par la fenêtre."""
    if not client_id or not (client_secret or jeton):
        raise ErreurVeille("Il manque le Client ID ou le secret Twitch.")

    fin = datetime.now(timezone.utc)
    debut = fin - timedelta(days=jours)
    debut_txt, fin_txt = date_api(debut), date_api(fin)
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    horodatage = fin.astimezone().strftime("%Y-%m-%d_%Hh%M")

    print("Connexion à Twitch…")
    twitch = Twitch(client_id, client_secret, jeton)

    noms_jeux = [j.strip() for j in jeux.split(",") if j.strip()]
    print(f"Jeux : {', '.join(noms_jeux)} · {jours} derniers jours")
    tous_les_clips = []
    for jeu in trouver_jeux(twitch, noms_jeux):
        print(f"  {jeu['name']} : lecture des clips (quelques secondes)…")
        clips = top_clips_du_jeu(twitch, jeu, debut, fin, nombre)
        print(f"  {jeu['name']} : {len(clips)} clips lus, toutes langues")
        tous_les_clips.extend(clips)
    tous_les_clips.sort(key=lambda c: c["view_count"], reverse=True)

    print("Écriture des tableaux…")
    # Top mondial : les 300 clips les plus vus, et les streamers qui y figurent.
    monde = tous_les_clips[:300]
    ecrire_csv(sortie / f"{horodatage}_top_clips_monde.csv", [ligne_clip(c, ["jeu"]) for c in monde])
    ecrire_csv(sortie / f"{horodatage}_top_streamers_monde.csv", classer_streamers(monde))
    if langue:
        local = [c for c in tous_les_clips if c.get("language") == langue][:300]
        print(f"  Clips en « {langue} » retenus : {len(local)}")
        ecrire_csv(sortie / f"{horodatage}_top_clips_{langue}.csv", [ligne_clip(c, ["jeu"]) for c in local])
        ecrire_csv(sortie / f"{horodatage}_top_streamers_{langue}.csv", classer_streamers(local))

    if chaine:
        clips = clips_de_la_chaine(twitch, chaine, debut_txt, fin_txt, 200)
        ecrire_csv(sortie / f"{horodatage}_clips_{chaine}.csv", [ligne_clip(c) for c in clips])

    if dossier_clips:
        slugs = slugs_des_fichiers(dossier_clips)
        print(f"Clips trouvés dans le dossier : {len(slugs)}")
        if slugs:
            clips = infos_clips_locaux(twitch, slugs)
            clips.sort(key=lambda c: c["view_count"], reverse=True)
            ecrire_csv(sortie / f"{horodatage}_mes_clips_telecharges.csv",
                       [ligne_clip(c, ["fichier"]) for c in clips])

    print("Terminé.")
    return sortie


def main():
    load_dotenv(FICHIER_ENV)
    args = lire_arguments()
    try:
        executer(
            os.getenv("TWITCH_CLIENT_ID"), os.getenv("TWITCH_CLIENT_SECRET"),
            args.jeux, args.jours, args.langue, args.nombre,
            args.chaine, args.dossier_clips, args.sortie,
        )
    except ErreurVeille as e:
        sys.exit(str(e) + f" (vérifie le fichier {FICHIER_ENV}, modèle : .env.exemple)")


if __name__ == "__main__":
    main()
