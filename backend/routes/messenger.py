"""WEBHOOK META (Messenger + commentaires de la Page ShuyahStore) et écran d'administration de l'assistant.

Routes publiques (appelées par Meta) :
    GET  /api/meta/webhook   vérification de l'abonnement (hub.mode, hub.verify_token, hub.challenge)
    POST /api/meta/webhook   événements ; signature X-Hub-Signature-256 OBLIGATOIRE ; réponse 200 immédiate, traitement en tâche de fond
Routes d'administration :
    GET  /api/admin/messenger                  configuration (sans valeurs secrètes), mode, échanges récents, totaux
    PUT  /api/admin/messenger/mode             { mode: arret | brouillon | auto }
    GET  /api/admin/messenger/compteur         nombre d'échanges « à traiter » (pastille du menu)
    POST /api/admin/messenger/{id}/envoyer     { texte } : envoie (ou renvoie) la réponse, éventuellement corrigée
    POST /api/admin/messenger/{id}/ignorer     classe l'échange sans répondre

Collection `messenger` : un document par message ou commentaire reçu (id = identifiant Meta, unique : Meta peut renvoyer le même
événement plusieurs fois). États : a_traiter (brouillon ou besoin d'un humain), envoye, ignore, echec, masque.
Effacement automatique après 1 an (index TTL sur `expire`).
"""
from __future__ import annotations

import asyncio
import hmac
import logging
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

import liluvine_wa
import messenger
from config import get_settings
from db import db
from outils import iso, maintenant
from routes.interesses import numeros_alerte
from securite import require_admin

log = logging.getLogger("shuyahstore.messenger")

router = APIRouter(prefix="/meta", tags=["Meta (Messenger)"])
admin = APIRouter(prefix="/admin/messenger", tags=["Meta (Messenger)"], dependencies=[Depends(require_admin)])
CONSERVATION = timedelta(days=365)
CHAMPS_ECRAN = {"_id": 0, "expire": 0}


async def mode_actuel() -> str:
    """Mode choisi dans l'administration ; à défaut, variable MESSENGER_MODE (défaut « brouillon »)."""
    p = await db.parametres.find_one({"id": "messenger"}, {"_id": 0, "mode": 1}) or {}
    return p.get("mode") if p.get("mode") in messenger.MODES else messenger.mode_par_defaut()


# ------------------------------------------------------------------ webhook public

@router.get("/webhook")
async def verifier_abonnement(mode: str = Query("", alias="hub.mode"), jeton: str = Query("", alias="hub.verify_token"),
                              defi: str = Query("", alias="hub.challenge", max_length=200)):
    """Meta vérifie l'adresse : on renvoie le défi seulement si le jeton de vérification est le bon."""
    attendu = get_settings().meta_verify_token.strip()
    if not attendu:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "META_VERIFY_TOKEN non configuré")
    if mode != "subscribe" or not hmac.compare_digest(jeton, attendu):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Jeton de vérification incorrect")
    return PlainTextResponse(defi)


@router.post("/webhook")
async def recevoir(request: Request, taches: BackgroundTasks):
    """Événements de Meta. Signature vérifiée sur le corps BRUT ; on répond vite (Meta renvoie l'événement sinon)."""
    if not get_settings().meta_app_secret.strip():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "META_APP_SECRET non configuré")
    corps = await request.body()
    if len(corps) > 1_000_000:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Envoi trop volumineux")
    if not messenger.signature_valide(corps, request.headers.get("x-hub-signature-256", "")):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Signature invalide")
    try:
        charge = await request.json()
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "JSON invalide")
    evenements = messenger.extraire_evenements(charge, get_settings().meta_page_id.strip())
    for e in evenements:
        taches.add_task(traiter, e)
    return {"ok": True, "recus": len(evenements)}


