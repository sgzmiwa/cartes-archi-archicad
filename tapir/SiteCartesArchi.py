# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///

# /// tapir
# category = "import-export"
# archicad-versions = [30]
# min-tapir-version = "1.7.3"
# changes = "model"
# ///

"""Site cartes.archi

Importe dans Archicad un paquet « site 3D » téléchargé sur cartes.archi (site.json + dossier maps,
ou le zip qui les contient) : un terrain modifiable et une Forme fermée par bâtiment, avec les
photos par face quand elles existent. À lancer dans un projet vide. Si le projet est neuf, le script
demande où l'enregistrer. S'il est déjà enregistré, il reste intact : l'import se fait dans une copie à côté.

Le script demande le zip du site 3D. L'import depuis votre compte cartes.archi ouvrira plus tard.
--fichier ouvre directement le choix du zip. --sans-textures importe en maquette blanche.
Pour masquer les photos après coup sans rien réimporter : Vue > Options de vue 3D > Maquette blanche.

Première version, testée sur Archicad 30 et macOS seulement.
https://github.com/sgzmiwa/cartes-archi-archicad
"""
import argparse
import datetime
import os
import sys
import tempfile
import zipfile
from pathlib import Path

SCRIPT_NAME = "Site cartes.archi"


def _tcl_de_python_de_base() -> None:
    # Adapté de utilities/ui.py de Tapir (https://github.com/ENZYME-APD/tapir-archicad-automation),
    # Copyright (c) 2024 Enzyme APD, licence MIT.
    """uv lance le script dans un environnement virtuel : sur macOS, Tcl/Tk n'y trouve pas ses fichiers
    et la première boîte de dialogue échoue (« Can't find a usable init.tcl »). Même correctif que les
    scripts fournis avec Tapir : on indique les copies de l'installation Python de base."""
    import glob
    import os
    if sys.platform == "win32":
        return
    for variable, motif, marqueur in (("TCL_LIBRARY", "tcl8.*", "init.tcl"), ("TK_LIBRARY", "tk8.*", "tk.tcl")):
        if os.environ.get(variable):
            continue
        trouves = sorted(glob.glob(os.path.join(sys.base_prefix, "lib", motif, marqueur)))
        if trouves:
            os.environ[variable] = os.path.dirname(trouves[-1])


_tcl_de_python_de_base()
SCRIPTS = Path(__file__).resolve().parent / "scripts"


TYPES_3D = ("Morph", "Mesh", "Wall", "Roof", "Slab", "Object", "Column", "Beam", "Stair")


def refus_du_projet(client, info: dict):
    """Dit pourquoi le projet ouvert ne convient pas, ou None s'il convient. Ne modifie rien."""
    if info.get("isTeamwork"):
        return "projet Teamwork refusé. Ouvrez un projet individuel vide."
    if any(client.call("GetElementsByType", elementType=t)["elements"] for t in TYPES_3D):
        nom = Path(info["projectPath"]).name if info.get("projectPath") else "sans titre"
        return (f"le projet ouvert ({nom}) contient déjà des éléments 3D, peut-être un site déjà importé. "
                "Ouvrez un projet neuf et vide, puis relancez le script. Rien n'a été modifié.")
    return None


# La connexion au compte n'est pas encore ouverte sur cartes.archi : on demande directement le zip.
# Passer à True le jour de l'ouverture. CARTES_ARCHI_URL (serveur d'essai) l'active aussi.
COMPTE_OUVERT = False


def demander_origine():
    """Petite fenêtre à trois boutons : "compte", "fichier" ou None si la fenêtre est fermée."""
    import tkinter
    racine = tkinter.Tk()
    racine.title(SCRIPT_NAME)
    racine.resizable(False, False)
    reponse = {"choix": None}

    def choisir(valeur):
        reponse["choix"] = valeur
        racine.destroy()

    tkinter.Label(racine, text="D'où vient le site 3D à importer ?", padx=28, pady=16).pack()
    tkinter.Button(racine, text="Un fichier zip téléchargé sur cartes.archi", width=40, command=lambda: choisir("fichier")).pack(padx=20, pady=4)
    tkinter.Button(racine, text="Mon compte cartes.archi", width=40, command=lambda: choisir("compte")).pack(padx=20, pady=4)
    tkinter.Button(racine, text="Annuler", width=40, command=lambda: choisir(None)).pack(padx=20, pady=(4, 16))
    racine.attributes("-topmost", True)
    racine.mainloop()
    return reponse["choix"]


