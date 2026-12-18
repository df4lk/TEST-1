# Veille Twitch : quels clips et quels streamers marchent le mieux

Ce script interroge l'API officielle de Twitch et sort 4 tableaux (CSV, à ouvrir dans Excel ou Google Sheets) :

| Fichier | Contenu |
| --- | --- |
| `…_top_clips.csv` | Les clips les plus vus sur les jeux choisis, sur la période (vues, streamer, titre, durée, lien) |
| `…_top_streamers.csv` | Les streamers qui ont le plus de clips dans ce top, avec leurs vues totales et moyennes et leur meilleur clip |
| `…_clips_<chaine>.csv` | Les clips de la chaîne de Falka, du plus vu au moins vu (si `CHAINE_FALKA` est rempli) |
| `…_mes_clips_telecharges.csv` | Les stats Twitch des clips déjà téléchargés, retrouvés grâce au nom des fichiers .mp4 (si `DOSSIER_CLIPS` est rempli) |

Les tableaux arrivent dans le dossier `sortie/`, avec la date et l'heure dans le nom.

## Installation (une seule fois, sous Windows)

1. **Installer Python** : https://www.python.org/downloads/ → bouton « Download Python ». Pendant l'installation, **coche la case « Add python.exe to PATH »** en bas de la première fenêtre.
2. **Récupérer le code** : sur la page GitHub du dépôt, bouton vert « Code » → « Download ZIP », puis clic droit sur le ZIP → « Extraire tout ».
3. **Ouvrir un terminal dans le dossier** : ouvre le dossier `twitch_veille` dans l'Explorateur, clique dans la barre d'adresse, tape `powershell` et Entrée.
4. **Installer les bibliothèques** :
   ```
   python -m pip install -r requirements.txt
   ```
5. **Mettre les identifiants Twitch** :
   - Copie `.env.exemple` et renomme la copie en `.env` (si Windows cache les extensions : Affichage → cocher « Extensions de noms de fichiers »).
   - Ouvre `.env` avec le Bloc-notes et colle le Client ID et le secret de l'appli « Df4lk-Clips » depuis Bitwarden après les `=`.
   - Ne partage jamais ce fichier, et ne colle jamais ces valeurs dans un chat.

## Lancer

Dans le terminal ouvert dans `twitch_veille` :

```
python veille_clips.py
```

Exemples de réglages :

```
python veille_clips.py --jeux "VALORANT,Fortnite" --jours 7
python veille_clips.py --langue ""          (toutes les langues)
python veille_clips.py --chaine falka_login --dossier-clips "G:\Mon Drive\[FALKA&DAV]\BEST-OF-CLIPS\03_CLIPS\1_A_TRAITER"
```

Les mêmes réglages peuvent être écrits une fois pour toutes dans `.env` (`JEUX`, `JOURS`, `LANGUE`, `CHAINE_FALKA`, `DOSSIER_CLIPS`).

## Bon à savoir

- Le nom de jeu doit être exactement celui de Twitch (ex. `VALORANT`, `League of Legends`, `Grand Theft Auto V`).
- Twitch renvoie les clips du plus vu au moins vu. Le filtre de langue s'applique ensuite, donc `--nombre` (500 par défaut) règle combien de clips sont lus avant ce filtre.
- Le nombre d'abonnés d'une chaîne n'est pas lisible avec ce type de connexion ; le classement se fait sur les vues des clips.
