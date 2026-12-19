"""ANALYSE D'UN APK EXTERNE (lot 82) : l'administrateur donne l'adresse d'un APK déjà publié ailleurs (page de téléchargement d'un éditeur, miroir…),
ShuyahStore le télécharge, l'ANALYSE (module apk.py : paquet, version, autorisations, signature VÉRIFIÉE, empreinte) et applique ses règles de qualité.
Rien n'est enregistré ni publié : c'est une vérification, pas un dépôt.

Limite à dire : le Play Store ne permet pas de télécharger un APK (page web seulement) ; une adresse « play.google.com » est refusée avec ce message.

Sécurité (règle 21) : seul l'administrateur appelle la route ; le serveur va chercher une adresse choisie par un humain, donc on bloque les adresses internes
(boucle locale, réseau privé, lien-local, métadonnées du cloud), on n'accepte que https, on suit au plus 3 redirections en REVÉRIFIANT chaque adresse,
et la taille est plafonnée pendant la lecture. Fonctions PURES testables : `verifier_adresse`, `adresse_interdite`.
"""
from __future__ import annotations

import ipaddress
import socket
from typing import Callable, Optional
from urllib.parse import urlsplit

import httpx

HOTES_MAGASINS = ("play.google.com", "market.android.com")      # pages web : jamais un fichier APK
REDIRECTIONS_MAX = 3
DELAI_S = 60


class AdresseRefusee(Exception):
    """Adresse inacceptable (message clair pour l'administrateur)."""


def adresse_interdite(ip: str) -> bool:
    """Vrai pour toute adresse qui n'est pas une adresse publique (boucle locale, privée, lien-local, multicast, réservée, métadonnées)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return True
    return not a.is_global or a.is_multicast


def verifier_adresse(url: str, resoudre: Optional[Callable[[str], list]] = None) -> str:
    """Contrôle une adresse AVANT de la télécharger ; rend l'adresse nettoyée ou lève AdresseRefusee."""
    url = (url or "").strip()
    morceaux = urlsplit(url)
    if morceaux.scheme != "https":
        raise AdresseRefusee("Seules les adresses https:// sont acceptées.")
    hote = (morceaux.hostname or "").lower()
    if not hote or morceaux.username or morceaux.password:
        raise AdresseRefusee("Adresse invalide.")
    if hote in HOTES_MAGASINS or hote.endswith(".play.google.com"):
        raise AdresseRefusee("Le Play Store ne permet pas de télécharger un APK : donnez l'adresse directe du fichier .apk (site de l'éditeur ou miroir), ou envoyez le fichier lui-même.")
    resoudre = resoudre or (lambda h: [i[4][0] for i in socket.getaddrinfo(h, morceaux.port or 443, type=socket.SOCK_STREAM)])
    try:
        ips = resoudre(hote)
    except OSError as exc:
        raise AdresseRefusee("Adresse introuvable (nom de domaine inconnu).") from exc
    if not ips or any(adresse_interdite(ip) for ip in ips):
        raise AdresseRefusee("Cette adresse pointe vers un réseau interne : refusée.")
    return url


def telecharger(url: str, destination, taille_max: int, resoudre: Optional[Callable[[str], list]] = None, client: Optional[httpx.Client] = None, attendu_zip: bool = True) -> int:
    """Télécharge `url` dans le fichier `destination` (ouvert en écriture binaire) ; rend la taille. Redirections suivies à la main et revérifiées."""
    propre = client is None
    client = client or httpx.Client(timeout=DELAI_S, follow_redirects=False, headers={"User-Agent": "ShuyahStore-verification"})
    try:
        courante = verifier_adresse(url, resoudre)
        for _ in range(REDIRECTIONS_MAX + 1):
            with client.stream("GET", courante) as r:
                if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                    courante = verifier_adresse(str(httpx.URL(courante).join(r.headers["location"])), resoudre)
                    continue
                if r.status_code != 200:
                    raise AdresseRefusee(f"Le site a répondu {r.status_code} : le fichier n'est pas téléchargeable à cette adresse.")
                total = 0
                debut = True
                for bloc in r.iter_bytes(65536):
                    if debut:
                        if attendu_zip and not bloc.startswith(b"PK"):
                            raise AdresseRefusee("Ce n'est pas un fichier APK (ni ZIP) : c'est probablement une page web. Donnez l'adresse directe du fichier .apk.")
                        debut = False
                    total += len(bloc)
                    if total > taille_max:
                        raise AdresseRefusee(f"Fichier trop gros : {taille_max // (1024 * 1024)} Mo au plus.")
                    destination.write(bloc)
                destination.flush()
                return total
        raise AdresseRefusee("Trop de redirections.")
    except httpx.HTTPError as exc:
        raise AdresseRefusee("Téléchargement impossible (le site ne répond pas ou coupe la connexion).") from exc
    finally:
        if propre:
            client.close()
