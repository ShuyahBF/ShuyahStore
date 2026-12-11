"""ASSISTANT DE LA PAGE FACEBOOK ShuyahStore (Messenger + commentaires) — logique pure et appels à Meta / à l'IA.

Choix du propriétaire (10/12/2026, « option 3 ») : un assistant qui répond EN TEMPS RÉEL aux messages privés (Messenger) et aux
commentaires de la Page ShuyahStore, au nom de la Page.

Pour un développeur WinDev :
  - Meta appelle notre serveur (un « webhook », comme un événement déclenché à distance) à chaque message ou commentaire ;
  - on vérifie que l'appel vient bien de Meta (signature HMAC avec le SECRET de l'application) ;
  - l'IA rédige une réponse courte À PARTIR D'UNE FICHE DE CONNAISSANCES FIXE (elle n'invente rien sur ShuyahStore) ;
  - selon le MODE choisi dans l'administration : « arret » (rien), « brouillon » (la réponse attend la validation de l'administrateur),
    « auto » (la réponse part tout de suite) ;
  - dès qu'une personne a besoin d'un humain (plainte, paiement, partenariat, question sans réponse dans la fiche), l'équipe est prévenue
    sur WhatsApp et la personne est orientée vers Liluvine et le formulaire.

Ce module ne lève JAMAIS d'exception vers l'appelant pour un appel réseau : il rend des dictionnaires { ok, erreur, ... }.
Les jetons et le secret ne sont jamais journalisés ; le texte des messages non plus (seulement leur longueur).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import time
from typing import Optional

import httpx

from config import get_settings

log = logging.getLogger("shuyahstore.messenger")

MODES = ("arret", "brouillon", "auto")
CATEGORIES = ("question", "prospect", "humain", "spam", "remerciement", "autre")
LONGUEUR_REPONSE_MAX = 900            # caractères envoyés au plus (Messenger accepte 2000)
DELAI_META_S = 15

# Transport HTTP de remplacement : None en production ; les tests y placent un httpx.MockTransport (aucun appel réseau réel)
_transport: Optional[httpx.AsyncBaseTransport] = None
# Jeton de la Page, déduit du jeton de l'utilisateur système et gardé en mémoire 1 heure (moment, jeton)
_cache_jeton_page: dict = {}

LIEN_FORMULAIRE = {"fr": "https://shuyahstore.store/interesse?src=messenger", "en": "https://shuyahstore.store/en/interested?src=messenger"}
LIEN_APK = "https://shuyahstore.store/app/com.shuyah.store"
LILUVINE = "https://wa.me/22625658165"

# Fiche de connaissances : SEULE source de l'IA. À mettre à jour quand ShuyahStore change.
FICHE = f"""ShuyahStore — le magasin d'applications Android africain (Burkina Faso). Site : https://shuyahstore.store
- Des applications faites en Afrique, VÉRIFIÉES : chaque application est signée par son développeur ; ShuyahStore contrôle la signature et
  l'intégrité du fichier, et un administrateur valide chaque version avant publication.
- Avant de télécharger, on voit la signature, les autorisations expliquées en clair et la taille du fichier.
- « Vérifier un fichier » : un APK reçu par WhatsApp, Bluetooth ou clé USB peut être contrôlé sur le site (le fichier ne quitte pas le téléphone).
- Télécharger, installer et consulter le catalogue ne demandent AUCUN compte. Gratuit. Aucune commission pour les développeurs.
- L'application ShuyahStore pèse moins d'1 Mo, fonctionne sur Android 7.0 ou plus, signale les mises à jour, se verrouille par empreinte.
- Téléchargement de l'APK : {LIEN_APK} (toujours la dernière version). Android demande d'autoriser l'installation depuis cette source.
- iPhone : NON disponible (Android uniquement).
- Développeurs : créer un compte sur le site (e-mail + numéro WhatsApp vérifiés, CNIB pour les résidents), puis déposer l'APK signé avec
  sa clé permanente ; chaque version est vérifiée avant publication. Une clé de signature peut être créée dans l'Espace développeur.
