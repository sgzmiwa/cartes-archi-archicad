"""Client de l'interface cartes.archi pour le script Tapir. Bibliothèque standard seulement.

Contrat suivi : celui du fil « Connecter Archicad au compte cartes.archi » (23/12/2026).
  POST /api/v1/device-codes                 -> 201 {deviceCode, userCode, verificationUrl, interval, expiresIn}
  POST /api/v1/device-tokens {deviceCode}   -> 202 {etat:"en_attente"} | 200 {etat:"autorise", token, expiresAt} | 410 {etat:"expire"}
  GET  /api/v1/analyses?page=N              -> {data:[{id, adresse, commune, codeInsee, parcelles, date}], metadata:{...}}
  POST puis GET /api/v1/analyses/<id>/site-3d -> {analyseId, etat, couverture, sources, telechargement:{url, expireLe}|null, message}
  etat = indisponible | a_demander | en_attente | pret | echec. Lien signé de 15 minutes, téléchargé aussitôt. Authentification : Authorization: Bearer <token>.
Aucun mot de passe ne passe par Archicad : l'utilisateur valide un code dans son navigateur.
"""
import json, os, stat, time, urllib.error, urllib.request
from pathlib import Path

BASE = os.environ.get("CARTES_ARCHI_URL", "https://cartes.archi").rstrip("/")
JETON = Path.home() / ".cartes-archi" / "jeton"       # hors du projet Archicad, lisible par l'utilisateur seul
AGENT = "cartes-archi-tapir/0.2"


class Probleme(Exception):
    pass


class JetonRefuse(Probleme):
    pass


def lire_jeton():
    return JETON.read_text(encoding="utf-8").strip() if JETON.is_file() else None


def enregistrer_jeton(valeur: str) -> None:
    JETON.parent.mkdir(mode=0o700, exist_ok=True)
    JETON.write_text(valeur.strip(), encoding="utf-8")
    JETON.chmod(stat.S_IRUSR | stat.S_IWUSR)


def oublier_jeton() -> None:
    JETON.unlink(missing_ok=True)


def appel(methode: str, chemin: str, jeton=None, corps=None, codes_ok=(200, 201, 202)):
    """Retourne (code HTTP, JSON). Les codes attendus hors 2xx (410) sont rendus, pas levés."""
    if not BASE.startswith("https://"):
        raise Probleme("Adresse cartes.archi refusée : https obligatoire.")
    entetes = {"Accept": "application/json", "User-Agent": AGENT}
    if jeton:
        entetes["Authorization"] = "Bearer " + jeton
    donnees = None
    if corps is not None or methode == "POST":
        donnees = json.dumps(corps or {}).encode()
        entetes["Content-Type"] = "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(BASE + chemin, data=donnees, method=methode, headers=entetes), timeout=60) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise JetonRefuse("Connexion expirée ou révoquée.") from None
        if e.code == 410:
            return 410, {"etat": "expire"}
        if e.code == 404:
            raise Probleme("cartes.archi ne propose pas encore cette fonction, ou l'analyse n'est pas sur ce compte.") from None
        if e.code == 429:
            raise Probleme("Trop de requêtes, réessayez dans une minute.") from None
        raise Probleme(f"cartes.archi a répondu {e.code}.") from None
    except urllib.error.URLError as e:
        raise Probleme(f"cartes.archi injoignable ({e.reason}).") from None


def connecter(afficher_code, ouvrir=None) -> str:
    """Connexion par code : affiche le code, ouvre la page de validation, attend l'accord, garde le jeton."""
    _, d = appel("POST", "/api/v1/device-codes")
    url = d["verificationUrl"]
    if not url.startswith(BASE + "/"):
        raise Probleme("Adresse de validation inattendue, connexion abandonnée.")
    afficher_code(d["userCode"], url)
    if ouvrir:
        ouvrir(url)
    fin = time.time() + int(d.get("expiresIn", 600))
    pas = max(2, int(d.get("interval", 5)))
    while time.time() < fin:
        time.sleep(pas)
        code, r = appel("POST", "/api/v1/device-tokens", corps={"deviceCode": d["deviceCode"]})
        if r.get("etat") == "autorise":
            enregistrer_jeton(r["token"])
            return r["token"]
        if code == 410 or r.get("etat") == "expire":
            break
    raise Probleme("Code de connexion expiré. Relancez le script.")


def analyses(jeton: str, page: int = 1):
    return appel("GET", f"/api/v1/analyses?page={int(page)}", jeton)[1].get("data", [])


def libelle(a: dict) -> str:
    parcelles = ", ".join(a.get("parcelles") or [])
    return f"{a.get('adresse') or a.get('id')} · {a.get('commune', '')} · {parcelles} ({str(a.get('date', ''))[:10]})"


def paquet(jeton: str, analyse: str, dossier: Path, attente_s: int = 300, suivi=print) -> Path:
    """Demande le site 3D d'une analyse, attend qu'il soit prêt, télécharge le zip dans `dossier`."""
    _, etat = appel("POST", f"/api/v1/analyses/{analyse}/site-3d", jeton)
    fin = time.time() + attente_s
    while etat.get("etat") != "pret":
        if etat.get("etat") == "indisponible":
            raise Probleme("Le site 3D n'est pas disponible pour cette analyse. " + str(etat.get("message") or ""))
        if etat.get("etat") == "echec":
            raise Probleme("Le calcul du site 3D a échoué. " + str(etat.get("message") or ""))
        if time.time() > fin:
            raise Probleme("Le site 3D n'est pas encore prêt. Relancez le script dans quelques minutes.")
        if etat.get("etat") == "a_demander":          # rien n'est lancé : on redemande le calcul
            _, etat = appel("POST", f"/api/v1/analyses/{analyse}/site-3d", jeton)
            continue
        suivi("Calcul du site 3D en cours...")
        time.sleep(5)
        _, etat = appel("GET", f"/api/v1/analyses/{analyse}/site-3d", jeton)
    url = (etat.get("telechargement") or {}).get("url", "")
    if not url.startswith("https://"):
        raise Probleme("Lien de téléchargement refusé : https obligatoire.")
    cible = dossier / "site-3d.zip"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=300) as r:
        cible.write_bytes(r.read())
    suivi("Couverture : " + str(etat.get("couverture")) + " · sources : " + " ; ".join(etat.get("sources") or []))
    return cible
