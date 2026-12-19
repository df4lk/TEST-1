"""Fenêtre Veille Clips (Twitch + YouTube Shorts) : double-clic pour lancer, sans terminal.

Les réglages saisis sont enregistrés dans le dossier de travail (voir
dossier_travail.py), hors du kit et jamais envoyés sur GitHub.
"""

import os
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

from dotenv import dotenv_values, set_key  # noqa: E402

import connexion_twitch  # noqa: E402
from dossier_travail import DOSSIER, FICHIER_ENV, SORTIE  # noqa: E402
import veille_twitch  # noqa: E402
import veille_youtube  # noqa: E402

PERIODES = {"7 jours": 7, "30 jours": 30, "90 jours": 90}
LANGUES = {"Français + monde": "fr", "Anglais + monde": "en", "Monde seulement": ""}
# Client ID de l'appli Twitch de type Public du projet (pas un secret).
CLIENT_ID_PUBLIC_KIT = "iwemsqvh64hqcqlskbxv65potxszct"
MODE_COMPTE = "compte"
MODE_CLES = "cles"


class SortieVersFenetre:
    """Envoie les print() du script dans la zone de suivi de la fenêtre."""

    def __init__(self, file):
        self.file = file

    def write(self, texte):
        if texte:
            self.file.put(texte)

    def flush(self):
        pass


