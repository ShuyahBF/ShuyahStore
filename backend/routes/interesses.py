"""PERSONNES INTÉRESSÉES par ShuyahStore (formulaire du site, propriétaire 10/12/2026).

But : recueillir de VRAIS prospects hors de Facebook (les clics « J'aime » ou « Voir plus » d'une publicité ne prouvent aucun intérêt).
Seule une personne qui remplit ce formulaire, sur shuyahstore.store, est comptée.

Pour un développeur WinDev :
  - c'est un formulaire public « fiche + bouton Envoyer » qui écrit UN enregistrement dans la collection `interesses` (clé unique : le numéro WhatsApp) ;
  - l'administrateur a une table triable de ces fiches, change leur état (nouveau → contacté → installé / sans suite), les supprime et les exporte en CSV.

Champs reçus : prénom, numéro WhatsApp, pays, ville (facultative), intérêt (installer / publier / partenaire), langue (fr / en),
consentement (case obligatoire), source (d'où vient la personne : « facebook », « whatsapp »… lue dans l'adresse de la page).

Protections :
  - champ piège `site_web`, invisible pour un humain : s'il est rempli, c'est un robot → on répond « merci » sans rien enregistrer ;
  - au plus 5 envois par heure et par adresse IP (en plus de la limite générale par minute) ;
  - un même numéro n'est enregistré qu'UNE fois (index unique) ; un 2e envoi met seulement à jour la date et l'intérêt, sans nouveau message ;
  - la réponse est la même que le numéro soit nouveau ou déjà connu (on ne révèle pas qui s'est déjà inscrit) ;
  - l'adresse IP n'est jamais gardée en clair : seulement une empreinte (HMAC) ;
  - fiches effacées automatiquement après 2 ans (index TTL), ou à la demande (bouton « Supprimer » de l'administration).

Messages WhatsApp (par Liluvine, la Transmission WA Universelle de SAWALI ; rien n'est bloqué si elle n'est pas configurée) :
  - à la personne : un message de bienvenue, dans SA langue, avec le lien de téléchargement (elle a coché le consentement) ;
  - à l'équipe : une alerte « nouvelle personne intéressée » aux numéros de la variable `INTERESSES_ALERTE_WHATSAPP` (vide = pas d'alerte).
Les deux envois partent APRÈS la réponse (tâche de fond) : le visiteur n'attend jamais WhatsApp.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import hmac
import io
import logging
import re
import uuid
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from pydantic import BaseModel, Field

import liluvine_wa
from config import get_settings
from db import SANS_ID, db
from limiteur import Limiteur, limiter_appels_publics
from outils import adresse_ip, iso, maintenant
from securite import require_admin

log = logging.getLogger("shuyahstore.interesses")

router = APIRouter(tags=["Personnes intéressées"])

ENVOIS_PAR_HEURE = 5                                  # envois du formulaire par heure et par adresse IP
limiteur_formulaire = Limiteur(ENVOIS_PAR_HEURE, 3600)
CONSENTEMENT_VERSION = "2026-12-10"                   # version du texte de la case à cocher (à changer si le texte change)
DUREE_CONSERVATION = timedelta(days=730)              # 2 ans, puis effacement automatique
INTERETS = ("installer", "publier", "partenaire")
ETATS = ("nouveau", "contacte", "installe", "sans_suite")

# Libellés lisibles (export CSV et alerte à l'équipe)
LIBELLE_INTERET = {"installer": "Installer ShuyahStore", "publier": "Publier son application", "partenaire": "Devenir partenaire"}
LIBELLE_ETAT = {"nouveau": "Nouveau", "contacte": "Contacté", "installe": "A installé", "sans_suite": "Sans suite"}


class Inscription(BaseModel):
    """Ce que le formulaire envoie. Les longueurs sont bornées : rien d'énorme n'entre en base."""
    prenom: str = Field(min_length=1, max_length=60)
    whatsapp: str = Field(min_length=6, max_length=30)
    pays: str = Field(min_length=2, max_length=60)
    ville: str = Field("", max_length=60)
    interet: Literal["installer", "publier", "partenaire"]
    langue: Literal["fr", "en"] = "fr"
    consentement: bool
    source: str = Field("", max_length=40)
    site_web: str = Field("", max_length=200)          # champ PIÈGE : toujours vide pour un humain


class ChangementEtat(BaseModel):
    etat: Literal["nouveau", "contacte", "installe", "sans_suite"]


def nettoyer(texte: str) -> str:
    """Retire les caractères de contrôle et les espaces en trop (un prénom n'a pas de saut de ligne)."""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", texte or "")).strip()


def source_propre(source: str) -> str:
    """Source réduite à des lettres, chiffres, « - » et « _ » (ex. « facebook », « whatsapp-statut ») ; sinon « direct »."""
    s = re.sub(r"[^a-z0-9_-]", "", (source or "").lower())[:40]
    return s or "direct"


def empreinte_ip(ip: str) -> str:
    """Empreinte de l'adresse IP (HMAC avec la clé du serveur) : permet de repérer des abus sans garder l'adresse elle-même."""
    cle = get_settings().jwt_secret.encode("utf-8")
    return hmac.new(cle, f"interesses:{ip}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]


def lien_application() -> str:
    """Page de l'application ShuyahStore (toujours la dernière version de l'APK)."""
    s = get_settings()
    return f"{s.frontend_origins[0].rstrip('/')}/app/{s.paquet_boutique}"


def message_bienvenue(prenom: str, langue: str, interet: str) -> str:
    """Message envoyé à la personne, dans sa langue. Court, avec le lien de téléchargement."""
    lien = lien_application()
    if langue == "en":
        suite = ("To publish your app, create a developer account on the site, then submit your APK: it is checked before going live."
                 if interet == "publier" else "Download it here (under 1 MB, no account needed):")
        return (f"Hello {prenom}, thank you for your interest in ShuyahStore, the African Android app store. 🛡️\n\n{suite}\n📲 {lien}\n\n"
                "Any questions? Just reply to this message. Reply STOP to stop receiving messages.")
    suite = ("Pour publier votre application, créez un compte développeur sur le site puis déposez votre APK : il est vérifié avant publication."
             if interet == "publier" else "Téléchargez-le ici (moins d'1 Mo, sans compte) :")
    return (f"Bonjour {prenom}, merci de votre intérêt pour ShuyahStore, le magasin d'applications Android africain. 🛡️\n\n{suite}\n📲 {lien}\n\n"
            "Une question ? Répondez simplement à ce message. Répondez STOP pour ne plus recevoir de messages.")


def message_alerte(fiche: dict) -> str:
    """Alerte pour l'équipe : qui, d'où, pour quoi. Numéro complet (l'équipe doit pouvoir rappeler)."""
    lieu = ", ".join(x for x in (fiche.get("ville"), fiche.get("pays")) if x)
    return (f"🆕 Nouvelle personne intéressée par ShuyahStore\n"
            f"• {fiche['prenom']} — {fiche['whatsapp']}\n• {lieu}\n• {LIBELLE_INTERET[fiche['interet']]}\n"
            f"• Langue : {fiche['langue'].upper()} · Source : {fiche['source']}")


def numeros_alerte() -> list[str]:
    """Numéros de l'équipe à prévenir (variable INTERESSES_ALERTE_WHATSAPP, séparés par des virgules), normalisés."""
    brut = get_settings().interesses_alerte_whatsapp or ""
    return [n for n in (liluvine_wa.normaliser_numero(x) for x in brut.split(",") if x.strip()) if n]


async def prevenir(fiche: dict) -> None:
    """Tâche de fond : bienvenue à la personne + alerte à l'équipe. Ne lève jamais d'erreur (liluvine_wa non plus)."""
    if not liluvine_wa.configure():
        return
    r = await liluvine_wa.envoyer_whatsapp(fiche["whatsapp"], message_bienvenue(fiche["prenom"], fiche["langue"], fiche["interet"]))
    await db.interesses.update_one({"id": fiche["id"]}, {"$set": {"bienvenue": {"ok": bool(r.get("ok")), "le": iso(), "erreur": r.get("erreur")}}})
    for numero in numeros_alerte():
        alerte = await liluvine_wa.envoyer_whatsapp(numero, message_alerte(fiche))
        if not alerte.get("ok"):
            log.warning("Alerte « personne intéressée » non remise : %s", alerte.get("erreur"))


# ------------------------------------------------------------------ formulaire public

@router.post("/interesses", status_code=status.HTTP_201_CREATED, dependencies=[Depends(limiter_appels_publics)])
async def s_inscrire(data: Inscription, request: Request, taches: BackgroundTasks):
    """Enregistre une personne intéressée. Réponse identique pour un nouveau numéro ou un numéro déjà connu."""
    reponse = {"ok": True, "lien": lien_application()}
    # 1. Robot : le champ piège est rempli → on fait semblant d'accepter, sans rien écrire ni envoyer
    if data.site_web.strip():
        return reponse
    # 2. Consentement obligatoire (la case est aussi exigée par la page, mais on ne fait jamais confiance au navigateur)
    if not data.consentement:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "Cochez la case d'accord pour être recontacté" if data.langue == "fr" else "Please tick the consent box")
    # 3. Numéro WhatsApp au format international
    numero = liluvine_wa.normaliser_numero(data.whatsapp)
    if not numero:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "Numéro WhatsApp invalide (ex. +226 70 12 34 56)" if data.langue == "fr" else "Invalid WhatsApp number (e.g. +226 70 12 34 56)")
    prenom, pays = nettoyer(data.prenom), nettoyer(data.pays)
    if not prenom or len(pays) < 2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Prénom et pays obligatoires" if data.langue == "fr" else "First name and country are required")
    # 4. Au plus ENVOIS_PAR_HEURE envois par heure et par adresse IP (plusieurs personnes peuvent partager un Wi-Fi : la limite reste large)
    ip = adresse_ip(request) or "inconnue"
    if not limiteur_formulaire.autoriser(ip):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Trop d'envois depuis cette connexion : réessayez dans une heure" if data.langue == "fr" else "Too many submissions from this connection: try again in an hour")
    maintenant_iso = iso()
    fiche = {"id": uuid.uuid4().hex, "prenom": prenom, "whatsapp": numero, "pays": pays, "ville": nettoyer(data.ville), "interet": data.interet,
             "langue": data.langue, "source": source_propre(data.source), "etat": "nouveau", "consentement_version": CONSENTEMENT_VERSION,
             "consentement_le": maintenant_iso, "ip": empreinte_ip(ip), "cree_le": maintenant_iso, "maj_le": maintenant_iso,
             "expire": maintenant() + DUREE_CONSERVATION}
    # 5. Écriture « si absent » : un numéro déjà connu garde sa fiche (on met seulement à jour l'intérêt et la date)
    resultat = await db.interesses.update_one(
        {"whatsapp": numero},
        {"$setOnInsert": {k: v for k, v in fiche.items() if k not in ("interet", "maj_le", "expire")},
         "$set": {"interet": data.interet, "maj_le": maintenant_iso, "expire": fiche["expire"]}},
        upsert=True)
    if resultat.upserted_id is not None:
        taches.add_task(prevenir, fiche)                # nouvelle personne : bienvenue + alerte, après la réponse
    return reponse


