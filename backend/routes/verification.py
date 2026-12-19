"""CONTRÔLER UNE APPLICATION AVANT DE L'INSTALLER (lot 84) : route PUBLIQUE (aucun compte) + gestion des applications officielles (administrateur).

`POST /api/controler-lien` : l'utilisateur colle l'adresse d'un fichier .apk reçu (WhatsApp, Facebook, site miroir…) ; le SERVEUR le télécharge (adresses internes refusées,
https seulement, taille plafonnée), lit sa signature et ses droits, le compare à la liste des applications officielles et répond en mots simples (voir officielles.verdict).
Rien n'est enregistré. Une page du Play Store n'est pas un fichier : on répond que l'application du Play Store est la bonne et on montre l'empreinte officielle si on la connaît.

Protection du serveur (règle 21) : 8 contrôles par heure et par adresse IP, 3 téléchargements en même temps au plus, fichier de 100 Mo au plus.
"""
from __future__ import annotations

import asyncio
import json
import tempfile
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

import analyse_externe
import apk
import officielles
import referentiel
import regles_qualite
from db import SANS_ID, db
from limiteur import Limiteur, limiter_appels_publics
from outils import adresse_ip, iso
from routes.commun import certificat_debug
from securite import require_admin

router = APIRouter(tags=["Contrôle d'une application"])
admin = APIRouter(prefix="/admin", tags=["Applications officielles"], dependencies=[Depends(require_admin)])

CONTROLES_PAR_HEURE = 8
TAILLE_MAX_PUBLIC = 100 * 1024 * 1024
limiteur_controle = Limiteur(CONTROLES_PAR_HEURE, 3600)
_places = asyncio.Semaphore(3)                     # téléchargements simultanés : au-delà, « service occupé » (jamais d'attente qui bloque le serveur)


class Lien(BaseModel):
    url: str = Field(min_length=8, max_length=2000)


async def reference_du_paquet(paquet: str) -> Optional[dict]:
    return await db.officielles.find_one({"paquet": paquet}, SANS_ID) if paquet else None


def _public(ref: Optional[dict]) -> Optional[dict]:
    return {"paquet": ref["paquet"], "nom": ref["nom"], "editeur": ref.get("editeur", ""), "certificats_sha256": ref["certificats_sha256"]} if ref else None