async def echanges_precedents(e: dict) -> list[dict]:
    """Les 3 derniers échanges de la même personne (son texte, puis la réponse de la Page), du plus ancien au plus récent."""
    historique = await db.messenger.find({"auteur": e["auteur"], "id": {"$ne": e["id"]}}, {"_id": 0, "texte": 1, "reponse": 1}) \
        .sort("recu_le", -1).limit(3).to_list(3)
    echanges = []
    for h in reversed(historique):
        echanges.append({"texte": h["texte"]})
        if h.get("reponse"):
            echanges.append({"texte": h["reponse"], "de_la_page": True})
    return echanges


async def traiter(e: dict) -> None:
    """Tâche de fond : enregistre l'échange (une seule fois), fait rédiger la réponse, puis l'envoie ou la garde en brouillon."""
    mode = await mode_actuel()
    fiche = {"id": e["id"], "type": e["type"], "auteur": e["auteur"], "nom": e.get("nom", ""), "texte": e["texte"], "cible": e["cible"],
             "publication": e.get("publication"), "recu_le": iso(), "etat": "a_traiter", "expire": maintenant() + CONSERVATION}
    try:
        await db.messenger.insert_one(dict(fiche))
    except DuplicateKeyError:
        return                                          # Meta a renvoyé un événement déjà traité
    if mode == "arret":
        await db.messenger.update_one({"id": e["id"]}, {"$set": {"etat": "ignore", "note": "assistant à l'arrêt"}})
        return
    echanges = await echanges_precedents(e)
    proposition = await messenger.rediger(e, echanges)
    maj = {"categorie": proposition["categorie"], "langue": proposition["langue"], "besoin_humain": proposition["besoin_humain"],
           "reponse": proposition["reponse"], "source": proposition["source"], "raison_repli": proposition.get("raison") or None}
    # Spam en commentaire : masqué (mode auto) ; jamais de réponse
    if proposition["categorie"] == "spam":
        if mode == "auto" and e["type"] == "commentaire":
            r = await messenger.masquer_commentaire(e["id"])
            maj.update(etat="masque" if r["ok"] else "a_traiter", erreur=r.get("erreur"))
        else:
            maj.update(etat="a_traiter")
        await db.messenger.update_one({"id": e["id"]}, {"$set": maj})
        return
    # Envoi automatique : seulement en mode « auto » et si une réponse existe ; un besoin d'humain reçoit quand même une réponse d'attente
    if mode == "auto" and proposition["reponse"]:
        r = await messenger.envoyer(e, proposition["reponse"])
        maj.update(etat=("a_traiter" if proposition["besoin_humain"] else "envoye") if r["ok"] else "echec",
                   envoye_le=iso() if r["ok"] else None, erreur=r.get("erreur"))
    elif not proposition["reponse"]:
        maj.update(etat="ignore", note="rien à répondre")
    await db.messenger.update_one({"id": e["id"]}, {"$set": maj})
    if proposition["besoin_humain"]:
        await prevenir_equipe({**fiche, **maj})


async def prevenir_equipe(f: dict) -> None:
    """Alerte WhatsApp à l'équipe (mêmes numéros que les personnes intéressées) quand un humain doit répondre."""
    if not liluvine_wa.configure():
        return
    texte = (f"💬 ShuyahStore — {'message Messenger' if f['type'] == 'message' else 'commentaire Facebook'} à traiter\n"
             f"« {f['texte'][:300]} »\nÀ voir dans Administration → Messenger et commentaires.")
    for numero in numeros_alerte():
        await liluvine_wa.envoyer_whatsapp(numero, texte)


# ------------------------------------------------------------------ administration

class Mode(BaseModel):
    mode: Literal["arret", "brouillon", "auto"]


class Envoi(BaseModel):
    texte: str = Field(min_length=1, max_length=messenger.LONGUEUR_REPONSE_MAX)


