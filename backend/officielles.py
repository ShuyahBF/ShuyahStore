"""APPLICATIONS OFFICIELLES ET VERDICT « AUTHENTIQUE / FAUSSE COPIE » (lot 84, propriétaire 19/12/2026 : des fausses copies d'applications mobile money
et bancaires vident les comptes au Burkina Faso).

Principe (règle 21 : rien n'est cru sur parole) : une application est identifiée par son NOM DE PAQUET, et son authenticité par la SIGNATURE (empreinte SHA-256 du
certificat). Une fausse copie peut copier le nom et l'icône, jamais la clé de signature de l'éditeur. ShuyahStore garde, pour les applications sensibles, l'empreinte
authentique (liste « applications officielles », tenue par l'administrateur) et la compare à celle de l'APK contrôlé.

Fonctions PURES (aucune base, aucun réseau) : elles se testent sans rien installer (tests/test_officielles.py).
"""
from __future__ import annotations

import re
from typing import Optional
from urllib.parse import parse_qs, urlsplit

import regles_qualite

P = regles_qualite.P
# Droits qu'exploitent presque toujours les logiciels de vol mobile money : lire les SMS (codes de confirmation), piloter l'écran (accessibilité),
# s'afficher par-dessus les autres applications (faux écrans), lire les notifications, devenir administrateur de l'appareil.
DROITS_DE_VOL = {
    P + "READ_SMS": "lire vos SMS (dont les codes de confirmation de paiement)",
    P + "RECEIVE_SMS": "intercepter vos SMS entrants",
    P + "BIND_ACCESSIBILITY_SERVICE": "lire et piloter votre écran (accessibilité)",
    P + "SYSTEM_ALERT_WINDOW": "s'afficher par-dessus les autres applications (faux écrans de saisie)",
    P + "BIND_NOTIFICATION_LISTENER_SERVICE": "lire vos notifications",
    P + "BIND_DEVICE_ADMIN": "devenir administrateur de votre téléphone",
}
EMPREINTE = re.compile(r"^[0-9a-f]{64}$")
PAQUET = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")


def paquet_play_store(url: str) -> Optional[str]:
    """Nom de paquet d'une adresse de page du Play Store (play.google.com/store/apps/details?id=…) ; None si ce n'est pas une telle adresse."""
    try:
        m = urlsplit((url or "").strip())
    except ValueError:
        return None
    if (m.hostname or "").lower() not in ("play.google.com", "market.android.com"):
        return None
    ident = (parse_qs(m.query).get("id") or [""])[0]
    return ident if PAQUET.match(ident) else None


def empreintes_valides(valeurs: list[str]) -> list[str]:
    """Empreintes SHA-256 (64 hexadécimaux) ramenées en minuscules, sans doublon ; ValueError si l'une est fausse ou si la liste est vide."""
    propres = []
    for v in valeurs or []:
        e = re.sub(r"[\s:]", "", str(v)).lower()
        if not EMPREINTE.match(e):
            raise ValueError("Empreinte invalide : 64 caractères hexadécimaux (SHA-256 du certificat).")
        if e not in propres:
            propres.append(e)
    if not propres:
        raise ValueError("Indiquez au moins une empreinte de certificat.")
    return propres


def droits_de_vol(autorisations: list[str]) -> list[str]:
    """Explications (en français) des droits « de vol » demandés par l'APK, dans l'ordre de la liste."""
    demandes = set(autorisations or [])
    return [texte for nom, texte in DROITS_DE_VOL.items() if nom in demandes]