- Une dizaine d'applications déjà disponibles : paiements (auRor), santé (Dialyse), hôtellerie, caisse, réseau (Sonde Réseau), sécurité (Vigie)…
- Contact humain : Liluvine sur WhatsApp, +226 25 65 81 65 ({LILUVINE}).
- Formulaire « Je suis intéressé(e) » : {LIEN_FORMULAIRE['fr']} (anglais : {LIEN_FORMULAIRE['en']}).
"""

CONSIGNE = """Tu es l'assistant automatique de la Page Facebook ShuyahStore. Tu réponds à UN message privé ou commentaire.
Règles ABSOLUES :
1. Réponds UNIQUEMENT avec les informations de la FICHE. Si la réponse n'y est pas, ne devine pas : dis qu'un membre de l'équipe va
   répondre et oriente vers Liluvine sur WhatsApp, et mets "besoin_humain" à true.
2. Réponds dans la langue de la personne (français ou anglais ; une autre langue → français). Ton chaleureux, simple, 1 à 4 phrases.
3. Plainte, problème de paiement, litige, partenariat, presse, données personnelles, demande de rappel → "besoin_humain": true.
4. Ne promets jamais de date, de prix, de fonction ou de partenariat absents de la FICHE. Ne demande jamais de mot de passe ni de code.
5. Insulte, arnaque, lien suspect, publicité pour autre chose → catégorie "spam" et "reponse" vide.
6. Un simple merci, emoji ou « 👍 » → catégorie "remerciement", réponse très courte ou vide pour un commentaire.
7. Commentaire PUBLIC : reste bref, sans donnée personnelle ; invite en message privé ou vers le formulaire si besoin.
8. Si la personne veut installer ou en savoir plus, donne le lien de l'APK et/ou le formulaire (catégorie "prospect").
Réponds STRICTEMENT par un objet JSON, sans texte autour :
{"langue": "fr"|"en", "categorie": "question"|"prospect"|"humain"|"spam"|"remerciement"|"autre", "besoin_humain": true|false, "reponse": "…"}"""


# ------------------------------------------------------------------ configuration

def mode_par_defaut() -> str:
    m = (get_settings().messenger_mode or "brouillon").strip().lower()
    return m if m in MODES else "brouillon"


def etat_configuration() -> dict:
    """Ce qui est saisi dans Render (jamais les valeurs) : sert à l'écran d'administration."""
    s = get_settings()
    return {"secret_application": bool(s.meta_app_secret.strip()), "jeton_verification": bool(s.meta_verify_token.strip()),
            "page_id": s.meta_page_id.strip(), "jeton": bool(s.meta_page_token.strip() or s.meta_system_token.strip()),
            "ia": bool(s.anthropic_api_key.strip()), "version_graph": s.meta_graph_version}


# ------------------------------------------------------------------ signature et lecture des événements

def signature_valide(corps_brut: bytes, entete: str) -> bool:
    """Meta signe le corps avec le SECRET de l'application : en-tête « X-Hub-Signature-256: sha256=<hex> ». Comparaison à temps constant."""
    secret = get_settings().meta_app_secret.strip()
    if not secret or not entete or not entete.startswith("sha256="):
        return False
    attendu = hmac.new(secret.encode("utf-8"), corps_brut, hashlib.sha256).hexdigest()
    return hmac.compare_digest(attendu, entete.split("=", 1)[1].strip())