def choisir_destination(titre_paquet: str):
    """Projet neuf jamais enregistré : demande où l'enregistrer."""
    import tkinter
    from tkinter import filedialog
    racine = tkinter.Tk()
    racine.withdraw()
    chemin = filedialog.asksaveasfilename(
        title="2/2 Où enregistrer le projet Archicad du site ?", defaultextension=".pln",
        initialfile=titre_paquet + ".pln", filetypes=[("Projet Archicad", "*.pln")])
    racine.destroy()
    return Path(chemin) if chemin else None


def choisir_paquet():
    """Boîte de dialogue système : un zip ou un site.json."""
    import tkinter
    from tkinter import filedialog
    racine = tkinter.Tk()
    racine.withdraw()
    chemin = filedialog.askopenfilename(
        title="1/2 Choisissez le zip du site 3D cartes.archi",
        filetypes=[("Paquet site", "*.zip *.json")])
    racine.destroy()
    return Path(chemin) if chemin else None


def depuis_le_compte(analyse):
    """Va chercher le paquet sur cartes.archi. Connexion par code validé dans le navigateur, sans mot de passe ici."""
    import tkinter
    import webbrowser
    from tkinter import messagebox, simpledialog
    import compte
    racine = tkinter.Tk()
    racine.withdraw()

    def afficher(code, url):
        messagebox.showinfo(SCRIPT_NAME, f"Votre navigateur va s'ouvrir sur cartes.archi.\nVérifiez que le code affiché est bien :\n\n{code}\n\npuis autorisez Archicad.", parent=racine)

    try:
        for essai in (1, 2):                          # un jeton révoqué relance une fois la connexion
            jeton = compte.lire_jeton() or compte.connecter(afficher, webbrowser.open)
            try:
                if not analyse:
                    liste = compte.analyses(jeton)
                    if not liste:
                        raise compte.Probleme("Aucune analyse sur ce compte.")
                    lignes = "\n".join(f"{i + 1}. {compte.libelle(x)}" for i, x in enumerate(liste[:30]))
                    n = simpledialog.askinteger(SCRIPT_NAME, "Quelle analyse importer ?\n\n" + lignes, minvalue=1, maxvalue=min(30, len(liste)), parent=racine)
                    if not n:
                        return None
                    analyse = str(liste[n - 1]["id"])
                return compte.paquet(jeton, analyse, Path(tempfile.mkdtemp(prefix="site-cartes-archi-dl-")))
            except compte.JetonRefuse:
                compte.oublier_jeton()
                if essai == 2:
                    raise
    finally:
        racine.destroy()


def sans_textures(donnees: dict) -> dict:
    """Maquette blanche à l'import : mêmes volumes, aucune image incorporée (fichier plus léger)."""
    gris = dict(red=0.86, green=0.86, blue=0.84)
    donnees["surfaces"] = [{**{k: v for k, v in m.items() if k != "texture"}, "surfaceColor": gris} for m in donnees["surfaces"]]
    return donnees