@admin.get("")
async def tableau(etat: str = Query("", max_length=20)):
    filtre = {"etat": etat} if etat else {}
    # Échanges, totaux par état et mode lus EN PARALLÈLE (règle 7) : un aller-retour vers la base au lieu de trois
    echanges, par_etat, mode = await asyncio.gather(
        db.messenger.find(filtre, CHAMPS_ECRAN).sort("recu_le", -1).to_list(300),
        db.messenger.aggregate([{"$group": {"_id": "$etat", "n": {"$sum": 1}}}]).to_list(None), mode_actuel())
    totaux = {(d["_id"] or "—"): d["n"] for d in par_etat}
    return {"mode": mode, "configuration": messenger.etat_configuration(), "echanges": echanges, "totaux": totaux,
            "adresse_webhook": f"{str(get_settings().api_publique or '').rstrip('/')}/api/meta/webhook"}


@admin.put("/mode")
async def changer_mode(data: Mode):
    await db.parametres.update_one({"id": "messenger"}, {"$set": {"mode": data.mode, "maj_le": iso()}}, upsert=True)
    return {"mode": data.mode}


@admin.get("/compteur")
async def compteur():
    return {"a_traiter": await db.messenger.count_documents({"etat": {"$in": ["a_traiter", "echec"]}})}


@admin.post("/{echange_id}/envoyer")
async def envoyer(echange_id: str, data: Envoi):
    f = await db.messenger.find_one({"id": echange_id}, CHAMPS_ECRAN)
    if not f:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Échange introuvable")
    r = await messenger.envoyer(f, data.texte)
    if not r["ok"]:
        await db.messenger.update_one({"id": echange_id}, {"$set": {"etat": "echec", "erreur": r["erreur"]}})
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, r["erreur"])
    await db.messenger.update_one({"id": echange_id}, {"$set": {"etat": "envoye", "reponse": data.texte.strip(), "envoye_le": iso(),
                                                               "erreur": None, "par_admin": True}})
    return {"ok": True}


@admin.post("/{echange_id}/rediger")
async def refaire_proposition(echange_id: str):
    """Lot 81 — « Refaire la proposition » : l'IA rédige de nouveau la réponse (rien n'est envoyé à Facebook)."""
    f = await db.messenger.find_one({"id": echange_id}, CHAMPS_ECRAN)
    if not f:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Échange introuvable")
    p = await messenger.rediger(f, await echanges_precedents(f))
    maj = {"categorie": p["categorie"], "langue": p["langue"], "besoin_humain": p["besoin_humain"], "reponse": p["reponse"],
           "source": p["source"], "raison_repli": p.get("raison") or None}
    await db.messenger.update_one({"id": echange_id}, {"$set": maj})
    return maj


@admin.post("/{echange_id}/ignorer")
async def ignorer(echange_id: str):
    r = await db.messenger.update_one({"id": echange_id}, {"$set": {"etat": "ignore", "note": "ignoré par l'administrateur"}})
    if not r.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Échange introuvable")
    return {"ok": True}


@admin.delete("/auteur/{auteur}")
async def effacer_auteur(auteur: str):
    """Demande de suppression des données (politique de confidentialité, section « Supprimer vos données ») : efface TOUS les échanges
    (messages et commentaires) d'une même personne, identifiée par son identifiant Meta propre à la Page. Rend le nombre d'échanges effacés."""
    r = await db.messenger.delete_many({"auteur": auteur})
    if not r.deleted_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun échange pour cette personne")
    return {"effaces": r.deleted_count}


@admin.get("/diagnostic")
async def diagnostic():
    """« Tester la connexion à Meta » : jeton, autorisations, Page, abonnement (aucun jeton n'est renvoyé)."""
    return await messenger.diagnostic()


@admin.post("/abonner")
async def abonner():
    """Abonne la Page aux messages et aux commentaires (bouton de l'administration)."""
    r = await messenger.abonner_page()
    if not r["ok"]:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, r["erreur"] or "Abonnement refusé par Meta")
    return {"ok": True}