def verdict(paquet: str, certificats: list[str], autorisations: list[str], reference: Optional[dict], debogable: bool = False) -> dict:
    """Verdict en mots simples. `reference` = fiche officielle du paquet (nom, editeur, certificats_sha256) ou None.
    Codes : authentique · fausse_copie · dangereuse · inconnue. Une FAUSSE COPIE l'emporte sur tout ; une application inconnue qui demande au moins
    deux droits « de vol » est jugée DANGEREUSE. Un verdict AUTHENTIQUE ne dépend pas des droits : c'est l'application de l'éditeur, signée par lui."""
    vol = droits_de_vol(autorisations)
    nom = (reference or {}).get("nom") or paquet
    editeur = (reference or {}).get("editeur") or ""
    if reference:
        if set(certificats) & set(reference.get("certificats_sha256") or []):
            return {"verdict": "authentique", "titre": f"Application authentique : {nom}",
                    "explication": f"Ce fichier est bien signé par l'éditeur officiel{f' ({editeur})' if editeur else ''} : ce n'est pas une copie modifiée.",
                    "conseil": "Installez-la depuis le Play Store ou le site officiel de l'éditeur, jamais depuis un lien reçu par message.", "droits_de_vol": vol}
        return {"verdict": "fausse_copie", "titre": f"FAUSSE COPIE de {nom}",
                "explication": f"Ce fichier porte le nom de l'application officielle « {nom} », mais il n'est PAS signé par son éditeur : quelqu'un l'a refabriqué. "
                               "Ces copies servent à voler l'argent mobile money et les informations bancaires.",
                "conseil": "NE L'INSTALLEZ PAS. Si vous l'avez déjà installée : désinstallez-la, changez vos codes secrets et prévenez votre opérateur ou votre banque.",
                "droits_de_vol": vol}
    if len(vol) >= 2:
        return {"verdict": "dangereuse", "titre": "Application dangereuse",
                "explication": "Elle est inconnue de ShuyahStore et demande plusieurs droits que les logiciels de vol d'argent utilisent : " + " ; ".join(vol) + ".",
                "conseil": "Ne l'installez pas, sauf si vous êtes certain de sa provenance.", "droits_de_vol": vol}
    return {"verdict": "inconnue", "titre": "Application inconnue de ShuyahStore",
            "explication": "Nous ne connaissons pas la signature officielle de cette application : nous ne pouvons PAS prouver qu'elle vient de son éditeur."
                           + (" Elle demande : " + " ; ".join(vol) + "." if vol else "")
                           + (" C'est une version de développement (non destinée au public)." if debogable else ""),
            "conseil": "Préférez le Play Store ou le site officiel de l'éditeur. En cas de doute, ne l'installez pas.", "droits_de_vol": vol}


# ---------------------------------------------------------------------------------------------------------------- lot 86 : import depuis le site de l'éditeur
# Beaucoup d'éditeurs publient, sur LEUR site, le fichier public « /.well-known/assetlinks.json » : pour chaque application Android, son nom de paquet et l'empreinte
# SHA-256 de son certificat de signature. C'est une source SÛRE (le site officiel de l'éditeur) qui ne demande d'installer ni de télécharger aucune application.
NOM_DOMAINE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")


def domaine_valide(texte: str) -> str:
    """Nom de domaine propre (sans https://, chemin, port ni espace) ou ValueError. Les adresses IP et « localhost » sont refusées (pas de point + lettres)."""
    t = (texte or "").strip().lower()
    t = re.sub(r"^https?://", "", t).split("/")[0].strip()
    if not NOM_DOMAINE.match(t):
        raise ValueError("Saisissez le site de l'éditeur, par exemple : monsite.bf")
    return t


def lire_assetlinks(contenu) -> list[dict]:
    """Extrait d'un assetlinks.json (déjà décodé) la liste { paquet, certificats_sha256 } des applications Android déclarées ; entrées incorrectes ignorées, jamais d'erreur."""
    trouvees: dict[str, list[str]] = {}
    if not isinstance(contenu, list):
        return []
    for ligne in contenu:
        cible = ligne.get("target") if isinstance(ligne, dict) else None
        if not isinstance(cible, dict) or cible.get("namespace") != "android_app":
            continue
        paquet = str(cible.get("package_name") or "").strip()
        if not PAQUET.match(paquet):
            continue
        for brute in cible.get("sha256_cert_fingerprints") or []:
            try:
                e = empreintes_valides([brute])[0]
            except (ValueError, IndexError, TypeError):
                continue
            if e not in trouvees.setdefault(paquet, []):
                trouvees[paquet].append(e)
    return [{"paquet": p, "certificats_sha256": c} for p, c in sorted(trouvees.items()) if c]