@router.post("/controler-lien", dependencies=[Depends(limiter_appels_publics)])
async def controler_lien(data: Lien, request: Request):
    """Contrôle public d'un lien (voir l'en-tête du module). Réponse : verdict en mots simples + détails vérifiables (empreintes)."""
    # 1. Page du Play Store : ce n'est pas un fichier ; l'application du Play Store est la bonne
    paquet_play = officielles.paquet_play_store(data.url)
    if paquet_play:
        ref = await reference_du_paquet(paquet_play)
        return {"type": "play_store", "paquet": paquet_play, "officielle": _public(ref),
                "verdict": "play_store", "titre": "Ceci est une page du Play Store",
                "explication": "L'application du Play Store est la version officielle de l'éditeur : c'est la seule à installer. Le danger vient des copies reçues par WhatsApp, Facebook, SMS ou téléchargées sur d'autres sites.",
                "conseil": "Installez uniquement depuis le Play Store. Si quelqu'un vous envoie un fichier .apk ou un lien de téléchargement, collez ce lien ici pour le contrôler avant."}
    # 2. limites : par adresse IP, puis par nombre de téléchargements simultanés
    if not limiteur_controle.autoriser(adresse_ip(request) or "inconnue"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Limite atteinte : {CONTROLES_PAR_HEURE} contrôles par heure. Réessayez plus tard.")
    if _places.locked():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Le service de contrôle est très demandé : réessayez dans une minute.")

    def travail():
        with tempfile.TemporaryFile() as f:
            analyse_externe.telecharger(data.url, f, TAILLE_MAX_PUBLIC)
            return apk.analyser(f)
    async with _places:
        try:
            a = await asyncio.to_thread(travail)
        except (analyse_externe.AdresseRefusee, apk.ApkInvalide) as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    certificats = [c.__dict__ for c in a.certificats]
    empreintes = sorted(c["sha256"] for c in certificats)
    ref = await reference_du_paquet(a.paquet)
    v = officielles.verdict(a.paquet, empreintes, a.autorisations, ref, a.debogable)
    sensibles = sorted(set(a.autorisations) & regles_qualite.SENSIBLES)
    return {**v, "type": "apk", "paquet": a.paquet, "version_nom": a.version_nom, "taille": a.taille, "sha256": a.sha256, "certificats_sha256": empreintes,
            "officielle": _public(ref), "sensibles": [x["libelle"] for x in referentiel.decrire_autorisations(sensibles, a.paquet)],
            "certificat_debug": certificat_debug(certificats)}


# ---------------------------------------------------------------------------------------------------------- contrôle SANS fichier (application Android, lot 85)
class Empreintes(BaseModel):
    """Ce que l'application Android ShuyahStore a lu SUR le téléphone dans un APK partagé : aucun fichier n'est envoyé (seulement paquet, signature, droits)."""
    paquet: str = Field(min_length=3, max_length=200)
    certificats_sha256: list[str] = Field(min_length=1, max_length=10)
    autorisations: list[str] = Field(default_factory=list, max_length=300)
    version_nom: str = Field("", max_length=40)


@router.post("/controler-empreintes", dependencies=[Depends(limiter_appels_publics)])
async def controler_empreintes(data: Empreintes, request: Request):
    """Même verdict que `/controler-lien`, mais à partir des empreintes lues par le téléphone (rien à télécharger : rapide, sans fichier sur le serveur).
    Limite : les valeurs viennent du téléphone, elles ne prouvent rien à un tiers ; elles servent à l'utilisateur qui contrôle SON fichier."""
    if not limiteur_controle.autoriser(adresse_ip(request) or "inconnue"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Limite atteinte : {CONTROLES_PAR_HEURE} contrôles par heure. Réessayez plus tard.")
    if not officielles.PAQUET.match(data.paquet.strip()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Nom de paquet invalide.")
    try:
        empreintes = officielles.empreintes_valides(data.certificats_sha256)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    paquet = data.paquet.strip()
    autorisations = [a for a in data.autorisations if isinstance(a, str)][:300]
    ref = await reference_du_paquet(paquet)
    v = officielles.verdict(paquet, empreintes, autorisations, ref, False)
    sensibles = sorted(set(autorisations) & regles_qualite.SENSIBLES)
    return {**v, "type": "apk", "paquet": paquet, "version_nom": data.version_nom, "taille": 0, "certificats_sha256": empreintes,
            "officielle": _public(ref), "sensibles": [x["libelle"] for x in referentiel.decrire_autorisations(sensibles, paquet)]}


@router.get("/officielles", dependencies=[Depends(limiter_appels_publics)])
async def liste_publique_officielles():
    """Liste PUBLIQUE des applications officielles (paquet, nom, signatures) : le téléphone la compare SUR PLACE à ses applications installées,
    sans jamais envoyer la liste de ses applications. Ce ne sont pas des secrets : ce sont les empreintes des certificats publiés des éditeurs."""
    lignes = await db.officielles.find({}, SANS_ID).sort("nom", 1).to_list(500)
    return {"officielles": [_public(x) for x in lignes]}


# ---------------------------------------------------------------------------------------------------------- administration : applications officielles
class Officielle(BaseModel):
    paquet: str = Field(min_length=3, max_length=200)
    nom: str = Field(min_length=2, max_length=80)
    editeur: str = Field("", max_length=80)
    certificats_sha256: list[str] = Field(min_length=1, max_length=10)


@admin.get("/officielles")
async def lister_officielles():
    lignes = await db.officielles.find({}, SANS_ID).sort("nom", 1).to_list(500)
    return {"officielles": lignes}


class SiteEditeur(BaseModel):
    site: str = Field(min_length=4, max_length=253)


@admin.post("/officielles/chercher-assetlinks")
async def chercher_assetlinks(data: SiteEditeur):
    """Lot 86 : lit `https://<site>/.well-known/assetlinks.json` (source SÛRE : le site officiel de l'éditeur, aucune installation) et propose les applications Android qui s'y
    trouvent. RIEN n'est enregistré : l'administrateur coche puis importe (même route que la saisie à la main). Mêmes protections réseau que l'analyse d'un lien (https, adresses internes refusées)."""
    try:
        domaine = officielles.domaine_valide(data.site)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    def lire():
        with tempfile.TemporaryFile() as f:
            analyse_externe.telecharger(f"https://{domaine}/.well-known/assetlinks.json", f, 512 * 1024, attendu_zip=False)
            f.seek(0)
            return f.read()
    try:
        octets = await asyncio.to_thread(lire)
        contenu = json.loads(octets.decode("utf-8-sig"))
    except analyse_externe.AdresseRefusee as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Ce site ne publie pas de fichier assetlinks.json lisible.") from exc
    apps = officielles.lire_assetlinks(contenu)
    deja = {x["paquet"] for x in await db.officielles.find({"paquet": {"$in": [a["paquet"] for a in apps]}}, SANS_ID).to_list(500)}
    return {"site": domaine, "applications": [{**a, "deja_enregistree": a["paquet"] in deja} for a in apps]}


@admin.post("/officielles", status_code=status.HTTP_201_CREATED)
async def enregistrer_officielle(data: Officielle, user: dict = Depends(require_admin)):
    """Ajoute ou remplace la fiche officielle d'un paquet. L'empreinte doit venir d'une source SÛRE (application installée depuis le Play Store, site de l'éditeur)."""
    paquet = data.paquet.strip()
    if not officielles.PAQUET.match(paquet):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Nom de paquet invalide (ex. com.orange.myorange.ocm).")
    try:
        empreintes = officielles.empreintes_valides(data.certificats_sha256)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    fiche = {"paquet": paquet, "nom": data.nom.strip(), "editeur": data.editeur.strip(), "certificats_sha256": empreintes, "maj_le": iso(), "par": user["id"]}
    await db.officielles.update_one({"paquet": paquet}, {"$set": fiche, "$setOnInsert": {"cree_le": iso()}}, upsert=True)
    return {"ok": True, "officielle": fiche}


@admin.delete("/officielles/{paquet}")
async def retirer_officielle(paquet: str):
    r = await db.officielles.delete_one({"paquet": paquet})
    if not r.deleted_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application officielle introuvable")
    return {"ok": True}
