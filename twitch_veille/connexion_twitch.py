"""« Se connecter avec Twitch » pour une appli de type Public (sans secret).

Flux « Device Code » de Twitch : l'outil affiche un code, la personne le valide
sur twitch.tv/activate avec son propre compte, et l'outil reçoit un jeton.
Le jeton est gardé dans jeton_twitch.json, sur ce PC uniquement (ignoré par git).

Doc : https://dev.twitch.tv/docs/authentication/getting-tokens-oauth/
"""

import json
import time
from pathlib import Path

import requests

ICI = Path(__file__).resolve().parent
FICHIER_JETON = ICI / "jeton_twitch.json"
URL_DEVICE = "https://id.twitch.tv/oauth2/device"
URL_TOKEN = "https://id.twitch.tv/oauth2/token"
URL_VALIDATE = "https://id.twitch.tv/oauth2/validate"
URL_REVOKE = "https://id.twitch.tv/oauth2/revoke"
GRANT_DEVICE = "urn:ietf:params:oauth:grant-type:device_code"

# L'outil ne lit que des données publiques (clips), il n'a besoin d'aucun droit.
# Si Twitch refuse une liste vide, on demande le droit le plus anodin (lecture
# de la liste des chaînes suivies), jamais un droit d'écriture.
SCOPES_ESSAYES = ["", "user:read:follows"]


class ConnexionImpossible(Exception):
    pass


def demarrer(client_id):
    """Demande un code à Twitch. Renvoie user_code, verification_uri, device_code…"""
    dernier = None
    for scopes in SCOPES_ESSAYES:
        r = requests.post(URL_DEVICE, data={"client_id": client_id, "scopes": scopes}, timeout=30)
        if r.status_code == 200:
            infos = r.json()
            infos["scopes"] = scopes
            return infos
        dernier = r
    raise ConnexionImpossible(
        "Twitch refuse de démarrer la connexion. Vérifie que le Client ID est celui "
        f"de l'appli de type « Public ». (code {dernier.status_code} : {dernier.text[:200]})"
    )


def attendre(client_id, infos, doit_arreter=lambda: False):
    """Attend que la personne valide le code sur Twitch, puis garde le jeton."""
    intervalle = infos.get("interval", 5)
    limite = time.time() + infos.get("expires_in", 1800)
    while time.time() < limite:
        if doit_arreter():
            raise ConnexionImpossible("Connexion annulée.")
        time.sleep(intervalle)
        r = requests.post(URL_TOKEN, data={
            "client_id": client_id,
            "scopes": infos["scopes"],
            "device_code": infos["device_code"],
            "grant_type": GRANT_DEVICE,
        }, timeout=30)
        if r.status_code == 200:
            jeton = r.json()
            sauver(client_id, jeton)
            return jeton
        message = r.json().get("message", "") if r.headers.get("content-type", "").startswith("application/json") else ""
        if message == "authorization_pending":
            continue
        if message == "slow_down":
            intervalle += 5
            continue
        raise ConnexionImpossible(f"Connexion refusée par Twitch ({message or r.status_code}).")
    raise ConnexionImpossible("Le code a expiré (30 minutes). Relance la connexion.")


def sauver(client_id, jeton):
    donnees = {
        "client_id": client_id,
        "access_token": jeton["access_token"],
        "refresh_token": jeton.get("refresh_token", ""),
        "obtenu_le": int(time.time()),
    }
    FICHIER_JETON.write_text(json.dumps(donnees, indent=2), encoding="utf-8")


def charger():
    if not FICHIER_JETON.exists():
        return None
    try:
        return json.loads(FICHIER_JETON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def qui_est_connecte():
    """Renvoie le pseudo Twitch connecté, ou None."""
    donnees = charger()
    if not donnees:
        return None
    r = requests.get(URL_VALIDATE, headers={"Authorization": f"OAuth {donnees['access_token']}"}, timeout=30)
    if r.status_code == 200:
        return r.json().get("login")
    return None


def jeton_valide(client_id):
    """Renvoie un jeton utilisable, en le renouvelant si besoin.

    Pour une appli Public, chaque refresh_token ne sert qu'une fois : le
    nouveau est enregistré tout de suite. Sans utilisation pendant 30 jours,
    il faut se reconnecter.
    """
    donnees = charger()
    if not donnees or donnees.get("client_id") != client_id:
        raise ConnexionImpossible("Pas encore connecté à Twitch : clique sur « Se connecter avec Twitch ».")
    r = requests.get(URL_VALIDATE, headers={"Authorization": f"OAuth {donnees['access_token']}"}, timeout=30)
    if r.status_code == 200:
        return donnees["access_token"]
    r = requests.post(URL_TOKEN, data={
        "client_id": client_id,
        "grant_type": "refresh_token",
        "refresh_token": donnees.get("refresh_token", ""),
    }, timeout=30)
    if r.status_code != 200:
        FICHIER_JETON.unlink(missing_ok=True)
        raise ConnexionImpossible("La connexion Twitch a expiré : reconnecte-toi avec « Se connecter avec Twitch ».")
    jeton = r.json()
    sauver(client_id, jeton)
    return jeton["access_token"]


def deconnecter():
    donnees = charger()
    if donnees:
        try:
            requests.post(URL_REVOKE, data={"client_id": donnees["client_id"],
                                            "token": donnees["access_token"]}, timeout=30)
        except requests.RequestException:
            pass
    FICHIER_JETON.unlink(missing_ok=True)
