"""PARTAGE DE SHUYAHSTORE PAR WHATSAPP et points des développeurs (propriétaire, 09/12/2026).

Pour un développeur WinDev :
  - chaque développeur a un CODE DE PARTAGE personnel (opaque, sans rapport avec son identité) ; son lien de partage est « <site>/app/<paquet de la boutique>?p=<code> » ;
  - le bouton « Partager par WhatsApp » appelle POST /dev/partage : chaque partage INITIÉ ajoute 1 point au développeur (au plus `partages_par_jour` partages comptés par jour :
    le serveur ne peut pas savoir si le message est vraiment parti, ce plafond évite qu'on gonfle ses points en cliquant sans fin) ;
  - une INSTALLATION via ce lien n'est comptée qu'une fois par origine (appareil si connu, sinon empreinte de l'adresse) et seulement quand le téléchargement est TERMINÉ ;
    la première personne qui a partagé garde l'installation ; le développeur ne se compte pas lui-même ;
  - le développeur voit ses points sur son compte ; l'administrateur voit les développeurs les plus actifs (publications, installations, partages).
Routes :
    GET  /api/dev/partage     → {code, lien, points, partages_aujourdhui, plafond_jour, installations}
    POST /api/dev/partage     → {lien, texte, points, compte}        enregistre UN partage
    GET  /api/admin/developpeurs-actifs                              (voir routes/admin.py)
"""
from __future__ import annotations

import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends
from pymongo.errors import DuplicateKeyError

from config import get_settings
from db import SANS_ID, db
from limiteur import limiter_appels_publics
from outils import iso
from securite import get_current_user

router = APIRouter(prefix="/dev", tags=["Partage"])


async def code_de_partage(user: dict) -> str:
    """Code de partage du développeur (créé au premier besoin, jamais modifié ensuite)."""
    if user.get("code_partage"):
        return user["code_partage"]
    code = uuid.uuid4().hex[:8]
    # Écriture conditionnelle : deux appels simultanés gardent le même code
    await db.users.update_one({"id": user["id"], "code_partage": {"$exists": False}}, {"$set": {"code_partage": code}})
    fiche = await db.users.find_one({"id": user["id"]}, {"_id": 0, "code_partage": 1}) or {}
    return fiche.get("code_partage") or code


def lien_de_partage(code: str) -> str:
    s = get_settings()
    return f"{s.frontend_origins[0].rstrip('/')}/app/{s.paquet_boutique}?p={code}"


def texte_whatsapp(lien: str) -> str:
    return f"Installe ShuyahStore, le magasin d'applications Android africain, vérifié et sans publicité : {lien}"


async def points_de(user_id: str) -> dict:
    """Points (partages comptés) et installations uniques d'un développeur."""
    partages, installations = await _compter(user_id)
    return {"points": partages, "installations": installations}


async def _compter(user_id: str) -> tuple[int, int]:
    return (await db.partages.count_documents({"user_id": user_id, "compte": True}),
            await db.parrainages.count_documents({"dev_id": user_id}))


@router.get("/partage", dependencies=[Depends(limiter_appels_publics)])
async def mon_partage(user: dict = Depends(get_current_user)):
    code = await code_de_partage(user)
    s = get_settings()
    jour = date.today().isoformat()
    aujourdhui = await db.partages.count_documents({"user_id": user["id"], "jour": jour, "compte": True})
    pts = await points_de(user["id"])
    return {"code": code, "lien": lien_de_partage(code), "texte": texte_whatsapp(lien_de_partage(code)), "plafond_jour": s.partages_par_jour,
            "partages_aujourdhui": aujourdhui, **pts}


@router.post("/partage", dependencies=[Depends(limiter_appels_publics)])
async def partager(user: dict = Depends(get_current_user)):
    """Enregistre UN partage initié par le développeur : +1 point tant que le plafond du jour n'est pas atteint."""
    s = get_settings()
    code = await code_de_partage(user)
    jour = date.today().isoformat()
    deja = await db.partages.count_documents({"user_id": user["id"], "jour": jour, "compte": True})
    compte = deja < s.partages_par_jour
    await db.partages.insert_one({"id": str(uuid.uuid4()), "user_id": user["id"], "jour": jour, "compte": compte, "cree_le": iso()})
    lien = lien_de_partage(code)
    return {"lien": lien, "texte": texte_whatsapp(lien), "compte": compte, **(await points_de(user["id"]))}


async def attribuer_installation(code: Optional[str], app: dict, origine: str, user_id: Optional[str]) -> bool:
    """Appelé quand un téléchargement de la BOUTIQUE vient d'être compté avec un code de partage : crée l'installation « parrainée » (une seule fois par origine)."""
    if not code or app.get("paquet") != get_settings().paquet_boutique:
        return False
    dev = await db.users.find_one({"code_partage": code}, {"_id": 0, "id": 1})
    if not dev or dev["id"] == user_id:
        return False
    try:
        await db.parrainages.insert_one({"app_id": app["id"], "origine": origine, "dev_id": dev["id"], "cree_le": iso()})
    except DuplicateKeyError:
        return False                       # cette origine est déjà comptée (pour ce développeur ou un autre)
    return True