def extraire_evenements(charge: dict, page_id: str) -> list[dict]:
    """Transforme l'envoi de Meta en une liste simple d'événements à traiter :
    { type: "message"|"commentaire", id (unique), auteur (identifiant Meta), texte, cible (où répondre), moment }.
    Ignore : nos propres messages (« echo »), les accusés de lecture, les commentaires de la Page elle-même, les suppressions."""
    sortie: list[dict] = []
    if not isinstance(charge, dict) or charge.get("object") != "page":
        return sortie
    for entree in charge.get("entry") or []:
        # SÉPARATION DES PAGES (propriétaire, 10/12/2026 : « interférence entre Liluvine / SAWALI et ShuyahStore ? ») :
        # l'application Meta peut être abonnée à PLUSIEURS Pages (SAWALI, clients…). Seuls les événements de la Page
        # ShuyahStore sont traités ici ; ceux des autres Pages sont ignorés (jamais de réponse IA ShuyahStore chez eux).
        id_page = str(entree.get("id") or "")                    # Meta indique toujours la Page concernée dans « id »
        if page_id and id_page and id_page != page_id:
            continue
        # Messages privés (Messenger)
        for m in entree.get("messaging") or []:
            msg = m.get("message") or {}
            if not msg or msg.get("is_echo") or not msg.get("mid"):
                continue
            texte = (msg.get("text") or "").strip()
            if not texte and msg.get("attachments"):
                texte = "[pièce jointe]"
            auteur = str((m.get("sender") or {}).get("id") or "")
            if not texte or not auteur or auteur == page_id:
                continue
            sortie.append({"type": "message", "id": msg["mid"], "auteur": auteur, "texte": texte[:2000], "cible": auteur,
                           "moment": m.get("timestamp")})
        # Commentaires publics (champ « feed »)
        for c in entree.get("changes") or []:
            v = c.get("value") or {}
            if c.get("field") != "feed" or v.get("item") != "comment" or v.get("verb") != "add":
                continue
            auteur = str((v.get("from") or {}).get("id") or "")
            texte = (v.get("message") or "").strip()
            if not v.get("comment_id") or not texte or auteur == page_id:
                continue
            sortie.append({"type": "commentaire", "id": v["comment_id"], "auteur": auteur, "nom": (v.get("from") or {}).get("name", ""),
                           "texte": texte[:2000], "cible": v["comment_id"], "publication": v.get("post_id"), "moment": v.get("created_time")})
    return sortie


# ------------------------------------------------------------------ rédaction de la réponse

def detecter_langue(texte: str) -> str:
    """Repli sans IA : anglais si quelques mots anglais courants, sinon français."""
    mots = set(re.findall(r"[a-z']+", texte.lower()))
    return "en" if len(mots & {"hello", "hi", "how", "what", "the", "is", "can", "i", "my", "app", "download", "please", "thanks", "you", "where"}) >= 2 else "fr"


def reponse_de_repli(texte: str, type_: str, raison: str = "") -> dict:
    """Sans clé d'IA (ou si l'IA échoue) : réponse fixe qui oriente vers le formulaire et Liluvine, et demande un humain.
    Lot 81 : `raison` dit POURQUOI l'IA n'a pas répondu (affichée dans l'administration et journalisée)."""
    langue = detecter_langue(texte)
    if langue == "en":
        rep = (f"Thanks for your message! 🛡️ ShuyahStore is the African Android app store: apps checked before you install them. "
               f"Download: {LIEN_APK} · Questions: Liluvine on WhatsApp {LILUVINE}")
    else:
        rep = (f"Merci pour votre message ! 🛡️ ShuyahStore est le magasin d'applications Android africain : des applis vérifiées avant installation. "
               f"Téléchargement : {LIEN_APK} · Une question : Liluvine sur WhatsApp {LILUVINE}")
    if type_ == "commentaire":
        rep = rep.split(" · ")[0] + (" 👉 " + LIEN_FORMULAIRE[langue])
    if raison:
        log.warning("IA Messenger : réponse de secours (%s)", raison)
    return {"langue": langue, "categorie": "autre", "besoin_humain": True, "reponse": rep, "source": "repli", "raison": raison}


