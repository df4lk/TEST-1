"""Fenêtre de la veille Twitch : double-clic pour lancer, sans terminal.

Les identifiants saisis sont enregistrés dans le fichier .env de ce dossier
(jamais envoyé sur GitHub), pour ne pas avoir à les retaper.
"""

import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

from dotenv import dotenv_values, set_key  # noqa: E402

import veille_clips  # noqa: E402

FICHIER_ENV = ICI / ".env"
PERIODES = {"7 jours": 7, "30 jours": 30, "90 jours": 90}
LANGUES = {"Français": "fr", "Anglais": "en", "Toutes": ""}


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
        self.title("Veille Twitch · BEST-OF-CLIPS")
        self.minsize(620, 520)
        self.messages = queue.Queue()
        self.dossier_resultats = ICI / "sortie"

        reglages = dotenv_values(FICHIER_ENV) if FICHIER_ENV.exists() else {}
        self.client_id = tk.StringVar(value=reglages.get("TWITCH_CLIENT_ID") or "")
        self.client_secret = tk.StringVar(value=reglages.get("TWITCH_CLIENT_SECRET") or "")
        self.jeux = tk.StringVar(value=reglages.get("JEUX") or "VALORANT")
        self.chaine = tk.StringVar(value=reglages.get("CHAINE_FALKA") or "falkalive")
        self.dossier_clips = tk.StringVar(value=reglages.get("DOSSIER_CLIPS") or "")
        jours = str(reglages.get("JOURS") or "30")
        self.periode = tk.StringVar(value=next((k for k, v in PERIODES.items() if str(v) == jours), "30 jours"))
        langue = reglages.get("LANGUE", "fr") or ""
        self.langue = tk.StringVar(value=next((k for k, v in LANGUES.items() if v == langue), "Français"))

        self.construire()
        self.after(100, self.lire_messages)

    # ---------------------------------------------------------------- interface

    def construire(self):
        cadre = ttk.Frame(self, padding=14)
        cadre.pack(fill="both", expand=True)
        cadre.columnconfigure(1, weight=1)

        cles = ttk.LabelFrame(cadre, text="Appli Twitch (depuis Bitwarden, saisie une seule fois)", padding=10)
        cles.grid(row=0, column=0, columnspan=3, sticky="ew")
        cles.columnconfigure(1, weight=1)
        ttk.Label(cles, text="Client ID").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(cles, textvariable=self.client_id).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Label(cles, text="Secret").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(cles, textvariable=self.client_secret, show="•").grid(row=1, column=1, sticky="ew", padx=6)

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
        ttk.Label(cadre, text="Langue des clips").grid(row=ligne, column=0, sticky="w", pady=4)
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

        self.suivi = tk.Text(cadre, height=12, wrap="word", state="disabled")
        self.suivi.grid(row=ligne, column=0, columnspan=3, sticky="nsew")
        cadre.rowconfigure(ligne, weight=1)

    def ecrire(self, texte):
        self.suivi.configure(state="normal")
        self.suivi.insert("end", texte)
        self.suivi.see("end")
        self.suivi.configure(state="disabled")

    def lire_messages(self):
        while not self.messages.empty():
            message = self.messages.get()
            if message == "__FIN__":
                self.bouton_lancer.configure(state="normal")
            else:
                self.ecrire(message)
        self.after(100, self.lire_messages)

    # ---------------------------------------------------------------- actions

    def choisir_dossier(self):
        dossier = filedialog.askdirectory(title="Dossier des clips .mp4 déjà téléchargés")
        if dossier:
            self.dossier_clips.set(dossier)

    def enregistrer_reglages(self):
        FICHIER_ENV.touch(exist_ok=True)
        valeurs = {
            "TWITCH_CLIENT_ID": self.client_id.get().strip(),
            "TWITCH_CLIENT_SECRET": self.client_secret.get().strip(),
            "JEUX": self.jeux.get().strip(),
            "JOURS": str(PERIODES[self.periode.get()]),
            "LANGUE": LANGUES[self.langue.get()],
            "CHAINE_FALKA": self.chaine.get().strip(),
            "DOSSIER_CLIPS": self.dossier_clips.get().strip(),
        }
        for cle, valeur in valeurs.items():
            set_key(str(FICHIER_ENV), cle, valeur, quote_mode="never")
        return valeurs

    def lancer(self):
        if not self.client_id.get().strip() or not self.client_secret.get().strip():
            messagebox.showwarning("Identifiants manquants",
                                   "Colle le Client ID et le secret de l'appli Twitch depuis Bitwarden.")
            return
        valeurs = self.enregistrer_reglages()
        self.bouton_lancer.configure(state="disabled")
        self.suivi.configure(state="normal")
        self.suivi.delete("1.0", "end")
        self.suivi.configure(state="disabled")
        threading.Thread(target=self.travail, args=(valeurs,), daemon=True).start()

    def travail(self, v):
        ancienne_sortie = sys.stdout
        sys.stdout = SortieVersFenetre(self.messages)
        try:
            self.dossier_resultats = veille_clips.executer(
                v["TWITCH_CLIENT_ID"], v["TWITCH_CLIENT_SECRET"], v["JEUX"], int(v["JOURS"]),
                v["LANGUE"], 500, v["CHAINE_FALKA"], v["DOSSIER_CLIPS"], ICI / "sortie",
            )
            self.messages.put("\nC'est prêt : clique sur « Ouvrir les résultats ».\n")
        except veille_clips.ErreurVeille as e:
            self.messages.put(f"\nProblème : {e}\n")
        except Exception as e:  # erreur réseau ou réponse inattendue de Twitch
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