def ouvrir_paquet(chemin: Path) -> Path:
    """Retourne le chemin de site.json. Un zip est extrait dans un dossier temporaire neuf."""
    if chemin.is_dir():
        chemin = chemin / "site.json"
    if chemin.suffix.lower() == ".json":
        return chemin.resolve(strict=True)
    if chemin.suffix.lower() != ".zip":
        raise ValueError("Choisir un zip ou un fichier site.json.")
    dossier = Path(tempfile.mkdtemp(prefix="site-cartes-archi-")).resolve()
    with zipfile.ZipFile(chemin) as z:
        for membre in z.infolist():
            cible = (dossier / membre.filename).resolve()
            # Un zip ne doit rien écrire hors de son dossier, et ne contient que des données.
            if dossier not in cible.parents and cible != dossier:
                raise ValueError("Archive refusée : chemin hors du paquet.")
            if not membre.is_dir() and cible.suffix.lower() not in (".json", ".jpg", ".jpeg", ".png", ".txt", ".md"):
                raise ValueError("Archive refusée : fichier inattendu " + membre.filename)
        z.extractall(dossier)
    trouves = sorted(dossier.rglob("site.json"), key=lambda p: len(p.parts))
    if not trouves:
        raise ValueError("Pas de site.json dans l'archive.")
    return trouves[0]


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--port", type=int, default=19723)
    a.add_argument("--host")           # passés par la palette, non utilisés : l'import reste local
    a.add_argument("--token")
    a.add_argument("--paquet", type=Path, help="zip, dossier ou site.json déjà téléchargé")
    a.add_argument("--fichier", action="store_true", help="choisir un fichier au lieu de passer par le compte")
    a.add_argument("--analyse", help="identifiant de l'analyse cartes.archi à importer")
    a.add_argument("--enregistrer-sous", type=Path, help="projet neuf : fichier .pln à créer (sinon une fenêtre le demande)")
    a.add_argument("--sans-textures", action="store_true", help="importer en maquette blanche, sans les photos")
    a.add_argument("--deconnecter", action="store_true", help="oublier le jeton cartes.archi enregistré sur ce poste")
    args, _ = a.parse_known_args()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(SCRIPTS))
    import paquet_site as p
    from site_local import load

    if args.deconnecter:
        import compte
        compte.oublier_jeton()
        print(f"{SCRIPT_NAME} : jeton oublié sur ce poste.")
        return 0
    # Le projet ouvert est contrôlé avant de demander le paquet : un refus arrive tout de suite.
    client = p.AC(args.port)
    info = client.call("GetProjectInfo")
    refus = refus_du_projet(client, info)
    if refus:
        print(f"{SCRIPT_NAME} : {refus}")
        return 1
    if args.paquet:
        chemin = args.paquet
    elif args.fichier:
        chemin = choisir_paquet()
    elif args.analyse:
        chemin = depuis_le_compte(args.analyse)
    else:
        # Lancé depuis Tapir, sans option. Tant que le compte n'est pas ouvert, une seule fenêtre : le zip.
        ouvert = COMPTE_OUVERT or bool(os.environ.get("CARTES_ARCHI_URL"))
        choix = demander_origine() if ouvert else "fichier"
        if choix is None:
            print(f"{SCRIPT_NAME} : arrêt à la première fenêtre, fermée sans choisir d'où vient le site. Rien n'a été modifié.")
            return 1
        chemin = depuis_le_compte(None) if choix == "compte" else choisir_paquet()
    if not chemin:
        print(f"{SCRIPT_NAME} : arrêt au choix du zip, aucun fichier sélectionné. Rien n'a été modifié.")
        return 1
    site = ouvrir_paquet(chemin)
    donnees = load(site)                      # contrôle hors ligne, affiche le bilan du paquet
    if args.sans_textures:
        donnees = sans_textures(donnees)

    if info.get("projectPath") and not info.get("isUntitled"):
        source = Path(info["projectPath"]).resolve()
        horodatage = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        copie = source.with_name(f"{source.stem}-site-{horodatage}.pln")
        print(f"{SCRIPT_NAME} : projet de départ {source.name}, copie à créer {copie.name}")
    else:
        source = None
        copie = args.enregistrer_sous or choisir_destination("Site cartes.archi")
        if not copie:
            print(f"{SCRIPT_NAME} : arrêt au choix de l'emplacement du projet, aucun nom donné. Rien n'a été modifié.")
            return 1
        copie = copie.expanduser().resolve().with_suffix(".pln")
        if copie.exists() or copie.with_suffix(".import.json").exists():
            print(f"{SCRIPT_NAME} : {copie.name} existe déjà à cet endroit. Relancez et choisissez un autre nom. Rien n'a été modifié.")
            return 1
        print(f"{SCRIPT_NAME} : projet neuf, à enregistrer sous {copie.name}")
    p.create(client, donnees, site, source, copie)
    print(f"{SCRIPT_NAME} : terminé. Origine {donnees['origine']} ({donnees['repere']}).")
    print("Sources :", donnees["sources"])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erreur:              # message lisible dans la palette, sans trace technique
        if "Conflit de noms" in str(erreur):
            erreur = ("ce projet contient déjà des calques ou des surfaces de ce site, sans doute d'un import précédent. "
                      "Ouvrez un projet neuf et vide, puis relancez le script. Rien n'a été modifié.")
        if "timed out" in str(erreur):
            erreur = ("Archicad ne répond plus : il attend sans doute votre réponse dans une fenêtre d'information. "
                      "Cliquez sur Continuer, puis relancez le script depuis un projet vide. La copie partielle peut être supprimée.")
        print(f"{SCRIPT_NAME} : arrêt. {erreur}")
        sys.exit(1)