# ------------------------------------------------------------------ administration

admin = APIRouter(prefix="/admin/interesses", tags=["Personnes intéressées"], dependencies=[Depends(require_admin)])
CHAMPS_ECRAN = {"_id": 0, "ip": 0, "expire": 0}


@admin.get("")
async def lister(etat: str = Query("", max_length=20)):
    """Toutes les fiches (les plus récentes d'abord) + totaux par état, par intérêt et par source."""
    filtre = {"etat": etat} if etat in ETATS else {}
    # Les deux lectures partent EN PARALLÈLE (règle 7)
    fiches, toutes = await asyncio.gather(db.interesses.find(filtre, CHAMPS_ECRAN).sort("cree_le", -1).to_list(5000),
                                          db.interesses.find({}, {"_id": 0, "etat": 1, "interet": 1, "source": 1}).to_list(20000))
    def compter(cle: str) -> dict:
        totaux: dict[str, int] = {}
        for f in toutes:
            totaux[f.get(cle) or "—"] = totaux.get(f.get(cle) or "—", 0) + 1
        return totaux
    return {"interesses": fiches, "total": len(toutes), "par_etat": compter("etat"), "par_interet": compter("interet"), "par_source": compter("source")}


@admin.get("/compteur")
async def compteur():
    """Nombre de fiches « nouveau » : pastille du lien « Administration » du menu (règle des pastilles)."""
    return {"nouveaux": await db.interesses.count_documents({"etat": "nouveau"})}