def lire_json_ia(texte: str) -> Optional[dict]:
    """Extrait l'objet JSON de la réponse de l'IA et le CONTRÔLE (catégorie connue, texte borné). Rien n'est cru sur parole."""
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut < 0 or fin <= debut:
        return None
    try:
        # Lot 81 — strict=False : accepte les retours à la ligne écrits tels quels dans la réponse de l'IA
        # (avant : JSON refusé en silence, et la personne recevait la réponse de secours au lieu de la vraie réponse)
        d = json.loads(texte[debut:fin + 1], strict=False)
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    categorie = d.get("categorie") if d.get("categorie") in CATEGORIES else "autre"
    reponse = str(d.get("reponse") or "").strip()[:LONGUEUR_REPONSE_MAX]
    langue = "en" if d.get("langue") == "en" else "fr"
    besoin = bool(d.get("besoin_humain")) or categorie == "humain"
    return {"langue": langue, "categorie": categorie, "besoin_humain": besoin, "reponse": "" if categorie == "spam" else reponse, "source": "ia"}


async def rediger(evenement: dict, historique: list[dict]) -> dict:
    """Fait rédiger la réponse par l'IA (fiche de connaissances + quelques messages précédents). Repli fixe si l'IA est absente ou échoue."""
    s = get_settings()
    if not s.anthropic_api_key.strip():
        return reponse_de_repli(evenement["texte"], evenement["type"], "clé d'IA absente (ANTHROPIC_API_KEY)")
    contexte = "\n".join(f"- {'Page' if h.get('de_la_page') else 'Personne'} : {h['texte'][:300]}" for h in historique[-6:])
    demande = (f"FICHE :\n{FICHE}\nTYPE : {'commentaire public' if evenement['type'] == 'commentaire' else 'message privé Messenger'}\n"
               f"ÉCHANGES PRÉCÉDENTS :\n{contexte or '(aucun)'}\nNOUVEAU TEXTE DE LA PERSONNE :\n{evenement['texte']}")
    corps = {"model": s.messenger_modele, "max_tokens": 600, "system": CONSIGNE, "messages": [{"role": "user", "content": demande}]}
    try:
        async with httpx.AsyncClient(timeout=30, transport=_transport) as c:
            r = await c.post("https://api.anthropic.com/v1/messages", json=corps,
                             headers={"x-api-key": s.anthropic_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        if r.status_code != 200:
            # Lot 81 — type d'erreur de l'API (ex. not_found_error pour un modèle inconnu), jamais la clé
            try:
                type_erreur = (r.json().get("error") or {}).get("type") or ""
            except ValueError:
                type_erreur = ""
            return reponse_de_repli(evenement["texte"], evenement["type"], f"IA : erreur {r.status_code} {type_erreur}".strip())
        texte = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
        return lire_json_ia(texte) or reponse_de_repli(evenement["texte"], evenement["type"], "réponse de l'IA illisible (JSON attendu)")
    except Exception as e:   # réseau, délai, JSON : jamais d'exception vers l'appelant
        return reponse_de_repli(evenement["texte"], evenement["type"], f"IA injoignable ({type(e).__name__})")


# ------------------------------------------------------------------ appels à l'API Graph de Meta

def _graph(chemin: str) -> str:
    return f"https://graph.facebook.com/{get_settings().meta_graph_version}/{chemin.lstrip('/')}"


async def jeton_page() -> Optional[str]:
    """Jeton de la Page : META_PAGE_TOKEN s'il est saisi, sinon déduit du jeton de l'utilisateur système (gardé 1 heure en mémoire)."""
    s = get_settings()
    if s.meta_page_token.strip():
        return s.meta_page_token.strip()
    if not (s.meta_system_token.strip() and s.meta_page_id.strip()):
        return None
    moment, jeton = _cache_jeton_page.get("v", (0.0, None))
    if jeton and time.monotonic() - moment < 3600:
        return jeton
    try:
        async with httpx.AsyncClient(timeout=DELAI_META_S, transport=_transport) as c:
            r = await c.get(_graph(s.meta_page_id.strip()), params={"fields": "access_token", "access_token": s.meta_system_token.strip()})
        jeton = r.json().get("access_token") if r.status_code == 200 else None
    except Exception as e:
        log.warning("Jeton de la Page illisible : %s", type(e).__name__)
        jeton = None
    if jeton:
        _cache_jeton_page["v"] = (time.monotonic(), jeton)
    return jeton


def _erreur_meta(r: httpx.Response) -> str:
    """Message d'erreur lisible de Meta (sans jamais recopier un jeton)."""
    try:
        e = r.json().get("error") or {}
        return f"Meta {r.status_code} : {e.get('message', '')[:200]} (code {e.get('code')})"
    except ValueError:
        return f"Meta {r.status_code}"


async def envoyer(evenement: dict, texte: str) -> dict:
    """Envoie la réponse : message privé (Send API, type RESPONSE : dans les 24 h suivant le message de la personne)
    ou réponse publique sous le commentaire. Rend { ok, erreur?, id? }."""
    jeton = await jeton_page()
    if not jeton:
        return {"ok": False, "erreur": "Jeton de la Page absent (META_SYSTEM_TOKEN et META_PAGE_ID, ou META_PAGE_TOKEN)"}
    texte = texte.strip()[:LONGUEUR_REPONSE_MAX]
    if not texte:
        return {"ok": False, "erreur": "Réponse vide"}
    try:
        async with httpx.AsyncClient(timeout=DELAI_META_S, transport=_transport) as c:
            if evenement["type"] == "message":
                r = await c.post(_graph("me/messages"), params={"access_token": jeton},
                                 json={"recipient": {"id": evenement["cible"]}, "messaging_type": "RESPONSE", "message": {"text": texte}})
            else:
                r = await c.post(_graph(f"{evenement['cible']}/comments"), params={"access_token": jeton}, data={"message": texte})
        if r.status_code != 200:
            return {"ok": False, "erreur": _erreur_meta(r)}
        d = r.json()
        return {"ok": True, "id": d.get("message_id") or d.get("id")}
    except Exception as e:
        return {"ok": False, "erreur": f"Meta injoignable ({type(e).__name__})"}


async def masquer_commentaire(comment_id: str) -> dict:
    """Masque un commentaire indésirable (il reste visible pour son auteur et ses amis : rien n'est supprimé)."""
    jeton = await jeton_page()
    if not jeton:
        return {"ok": False, "erreur": "Jeton de la Page absent"}
    try:
        async with httpx.AsyncClient(timeout=DELAI_META_S, transport=_transport) as c:
            r = await c.post(_graph(comment_id), params={"access_token": jeton}, data={"is_hidden": "true"})
        return {"ok": r.status_code == 200, "erreur": None if r.status_code == 200 else _erreur_meta(r)}
    except Exception as e:
        return {"ok": False, "erreur": f"Meta injoignable ({type(e).__name__})"}


# ------------------------------------------------------------------ diagnostic et abonnement de la Page (lot 66)

PERMISSIONS_UTILES = ("pages_messaging", "pages_manage_metadata", "pages_read_engagement", "pages_read_user_content", "pages_manage_engagement",
                      "pages_show_list", "ads_management", "ads_read", "business_management")
CHAMPS_ABONNES = ("messages", "feed")


async def diagnostic() -> dict:
    """Contrôle la liaison avec Meta SANS jamais rendre un jeton : validité et expiration du jeton système, autorisations accordées,
    accès à la Page (son jeton se déduit-il ?), abonnement de la Page à l'application (champs messages et feed).
    Rend une liste d'étapes { nom, ok, detail }."""
    s = get_settings()
    etapes: list[dict] = []
    jeton_systeme = s.meta_system_token.strip()
    if not jeton_systeme:
        return {"ok": False, "etapes": [{"nom": "Jeton système", "ok": False, "detail": "META_SYSTEM_TOKEN absent dans Render"}]}
    try:
        async with httpx.AsyncClient(timeout=DELAI_META_S, transport=_transport) as c:
            # 1. Le jeton se décrit lui-même : valide ? expiration ? autorisations ?
            r = await c.get(_graph("debug_token"), params={"input_token": jeton_systeme, "access_token": jeton_systeme})
            d = (r.json().get("data") or {}) if r.status_code == 200 else {}
            if r.status_code != 200 or not d.get("is_valid"):
                etapes.append({"nom": "Jeton système", "ok": False, "detail": _erreur_meta(r) if r.status_code != 200 else "Jeton invalide ou expiré"})
                return {"ok": False, "etapes": etapes}
            expire = d.get("expires_at") or 0
            jours = int((expire - time.time()) / 86400) if expire else None
            etapes.append({"nom": "Jeton système", "ok": True,
                           "detail": "valide, sans expiration" if not expire else f"valide, expire dans {jours} jour(s)", "expire_dans_jours": jours})
            accordees = set(d.get("scopes") or [])
            manquantes = [p for p in PERMISSIONS_UTILES if p not in accordees]
            etapes.append({"nom": "Autorisations", "ok": not [p for p in manquantes if p.startswith("pages_")],
                           "detail": "toutes accordées" if not manquantes else "manquantes : " + ", ".join(manquantes)})
            # 2. Accès à la Page : nom + jeton de la Page (jamais renvoyé)
            r = await c.get(_graph(s.meta_page_id.strip()), params={"fields": "name,access_token", "access_token": jeton_systeme})
            page = r.json() if r.status_code == 200 else {}
            jeton = page.get("access_token")
            etapes.append({"nom": "Page", "ok": bool(jeton), "detail": f"« {page.get('name', '?')} » accessible" if jeton else _erreur_meta(r)})
            if not jeton:
                return {"ok": False, "etapes": etapes}
            _cache_jeton_page["v"] = (time.monotonic(), jeton)
            # 3. La Page est-elle abonnée à l'application, avec les bons champs ?
            r = await c.get(_graph(f"{s.meta_page_id.strip()}/subscribed_apps"), params={"access_token": jeton})
            apps = (r.json().get("data") or []) if r.status_code == 200 else []
            champs = set()
            for a in apps:
                champs.update(a.get("subscribed_fields") or [])
            manque = [f for f in CHAMPS_ABONNES if f not in champs]
            etapes.append({"nom": "Abonnement de la Page", "ok": r.status_code == 200 and not manque,
                           "detail": _erreur_meta(r) if r.status_code != 200 else ("messages et commentaires reçus" if not manque else "à faire : " + ", ".join(manque))})
    except Exception as e:
        etapes.append({"nom": "Meta", "ok": False, "detail": f"Meta injoignable ({type(e).__name__})"})
    return {"ok": all(e["ok"] for e in etapes), "etapes": etapes}


async def abonner_page() -> dict:
    """Abonne la Page ShuyahStore à l'application pour les champs « messages » et « feed » (équivaut à l'étape faite dans Meta)."""
    jeton = await jeton_page()
    if not jeton:
        return {"ok": False, "erreur": "Jeton de la Page indisponible"}
    try:
        async with httpx.AsyncClient(timeout=DELAI_META_S, transport=_transport) as c:
            r = await c.post(_graph(f"{get_settings().meta_page_id.strip()}/subscribed_apps"), params={"access_token": jeton},
                             data={"subscribed_fields": ",".join(CHAMPS_ABONNES)})
        return {"ok": r.status_code == 200 and bool(r.json().get("success")), "erreur": None if r.status_code == 200 else _erreur_meta(r)}
    except Exception as e:
        return {"ok": False, "erreur": f"Meta injoignable ({type(e).__name__})"}