class Fenetre(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Veille Clips · BEST-OF-CLIPS")
        self.minsize(620, 520)
        self.messages = queue.Queue()
        self.dossier_resultats = SORTIE

        reglages = dotenv_values(FICHIER_ENV) if FICHIER_ENV.exists() else {}
        self.mode = tk.StringVar(value=reglages.get("MODE_CONNEXION") or MODE_COMPTE)
        self.public_client_id = tk.StringVar(value=reglages.get("TWITCH_PUBLIC_CLIENT_ID") or CLIENT_ID_PUBLIC_KIT)
        self.etat_connexion = tk.StringVar(value="Pas connecté")
        self.connexion_en_cours = False
        self.client_id = tk.StringVar(value=reglages.get("TWITCH_CLIENT_ID") or "")
        self.client_secret = tk.StringVar(value=reglages.get("TWITCH_CLIENT_SECRET") or "")
        self.jeux = tk.StringVar(value=reglages.get("JEUX") or "VALORANT")
        self.chaine = tk.StringVar(value=reglages.get("CHAINE_FALKA") or "falkalive")
        self.dossier_clips = tk.StringVar(value=reglages.get("DOSSIER_CLIPS") or "")
        self.cle_youtube = tk.StringVar(value=reglages.get("YOUTUBE_API_KEY") or "")
        self.requetes_youtube = tk.StringVar(value=reglages.get("YOUTUBE_REQUETES") or "valorant")
        self.periode_youtube = tk.StringVar(value="30 jours")
        self.langue_youtube = tk.StringVar(value="Français + monde")
        jours = str(reglages.get("JOURS") or "30")
        self.periode = tk.StringVar(value=next((k for k, v in PERIODES.items() if str(v) == jours), "30 jours"))
        langue = reglages.get("LANGUE", "fr") or ""
        self.langue = tk.StringVar(value=next((k for k, v in LANGUES.items() if v == langue), "Français + monde"))

        self.construire()
        self.changer_mode()
        self.after(100, self.lire_messages)
        threading.Thread(target=self.verifier_connexion, daemon=True).start()

    # ---------------------------------------------------------------- interface

    def construire(self):
        ttk.Label(self, text=f"Réglages, connexion et résultats gardés dans : {DOSSIER}",
                  foreground="#555").pack(side="bottom", anchor="w", padx=14, pady=(0, 8))
        onglets = ttk.Notebook(self)
        onglets.pack(fill="both", expand=True)
        cadre = ttk.Frame(onglets, padding=14)
        onglets.add(cadre, text="Clips Twitch")
        self.construire_youtube(onglets)
        cadre.columnconfigure(1, weight=1)

        connexion = ttk.LabelFrame(cadre, text="Connexion à Twitch", padding=10)
        connexion.grid(row=0, column=0, columnspan=3, sticky="ew")
        connexion.columnconfigure(0, weight=1)
        ttk.Radiobutton(connexion, text="Avec mon compte Twitch (recommandé, aucun secret)",
                        variable=self.mode, value=MODE_COMPTE, command=self.changer_mode).grid(
            row=0, column=0, sticky="w")
        ttk.Radiobutton(connexion, text="Avec les clés de l'appli (Client ID + secret depuis Bitwarden)",
                        variable=self.mode, value=MODE_CLES, command=self.changer_mode).grid(
            row=1, column=0, sticky="w")

        self.zone_compte = ttk.Frame(connexion)
        self.zone_compte.columnconfigure(1, weight=1)
        ttk.Label(self.zone_compte, text="Client ID (appli Public)").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(self.zone_compte, textvariable=self.public_client_id).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Label(self.zone_compte, textvariable=self.etat_connexion).grid(row=1, column=0, columnspan=2,
                                                                            sticky="w", pady=(6, 0))
        self.bouton_connexion = ttk.Button(self.zone_compte, text="Se connecter avec Twitch",
                                           command=self.connecter_ou_deconnecter)
        self.bouton_connexion.grid(row=1, column=1, sticky="e", pady=(6, 0))

        self.zone_cles = ttk.Frame(connexion)
        self.zone_cles.columnconfigure(1, weight=1)
        ttk.Label(self.zone_cles, text="Client ID").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(self.zone_cles, textvariable=self.client_id).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Label(self.zone_cles, text="Secret").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(self.zone_cles, textvariable=self.client_secret, show="•").grid(row=1, column=1, sticky="ew", padx=6)

        ligne = 1
        for texte, variable in (("Jeux (séparés par des virgules)", self.jeux),
                                ("Chaîne de Falka", self.chaine)):
            ttk.Label(cadre, text=texte).grid(row=ligne, column=0, sticky="w", pady=(10, 2))
            ttk.Entry(cadre, textvariable=variable).grid(row=ligne, column=1, columnspan=2, sticky="ew", pady=(10, 2))
            ligne += 1

        ttk.Label(cadre, text="Période").grid(row=ligne, column=0, sticky="w", pady=4)
        ttk.Combobox(cadre, textvariable=self.periode, values=list(PERIODES), state="readonly",
                     width=12).grid(row=ligne, column=1, sticky="w")
        ligne += 1
        ttk.Label(cadre, text="Tableaux à produire").grid(row=ligne, column=0, sticky="w", pady=4)
        ttk.Combobox(cadre, textvariable=self.langue, values=list(LANGUES), state="readonly",
                     width=12).grid(row=ligne, column=1, sticky="w")
        ligne += 1

        ttk.Label(cadre, text="Clips déjà téléchargés").grid(row=ligne, column=0, sticky="w", pady=4)
        ttk.Entry(cadre, textvariable=self.dossier_clips).grid(row=ligne, column=1, sticky="ew")
        ttk.Button(cadre, text="Choisir le dossier…", command=self.choisir_dossier).grid(
            row=ligne, column=2, padx=(6, 0))
        ligne += 1

        boutons = ttk.Frame(cadre)
        boutons.grid(row=ligne, column=0, columnspan=3, sticky="ew", pady=12)
        self.bouton_lancer = ttk.Button(boutons, text="Lancer", command=self.lancer)
        self.bouton_lancer.pack(side="left")
        self.bouton_ouvrir = ttk.Button(boutons, text="Ouvrir les résultats", command=self.ouvrir_resultats)
        self.bouton_ouvrir.pack(side="left", padx=8)
        ligne += 1

        self.suivi_twitch = tk.Text(cadre, height=12, wrap="word", state="disabled")
        self.suivi_twitch.grid(row=ligne, column=0, columnspan=3, sticky="nsew")
        cadre.rowconfigure(ligne, weight=1)
        self.suivi = self.suivi_twitch

    def construire_youtube(self, onglets):
        cadre = ttk.Frame(onglets, padding=14)
        onglets.add(cadre, text="YouTube Shorts")
        cadre.columnconfigure(1, weight=1)

        ttk.Label(cadre, text="Trouve les Shorts les plus vus et les chaînes qui les publient. "
                              "Remplis ensuite la colonne « montage » (brut / léger / travaillé).",
                  wraplength=560).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(cadre, text="Clé API YouTube").grid(row=1, column=0, sticky="w", pady=(10, 2))
        ttk.Entry(cadre, textvariable=self.cle_youtube, show="•").grid(row=1, column=1, sticky="ew", pady=(10, 2))
        ttk.Button(cadre, text="Obtenir une clé…", command=lambda: webbrowser.open(
            "https://console.cloud.google.com/apis/library/youtube.googleapis.com")).grid(
            row=1, column=2, padx=(6, 0), pady=(10, 2))
        ttk.Label(cadre, text="Mots-clés (séparés par des virgules)").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(cadre, textvariable=self.requetes_youtube).grid(row=2, column=1, columnspan=2, sticky="ew")
        ttk.Label(cadre, text="Période").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Combobox(cadre, textvariable=self.periode_youtube, values=list(PERIODES), state="readonly",
                     width=12).grid(row=3, column=1, sticky="w")
        ttk.Label(cadre, text="Tableaux à produire").grid(row=4, column=0, sticky="w", pady=4)
        ttk.Combobox(cadre, textvariable=self.langue_youtube, values=list(LANGUES), state="readonly",
                     width=16).grid(row=4, column=1, sticky="w")

        boutons = ttk.Frame(cadre)
        boutons.grid(row=5, column=0, columnspan=3, sticky="ew", pady=12)
        self.bouton_lancer_youtube = ttk.Button(boutons, text="Lancer", command=self.lancer_youtube)
        self.bouton_lancer_youtube.pack(side="left")
        ttk.Button(boutons, text="Ouvrir les résultats", command=self.ouvrir_resultats).pack(side="left", padx=8)

        self.suivi_youtube = tk.Text(cadre, height=12, wrap="word", state="disabled")
        self.suivi_youtube.grid(row=6, column=0, columnspan=3, sticky="nsew")
        cadre.rowconfigure(6, weight=1)

    def ecrire(self, texte):
        self.suivi.configure(state="normal")
        self.suivi.insert("end", texte)
        self.suivi.see("end")
        self.suivi.configure(state="disabled")

    def ui(self, fonction, *arguments):
        """Demande une mise à jour de la fenêtre depuis un travail en arrière-plan."""
        self.messages.put((fonction, arguments))

    def lire_messages(self):
        while not self.messages.empty():
            message = self.messages.get()
            if isinstance(message, tuple):
                fonction, arguments = message
                fonction(*arguments)
            elif message == "__FIN__":
                self.bouton_lancer.configure(state="normal")
                self.bouton_lancer_youtube.configure(state="normal")
            else:
                self.ecrire(message)
        self.after(100, self.lire_messages)

    # ---------------------------------------------------------------- actions

    def changer_mode(self):
        if self.mode.get() == MODE_COMPTE:
            self.zone_cles.grid_forget()
            self.zone_compte.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        else:
            self.zone_compte.grid_forget()
            self.zone_cles.grid(row=2, column=0, sticky="ew", pady=(6, 0))

    def verifier_connexion(self):
        try:
            pseudo = connexion_twitch.qui_est_connecte()
        except Exception:
            pseudo = None
        self.ui(self.afficher_connexion, pseudo)

    def afficher_connexion(self, pseudo):
        if pseudo:
            self.etat_connexion.set(f"Connecté : {pseudo}")
            self.bouton_connexion.configure(text="Se déconnecter")
        else:
            self.etat_connexion.set("Pas connecté")
            self.bouton_connexion.configure(text="Se connecter avec Twitch")

    def connecter_ou_deconnecter(self):
        if self.connexion_en_cours:
            return
        if self.bouton_connexion.cget("text") == "Se déconnecter":
            connexion_twitch.deconnecter()
            self.afficher_connexion(None)
            return
        client_id = self.public_client_id.get().strip()
        if not client_id:
            messagebox.showwarning("Client ID manquant",
                                   "Colle le Client ID de l'appli Twitch de type « Public ».")
            return
        self.enregistrer_reglages()
        self.connexion_en_cours = True
        self.bouton_connexion.configure(state="disabled")
        self.etat_connexion.set("Demande d'un code à Twitch…")
        threading.Thread(target=self.flux_connexion, args=(client_id,), daemon=True).start()

    def flux_connexion(self, client_id):
        self.annuler_connexion = False
        try:
            infos = connexion_twitch.demarrer(client_id)
            self.ui(self.montrer_code, infos)
            connexion_twitch.attendre(client_id, infos, lambda: self.annuler_connexion)
            pseudo = connexion_twitch.qui_est_connecte()
            self.ui(self.afficher_connexion, pseudo)
        except Exception as e:
            self.ui(self.etat_connexion.set, f"Échec : {e}")
        finally:
            self.connexion_en_cours = False
            self.ui(self.fermer_code)
            self.ui(self.bouton_connexion.configure, {"state": "normal"})

    def montrer_code(self, infos):
        """Petite fenêtre avec le code, valable 30 minutes, à valider sur Twitch."""
        code = infos["user_code"]
        lien = infos["verification_uri"]
        self.etat_connexion.set("En attente de la validation sur Twitch…")
        self.fenetre_code = tk.Toplevel(self)
        self.fenetre_code.title("Se connecter avec Twitch")
        self.fenetre_code.resizable(False, False)
        self.fenetre_code.protocol("WM_DELETE_WINDOW", self.annuler)
        cadre = ttk.Frame(self.fenetre_code, padding=16)
        cadre.pack()
        ttk.Label(cadre, text="Sur la page Twitch, connecte-toi avec le compte voulu,\n"
                              "puis saisis ce code, pas ton pseudo (valable 30 minutes) :").pack(anchor="w")
        champ = ttk.Entry(cadre, font=("Segoe UI", 22, "bold"), width=12, justify="center")
        champ.insert(0, code)
        champ.configure(state="readonly")
        champ.pack(pady=10)
        ttk.Label(cadre, text="N'utilise que ce code-là : chaque nouvel essai en crée un autre\n"
                              "et rend le précédent invalide.").pack(anchor="w")
        boutons = ttk.Frame(cadre)
        boutons.pack(pady=(12, 0), fill="x")
        ttk.Button(boutons, text="Ouvrir la page Twitch",
                   command=lambda: webbrowser.open(lien)).pack(side="left")
        ttk.Button(boutons, text="Copier le code",
                   command=lambda: self.copier(code)).pack(side="left", padx=6)
        ttk.Button(boutons, text="Copier le lien (autre navigateur)",
                   command=lambda: self.copier(lien)).pack(side="left")
        ttk.Button(cadre, text="Annuler", command=self.annuler).pack(anchor="e", pady=(10, 0))
        self.copier(code)
        webbrowser.open(lien)

    def copier(self, texte):
        self.clipboard_clear()
        self.clipboard_append(texte)

    def annuler(self):
        self.annuler_connexion = True
        self.fermer_code()

    def fermer_code(self):
        fenetre = getattr(self, "fenetre_code", None)
        if fenetre is not None and fenetre.winfo_exists():
            fenetre.destroy()
        self.fenetre_code = None

    def choisir_dossier(self):
        dossier = filedialog.askdirectory(title="Dossier des clips .mp4 déjà téléchargés")
        if dossier:
            self.dossier_clips.set(dossier)

    def enregistrer_reglages(self):
        FICHIER_ENV.touch(exist_ok=True)
        valeurs = {
            "MODE_CONNEXION": self.mode.get(),
            "TWITCH_PUBLIC_CLIENT_ID": self.public_client_id.get().strip(),
            "TWITCH_CLIENT_ID": self.client_id.get().strip(),
            "TWITCH_CLIENT_SECRET": self.client_secret.get().strip(),
            "JEUX": self.jeux.get().strip(),
            "JOURS": str(PERIODES[self.periode.get()]),
            "LANGUE": LANGUES[self.langue.get()],
            "CHAINE_FALKA": self.chaine.get().strip(),
            "DOSSIER_CLIPS": self.dossier_clips.get().strip(),
            "YOUTUBE_API_KEY": self.cle_youtube.get().strip(),
            "YOUTUBE_REQUETES": self.requetes_youtube.get().strip(),
        }
        for cle, valeur in valeurs.items():
            set_key(str(FICHIER_ENV), cle, valeur, quote_mode="never")
        return valeurs

    def lancer(self):
        if self.mode.get() == MODE_CLES and (
                not self.client_id.get().strip() or not self.client_secret.get().strip()):
            messagebox.showwarning("Identifiants manquants",
                                   "Colle le Client ID et le secret de l'appli Twitch depuis Bitwarden.")
            return
        if self.mode.get() == MODE_COMPTE and not self.public_client_id.get().strip():
            messagebox.showwarning("Client ID manquant",
                                   "Colle le Client ID de l'appli Twitch de type « Public », "
                                   "puis clique sur « Se connecter avec Twitch ».")
            return
        valeurs = self.enregistrer_reglages()
        self.bouton_lancer.configure(state="disabled")
        self.bouton_lancer_youtube.configure(state="disabled")
        self.suivi = self.suivi_twitch
        self.suivi.configure(state="normal")
        self.suivi.delete("1.0", "end")
        self.suivi.configure(state="disabled")
        threading.Thread(target=self.travail, args=(valeurs,), daemon=True).start()

    def travail(self, v):
        ancienne_sortie = sys.stdout
        sys.stdout = SortieVersFenetre(self.messages)
        try:
            if v["MODE_CONNEXION"] == MODE_COMPTE:
                client_id, secret = v["TWITCH_PUBLIC_CLIENT_ID"], None
                jeton = connexion_twitch.jeton_valide(client_id)
            else:
                client_id, secret, jeton = v["TWITCH_CLIENT_ID"], v["TWITCH_CLIENT_SECRET"], None
            self.dossier_resultats = veille_twitch.executer(
                client_id, secret, v["JEUX"], int(v["JOURS"]),
                v["LANGUE"], 1000, v["CHAINE_FALKA"], v["DOSSIER_CLIPS"], SORTIE, jeton=jeton,
            )
            self.messages.put("\nC'est prêt : clique sur « Ouvrir les résultats ».\n")
        except (veille_twitch.ErreurVeille, connexion_twitch.ConnexionImpossible) as e:
            self.messages.put(f"\nProblème : {e}\n")
        except Exception as e:  # erreur réseau ou réponse inattendue de Twitch
            self.messages.put(f"\nProblème inattendu : {e}\n")
        finally:
            sys.stdout = ancienne_sortie
            self.messages.put("__FIN__")

    def lancer_youtube(self):
        if not self.cle_youtube.get().strip():
            messagebox.showwarning("Clé manquante",
                                   "Colle ta clé API YouTube (bouton « Obtenir une clé… » pour en créer une).")
            return
        valeurs = self.enregistrer_reglages()
        valeurs["JOURS_YT"] = PERIODES[self.periode_youtube.get()]
        valeurs["LANGUE_YT"] = LANGUES[self.langue_youtube.get()]
        self.bouton_lancer.configure(state="disabled")
        self.bouton_lancer_youtube.configure(state="disabled")
        self.suivi = self.suivi_youtube
        self.suivi.configure(state="normal")
        self.suivi.delete("1.0", "end")
        self.suivi.configure(state="disabled")
        threading.Thread(target=self.travail_youtube, args=(valeurs,), daemon=True).start()

    def travail_youtube(self, v):
        ancienne_sortie = sys.stdout
        sys.stdout = SortieVersFenetre(self.messages)
        try:
            self.dossier_resultats = veille_youtube.executer_youtube(
                v["YOUTUBE_API_KEY"], v["YOUTUBE_REQUETES"], v["JOURS_YT"], v["LANGUE_YT"], 2, SORTIE)
            self.messages.put("\nC'est prêt : clique sur « Ouvrir les résultats ».\n")
        except veille_twitch.ErreurVeille as e:
            self.messages.put(f"\nProblème : {e}\n")
        except Exception as e:
            self.messages.put(f"\nProblème inattendu : {e}\n")
        finally:
            sys.stdout = ancienne_sortie
            self.messages.put("__FIN__")

    def ouvrir_resultats(self):
        dossier = Path(self.dossier_resultats)
        dossier.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(dossier)
        else:
            messagebox.showinfo("Résultats", str(dossier))


if __name__ == "__main__":
    Fenetre().mainloop()