@admin.post("/{fiche_id}/etat")
async def changer_etat(fiche_id: str, data: ChangementEtat):
    """Nouveau → Contacté → A installé / Sans suite."""
    r = await db.interesses.update_one({"id": fiche_id}, {"$set": {"etat": data.etat, "maj_le": iso()}})
    if not r.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fiche introuvable")
    return {"ok": True, "etat": data.etat}


@admin.delete("/{fiche_id}")
async def supprimer(fiche_id: str):
    """Suppression définitive (demande de la personne, ou fiche fantaisiste)."""
    r = await db.interesses.delete_one({"id": fiche_id})
    if not r.deleted_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fiche introuvable")
    return {"ok": True}


def ligne_csv(valeur) -> str:
    """Neutralise une cellule qui commencerait par = + - @ (injection de formule à l'ouverture dans Excel)."""
    texte = str(valeur if valeur is not None else "")
    return "'" + texte if texte[:1] in ("=", "+", "-", "@") else texte


@admin.get("/export.csv")
async def exporter():
    """Export CSV (séparateur « ; » et BOM UTF-8 : s'ouvre directement dans Excel en français)."""
    fiches = await db.interesses.find({}, CHAMPS_ECRAN).sort("cree_le", -1).to_list(20000)
    tampon = io.StringIO()
    ecrivain = csv.writer(tampon, delimiter=";")
    ecrivain.writerow(["Inscrit le", "Prénom", "WhatsApp", "Pays", "Ville", "Intérêt", "Langue", "Source", "État", "Bienvenue envoyée"])
    for f in fiches:
        # Seuls les textes SAISIS par le visiteur sont neutralisés ; le numéro (déjà normalisé « +226… ») reste tel quel
        ecrivain.writerow([f.get("cree_le", "")[:16].replace("T", " "), ligne_csv(f.get("prenom")), f.get("whatsapp"), ligne_csv(f.get("pays")), ligne_csv(f.get("ville")),
                           LIBELLE_INTERET.get(f.get("interet"), f.get("interet")), (f.get("langue") or "").upper(), f.get("source"),
                           LIBELLE_ETAT.get(f.get("etat"), f.get("etat")), "oui" if (f.get("bienvenue") or {}).get("ok") else "non"])
    contenu = "﻿" + tampon.getvalue()
    return Response(contenu, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="personnes-interessees.csv"', "Cache-Control": "no-store"})
