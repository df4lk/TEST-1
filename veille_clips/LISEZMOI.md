# Veille Clips : quels clips et Shorts marchent le mieux (Twitch + YouTube)

Ce script interroge l'API officielle de Twitch et sort 4 tableaux (CSV, à ouvrir dans Excel ou Google Sheets) :

| Fichier | Contenu |
| --- | --- |
| `…_top_clips_monde.csv` | Les 300 clips les plus vus sur les jeux choisis, toutes langues |
| `…_top_streamers_monde.csv` | Les streamers de ce top mondial : nombre de clips, vues totales et moyennes, meilleur clip |
| `…_top_clips_fr.csv` / `…_top_streamers_fr.csv` | Les mêmes tableaux pour les clips en français (ou la langue choisie) |
| `…_clips_<chaine>.csv` | Les clips de la chaîne de Falka, du plus vu au moins vu |
| `…_mes_clips_telecharges.csv` | Les stats Twitch des clips déjà téléchargés, retrouvés grâce au nom des fichiers .mp4 |

Seules des informations sont lues (quelques dizaines de Ko) : aucune vidéo n'est téléchargée.

## Dossier de travail (hors du kit)

Réglages (`.env`), connexion Twitch (`jeton_twitch.json`) et résultats (`sortie/`) sont rangés dans **`C:\Forge du Faucon\Veille`** (ou `<dossier perso>\Forge du Faucon\Veille` si `C:\Forge du Faucon` n'existe pas). On peut donc supprimer le kit et en extraire une nouvelle version sans rien perdre. Le chemin est rappelé en bas de la fenêtre.

## Le plus simple : la fenêtre (sans terminal)

1. **Python** doit être installé (https://www.python.org/downloads/, case « Add python.exe to PATH » cochée).
2. **Récupérer le code** : ZIP téléchargé depuis GitHub, clic droit → « Extraire tout ».
3. Dans le dossier `veille_clips`, **double-clic sur `Installer (une fois).bat`**. Attends le message « Installation terminée », puis ferme la fenêtre.
4. **Double-clic sur `Veille Clips.pyw`**, puis connecte-toi à Twitch (une seule fois) :
   - **Avec mon compte Twitch (recommandé)** : le Client ID de l'appli de type « Public » est déjà rempli (il n'est pas secret) : clique sur « Se connecter avec Twitch », puis valide le code sur la page Twitch qui s'ouvre (le code est déjà copié). Chaque testeur utilise ainsi son propre compte, sans aucun secret. La connexion tient tant que l'outil sert au moins une fois tous les 30 jours.
   - **Avec les clés de l'appli** : colle le Client ID et le secret de l'appli confidentielle « Df4lk-Clips » depuis Bitwarden. Réservé à ton PC : ce secret ne se partage pas.
5. Règle le jeu, la période, la langue, choisis si tu veux le dossier de tes clips déjà téléchargés, puis **Lancer**. À la fin, **Ouvrir les résultats** ouvre le dossier des tableaux.

Si le double-clic sur `Veille Clips.pyw` n'ouvre rien ou demande avec quoi l'ouvrir, utilise `Ouvrir Veille Clips.bat` à la place.

Important : extrais toujours le ZIP avant de lancer quoi que ce soit (sinon Windows lance les fichiers depuis un dossier temporaire et ne trouve pas les autres).

## Créer l'appli Twitch de type « Public » (une fois, par David)

Sur https://dev.twitch.tv/console/apps → « Register Your Application » :
- Nom : par exemple `Df4lk-Clips-Testeurs`
- OAuth Redirect URLs : `http://localhost` (non utilisé, mais obligatoire)
- Catégorie : « Application Integration »
- **Client Type : Public**
Récupère le Client ID affiché, à mettre dans `TWITCH_PUBLIC_CLIENT_ID` du kit.

## Installation pour la ligne de commande (facultatif)

1. Ouvre `veille_clips` dans l'Explorateur, clique dans la barre d'adresse, tape `powershell` et Entrée.
2. `python -m pip install -r requirements.txt`
3. Copie `.env.exemple` en `.env` et colle les identifiants après les `=` (ou lance la fenêtre une fois : elle crée ce fichier).

## Lancer en ligne de commande

Dans le terminal ouvert dans `veille_clips` :

```
python veille_twitch.py
```

Exemples de réglages :

```
python veille_twitch.py --jeux "VALORANT,Fortnite" --jours 7
python veille_twitch.py --langue ""          (toutes les langues)
python veille_twitch.py --chaine falkalive --dossier-clips "G:\Mon Drive\[FALKA&DAV]\BEST-OF-CLIPS\03_CLIPS\1_A_TRAITER"
```

Les mêmes réglages peuvent être écrits une fois pour toutes dans `.env` (`JEUX`, `JOURS`, `LANGUE`, `CHAINE_FALKA`, `DOSSIER_CLIPS`).

## Bon à savoir

- Le nom de jeu doit être exactement celui de Twitch (ex. `VALORANT`, `League of Legends`, `Grand Theft Auto V`).
- Twitch renvoie les clips du plus vu au moins vu, au plus environ 1 000 par recherche, sans filtre de langue. Le script découpe donc la période en semaines et lit jusqu'à 1 000 clips par semaine, puis trie par langue.
- La ligne de commande utilise les clés de l'appli (Client ID + secret) ; la connexion par compte Twitch passe par la fenêtre.
- Le nombre d'abonnés d'une chaîne n'est pas lisible avec ce type de connexion ; le classement se fait sur les vues des clips.

## Onglet « YouTube Shorts »

Cherche les Shorts les plus vus sur un mot-clé (Valorant par défaut), en français et dans le monde, et sort deux tableaux par zone : `…_youtube_shorts_….csv` (vues, likes, durée, chaîne, titre, lien) et `…_youtube_chaines_….csv` (les chaînes qui publient le plus de Shorts qui marchent). Les colonnes **montage** (brut / léger / travaillé) et **notes** sont à remplir en regardant les vidéos ; les chaînes « travaillé » vont dans `REFERENCES_YOUTUBE.md`.

Seuls les liens et les chiffres sont récupérés, via l'API officielle : aucune vidéo n'est téléchargée.

### Obtenir la clé API YouTube (gratuit, une fois)

1. Va sur https://console.cloud.google.com/ et connecte-toi avec un compte Google.
2. En haut, « Sélectionner un projet » → « Nouveau projet » → nom `veille-clips` → Créer.
3. Menu ☰ → « API et services » → « Bibliothèque » → cherche **YouTube Data API v3** → « Activer ».
4. « API et services » → « Identifiants » → « Créer des identifiants » → « Clé API ». Copie la clé.
5. Conseillé : clique sur la clé → « Restreindre la clé » → coche seulement « YouTube Data API v3 » → Enregistrer.
6. Colle la clé dans l'onglet YouTube Shorts de la fenêtre (elle est gardée dans `.env`, jamais envoyée sur GitHub).

Quota gratuit : 10 000 unités par jour ; une veille complète (monde + FR, 1 mot-clé) en utilise environ 1 400. En FR, l’outil ajoute « fr » et « clip fr » aux mots-clés et ne garde que les vidéos en français (ou sans langue indiquée).
